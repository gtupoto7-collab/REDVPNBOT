import crypto from "crypto";

const codes = new Map();

export function issuePairCode({ email, deviceName, region = "eu-central", ttlSec = 300 }) {
  const code = `RV-${crypto.randomBytes(3).toString("hex").toUpperCase()}`;
  const expiresAt = Date.now() + ttlSec * 1000;
  codes.set(code, { email, deviceName, region, expiresAt, used: false });
  return { code, expiresAt };
}

export function redeemPairCode(code, bridgeConfig) {
  const entry = codes.get(code);
  if (!entry) return { ok: false, error: "invalid_code" };
  if (entry.used) return { ok: false, error: "code_already_used" };
  if (Date.now() > entry.expiresAt) {
    codes.delete(code);
    return { ok: false, error: "code_expired" };
  }
  entry.used = true;
  return {
    ok: true,
    binding: {
      email: entry.email,
      deviceName: entry.deviceName,
      region: entry.region,
      wireguard: bridgeConfig.wireguard,
      orbot: bridgeConfig.orbot,
      apps: bridgeConfig.apps
    }
  };
}
