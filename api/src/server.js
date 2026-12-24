import express from "express";
import pg from "pg";
import { attachRedvpnPro } from "./redvpn-pro-pack.js";

const app = express();
app.use(express.json());

app.use((req, res, next) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET,POST,OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type,x-admin-token");
  if (req.method === "OPTIONS") return res.sendStatus(204);
  next();
});

const pool = new pg.Pool({
  connectionString: process.env.DATABASE_URL || "postgres://postgres:postgres@127.0.0.1:5432/redvpn"
});

const ADMIN_TOKEN = process.env.REDVPN_ADMIN_TOKEN || "change-me-in-prod";

function requireAdmin(req, res, next) {
  const token = req.header("x-admin-token");
  if (!token || token !== ADMIN_TOKEN) {
    return res.status(401).json({ error: "unauthorized" });
  }
  next();
}

attachRedvpnPro(app, { pool, requireAdmin });

app.get("/api/orbot-endpoints", (_req, res) => {
  const host = process.env.REDVPN_ORBOT_BIND_IP || "10.66.66.1";
  const socksPort = Number(process.env.REDVPN_ORBOT_SOCKS_PORT || 19050);
  const httpPort = Number(process.env.REDVPN_ORBOT_HTTP_PORT || 18118);
  res.json({
    persistent: true,
    vpn_gateway: host,
    orbot: {
      socks5: `${host}:${socksPort}`,
      http: `${host}:${httpPort}`
    }
  });
});

app.get("/health", async (_req, res) => {
  try {
    await pool.query("SELECT 1");
    res.json({ ok: true, service: "redvpn-mvp-api" });
  } catch (err) {
    res.status(500).json({ ok: false, error: err.message });
  }
});

app.post("/api/devices", requireAdmin, async (req, res) => {
  const { email, deviceName, wgPublicKey, region = "eu-central" } = req.body || {};
  if (!email || !deviceName || !wgPublicKey) {
    return res.status(400).json({ error: "email, deviceName and wgPublicKey are required" });
  }

  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    const userRes = await client.query(
      `INSERT INTO users (email) VALUES ($1)
       ON CONFLICT (email) DO UPDATE SET email = EXCLUDED.email
       RETURNING id, max_devices, active`,
      [email]
    );
    const user = userRes.rows[0];
    if (!user.active) {
      await client.query("ROLLBACK");
      return res.status(403).json({ error: "user disabled" });
    }

    const countRes = await client.query(
      `SELECT COUNT(*)::int AS cnt FROM vpn_devices WHERE user_id = $1 AND revoked = FALSE`,
      [user.id]
    );
    if (countRes.rows[0].cnt >= user.max_devices) {
      await client.query("ROLLBACK");
      return res.status(409).json({ error: "device limit reached" });
    }

    const usedRes = await client.query(`SELECT host(assigned_ip) AS ip FROM vpn_devices`);
    const used = new Set(usedRes.rows.map((r) => r.ip));
    let assignedIp = null;
    for (let i = 2; i <= 250; i++) {
      const candidate = `10.66.0.${i}`;
      if (!used.has(candidate)) {
        assignedIp = `${candidate}/32`;
        break;
      }
    }
    if (!assignedIp) {
      await client.query("ROLLBACK");
      return res.status(507).json({ error: "no free IP in pool" });
    }

    const devRes = await client.query(
      `INSERT INTO vpn_devices (user_id, device_name, wg_public_key, assigned_ip, region)
       VALUES ($1, $2, $3, $4::cidr, $5)
       RETURNING id, device_name, wg_public_key, assigned_ip, region, revoked, created_at`,
      [user.id, deviceName, wgPublicKey, assignedIp, region]
    );

    await client.query("COMMIT");
    res.status(201).json({ device: devRes.rows[0] });
  } catch (err) {
    await client.query("ROLLBACK");
    res.status(400).json({ error: err.message });
  } finally {
    client.release();
  }
});

app.get("/api/devices", requireAdmin, async (_req, res) => {
  const { rows } = await pool.query(
    `SELECT d.id, u.email, d.device_name, d.assigned_ip, d.region, d.revoked, d.last_handshake, d.created_at
     FROM vpn_devices d
     JOIN users u ON u.id = d.user_id
     ORDER BY d.id DESC`
  );
  res.json({ devices: rows });
});

app.post("/api/devices/:id/revoke", requireAdmin, async (req, res) => {
  const id = Number(req.params.id);
  const { rows } = await pool.query(
    `UPDATE vpn_devices SET revoked = TRUE WHERE id = $1 RETURNING id, wg_public_key, revoked`,
    [id]
  );
  if (!rows.length) return res.status(404).json({ error: "device not found" });
  res.json({ device: rows[0] });
});

const port = Number(process.env.PORT || 4010);
app.listen(port, () => console.log(`REDVPN MVP API listening on :${port}`));
