import crypto from "crypto";
import fs from "fs";
import path from "path";

const AUDIT_LOG = process.env.REDVPN_AUDIT_LOG || "/tmp/redvpn-audit.log";
const rateBuckets = new Map();
const pairCodes = new Map();
const sessions = new Map();
const stats = { startedAt: Date.now(), requests: 0, revokes: 0, pairsIssued: 0, pairsRedeemed: 0 };

const REGIONS = [
  { id: "eu-central", name: "Frankfurt", ip: "10.66.66.1", port: 51820, latencyMs: 24, loadPct: 18 },
  { id: "bg-sofia", name: "Sofia", ip: "10.66.1.1", port: 51820, latencyMs: 9, loadPct: 12 },
  { id: "nl-ams", name: "Amsterdam", ip: "10.66.2.1", port: 51820, latencyMs: 31, loadPct: 27 },
  { id: "us-east", name: "Ashburn", ip: "10.66.3.1", port: 51820, latencyMs: 112, loadPct: 21 }
];

const APPS = [
  { id: "redsecretchat", name: "REDSECRETCHAT", mode: "direct-wg", bypassTor: true },
  { id: "marauder-ai", name: "MARAUDER-AI", mode: "direct-wg", bypassTor: true },
  { id: "darkwebarmy-hub", name: "DARKWEBARMY HUB", mode: "orbot-socks5", bypassTor: false },
  { id: "browser-default", name: "Browser / OS", mode: "orbot-socks5", bypassTor: false }
];

function audit(actor, action, meta = {}) {
  const line = JSON.stringify({ ts: new Date().toISOString(), actor, action, ...meta }) + "\n";
  try {
    fs.mkdirSync(path.dirname(AUDIT_LOG), { recursive: true });
    fs.appendFileSync(AUDIT_LOG, line, "utf8");
  } catch {}
}

export function attachRedvpnPro(app, { pool, requireAdmin }) {
  app.use((req, res, next) => {
    stats.requests += 1;
    const reqId = req.header("x-request-id") || crypto.randomUUID().slice(0, 8);
    res.setHeader("x-request-id", reqId);
    res.setHeader("x-redvpn-brand", "REDSOFTWARETEAM-LTD // DARKWEBARMY");
    next();
  });

  app.use("/api", (req, res, next) => {
    const key = req.ip || "local";
    const now = Date.now();
    const bucket = rateBuckets.get(key) || { count: 0, resetAt: now + 60_000 };
    if (now > bucket.resetAt) {
      bucket.count = 0;
      bucket.resetAt = now + 60_000;
    }
    bucket.count += 1;
    rateBuckets.set(key, bucket);
    res.setHeader("x-ratelimit-remaining", String(Math.max(0, 240 - bucket.count)));
    if (bucket.count > 240) return res.status(429).json({ error: "rate_limit_exceeded" });
    next();
  });

  app.get("/api/pro/manifest", (_req, res) => {
    const host = process.env.REDVPN_ORBOT_BIND_IP || "10.66.66.1";
    const socksPort = Number(process.env.REDVPN_ORBOT_SOCKS_PORT || 19050);
    const httpPort = Number(process.env.REDVPN_ORBOT_HTTP_PORT || 18118);
    res.json({
      product: "REDVPN PRO",
      org: "RED SOFTWARE TEAM LTD / DARKWEBARMY",
      version: "1.0.0-pro-pack",
      uptimeSec: Math.floor((Date.now() - stats.startedAt) / 1000),
      stats,
      regions: REGIONS,
      apps: APPS,
      orbot: {
        persistent: true,
        socks5: `${host}:${socksPort}`,
        http: `${host}:${httpPort}`,
        dnsPort: 5353,
        transPort: 9040
      },
      security: {
        killSwitch: true,
        ipv6LeakGuard: true,
        dnsLeakGuard: true,
        wgKeepaliveSec: 25,
        mtu: 1380
      }
    });
  });

  app.post("/api/pair/issue", requireAdmin, (req, res) => {
    const { email = "pilot@redsoftwareteam.bg", deviceName = "android-orbot", region = "bg-sofia", ttlSec = 600 } = req.body || {};
    const code = `RV-${crypto.randomBytes(3).toString("hex").toUpperCase()}`;
    const expiresAt = Date.now() + Math.min(3600, Math.max(30, Number(ttlSec) || 600)) * 1000;
    pairCodes.set(code, { code, email, deviceName, region, expiresAt, used: false });
    stats.pairsIssued += 1;
    audit("admin", "pair.issue", { code, email, deviceName, region });
    res.status(201).json({ code, expiresAt, ttlSec: Math.round((expiresAt - Date.now()) / 1000) });
  });

  app.post("/api/pair/redeem", (req, res) => {
    const { code } = req.body || {};
    const entry = pairCodes.get(String(code || "").trim().toUpperCase());
    if (!entry) return res.status(404).json({ error: "invalid_code" });
    if (entry.used) return res.status(409).json({ error: "code_already_used" });
    if (Date.now() > entry.expiresAt) {
      pairCodes.delete(entry.code);
      return res.status(410).json({ error: "code_expired" });
    }
    entry.used = true;
    const sessionToken = crypto.randomBytes(24).toString("hex");
    sessions.set(sessionToken, { email: entry.email, deviceName: entry.deviceName, region: entry.region, createdAt: Date.now() });
    stats.pairsRedeemed += 1;
    audit(entry.email, "pair.redeem", { code: entry.code, region: entry.region });

    const reg = REGIONS.find((r) => r.id === entry.region) || REGIONS[0];
    const host = process.env.REDVPN_ORBOT_BIND_IP || "10.66.66.1";
    res.json({
      ok: true,
      sessionToken,
      region: reg,
      wireguard: {
        interface: "wg0",
        address: "10.66.66.2/32",
        dns: ["1.1.1.1", "9.9.9.9"],
        endpoint: process.env.WG_ENDPOINT || `${reg.ip}:${reg.port}`,
        persistentKeepalive: 25,
        mtu: 1380
      },
      orbot: {
        socks5: `${host}:${process.env.REDVPN_ORBOT_SOCKS_PORT || 19050}`,
        http: `${host}:${process.env.REDVPN_ORBOT_HTTP_PORT || 18118}`
      },
      apps: APPS
    });
  });

  app.get("/api/wireguard/config/:id", requireAdmin, async (req, res) => {
    const id = Number(req.params.id);
    const { rows } = await pool.query(
      `SELECT id, device_name, wg_public_key, assigned_ip, region, revoked FROM vpn_devices WHERE id = $1`,
      [id]
    );
    if (!rows.length) return res.status(404).json({ error: "device_not_found" });
    const d = rows[0];
    const reg = REGIONS.find((r) => r.id === d.region) || REGIONS[0];
    const endpoint = process.env.WG_ENDPOINT || `${reg.ip}:${reg.port}`;
    const wgConf = [
      "[Interface]",
      `PrivateKey = <CLIENT_PRIVATE_KEY_FOR_${d.device_name}>`,
      `Address = ${d.assigned_ip}`,
      "DNS = 1.1.1.1, 9.9.9.9",
      "MTU = 1380",
      "",
      "[Peer]",
      `PublicKey = ${process.env.WG_SERVER_PUBLIC_KEY || "<SERVER_PUBLIC_KEY>"}`,
      `Endpoint = ${endpoint}`,
      "AllowedIPs = 0.0.0.0/0, ::/0",
      "PersistentKeepalive = 25"
    ].join("\n");
    res.type("text/plain").send(wgConf);
  });

  app.post("/api/devices/batch-revoke", requireAdmin, async (req, res) => {
    const ids = Array.isArray(req.body?.ids) ? req.body.ids.map(Number).filter(Boolean) : [];
    if (!ids.length) return res.status(400).json({ error: "ids_required" });
    const { rows } = await pool.query(
      `UPDATE vpn_devices SET revoked = TRUE WHERE id = ANY($1::int[]) RETURNING id, revoked`,
      [ids]
    );
    stats.revokes += rows.length;
    audit("admin", "devices.batch-revoke", { ids: rows.map((r) => r.id) });
    res.json({ revoked: rows });
  });

  app.get("/api/audit", requireAdmin, (_req, res) => {
    try {
      const raw = fs.readFileSync(AUDIT_LOG, "utf8").trim().split("\n").filter(Boolean).slice(-100);
      res.json({ entries: raw.map((l) => JSON.parse(l)) });
    } catch {
      res.json({ entries: [] });
    }
  });
}
