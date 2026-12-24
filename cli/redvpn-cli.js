#!/usr/bin/env node
import fs from "fs";
import path from "path";
import crypto from "crypto";

const [,, cmd, osTarget = "linux", name = "node-1"] = process.argv;
const outDir = path.resolve("cli/dist", `${osTarget}-${name}`);
fs.mkdirSync(outDir, { recursive: true });

const code = `RV-${crypto.randomBytes(3).toString("hex").toUpperCase()}`;
const wgConf = [
  "[Interface]",
  "PrivateKey = <GENERATE_LOCAL_WG_PRIVATE_KEY>",
  "Address = 10.66.66.2/32",
  "DNS = 10.66.66.1, 1.1.1.1",
  "MTU = 1380",
  "",
  "[Peer]",
  "PublicKey = <WG_SERVER_PUBLIC_KEY>",
  "Endpoint = 10.66.66.1:51820",
  "AllowedIPs = 10.66.66.0/24, 1.1.1.1/32",
  "PersistentKeepalive = 25"
].join("\n");

const torrc = [
  "SocksPort 127.0.0.1:19050 IsolateDestAddr",
  "HTTPTunnelPort 127.0.0.1:18118",
  "DNSPort 127.0.0.1:5353",
  "AutomapHostsOnResolve 1",
  "ExitNodes {bg},{de},{nl} StrictNodes 1"
].join("\n");

fs.writeFileSync(path.join(outDir, "pair-code.txt"), code + "\n");
fs.writeFileSync(path.join(outDir, "redvpn-wg.conf"), wgConf + "\n");
fs.writeFileSync(path.join(outDir, "torrc.redvpn"), torrc + "\n");

const notes = {
  brand: "REDSOFTWARETEAM-LTD / DARKWEBARMY",
  github: "gtupoto7-collab",
  os: osTarget,
  pairCode: code,
  orbotBridge: { android: "10.66.66.1:19050 (SOCKS5) / :18118 (HTTP)", ios: "Orbot + WireGuard On-Demand" },
  desktopTorForced: osTarget === "windows" || osTarget === "linux"
};
fs.writeFileSync(path.join(outDir, "manifest.json"), JSON.stringify(notes, null, 2));
console.log(JSON.stringify(notes, null, 2));
