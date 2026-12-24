import json
import os
import shutil
import socket
import subprocess
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = Path.home() / ".config" / "redvpn-tray-state.json"
WG_CONF = os.environ.get("REDVPN_WG_CONF", "/etc/wireguard/wg0.conf")
GATEWAY_IP = os.environ.get("REDVPN_WG_IP", "10.66.66.1")
SOCKS_PORT = int(os.environ.get("REDVPN_TOR_SOCKS", "19050"))
HTTP_PORT = int(os.environ.get("REDVPN_TOR_HTTP", "18118"))

def load_state():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"mode": "AUTO", "pair_code": "RV-PENDING"}

def save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")

def run_short(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        return p.returncode == 0, (p.stdout or p.stderr).strip()
    except Exception as e:
        return False, str(e)

def tcp_open(host, port):
    try:
        with socket.create_connection((host, port), timeout=0.6):
            return True
    except Exception:
        return False

def detect_pair_code():
    for p in sorted(ROOT.glob("cli/dist/*/pair-code.txt")):
        val = p.read_text(encoding="utf-8").strip()
        if val:
            return val
    return load_state().get("pair_code", "RV-PENDING")

class RedVpnIndexApp:
    def __init__(self, root):
        self.root = root
        self.state = load_state()
        self.state["pair_code"] = detect_pair_code()

        root.title("REDVPN // INDEX")
        root.geometry("540x360")
        root.minsize(480, 320)
        root.configure(bg="#0c0d10")

        top = tk.Frame(root, bg="#14161c", padx=12, pady=10)
        top.pack(fill="x")

        tk.Label(top, text="REDVPN PRO INDEX", fg="#ff3b30", bg="#14161c",
                 font=("Consolas", 13, "bold")).pack(side="left")
        self.pair_lbl = tk.Label(top, text=self.state["pair_code"], fg="#d0d4dc",
                                 bg="#14161c", font=("Consolas", 10, "bold"))
        self.pair_lbl.pack(side="right")

        btns = tk.Frame(root, bg="#0c0d10", padx=12, pady=10)
        btns.pack(fill="x")

        self.status_var = tk.StringVar(value=f"MODE: {self.state['mode']}")
        tk.Label(btns, textvariable=self.status_var, fg="#ff5c52", bg="#0c0d10",
                 font=("Consolas", 11, "bold")).pack(side="left")

        for label, fn, color in [
            ("AUTO", self.set_auto, "#1f6feb"),
            ("ON", self.set_on, "#238636"),
            ("OFF", self.set_off, "#da3633"),
            ("SYNC", self.refresh_index, "#30363d"),
        ]:
            tk.Button(btns, text=label, command=fn, bg=color, fg="#ffffff",
                      relief="flat", padx=10, pady=4,
                      font=("Consolas", 9, "bold")).pack(side="right", padx=3)

        grid = tk.Frame(root, bg="#0c0d10", padx=12)
        grid.pack(fill="x")

        self.metrics = {}
        rows = [
            ("wg0 / gateway", "wg"),
            ("tor socks5", "socks"),
            ("tor http", "http"),
            ("api :4010", "api"),
        ]
        for idx, (title, key) in enumerate(rows):
            r, c = divmod(idx, 2)
            card = tk.Frame(grid, bg="#151821", padx=10, pady=8)
            card.grid(row=r, column=c, sticky="ew", padx=4, pady=4)
            grid.columnconfigure(c, weight=1)
            tk.Label(card, text=title.upper(), fg="#8b949e", bg="#151821",
                     font=("Consolas", 8)).pack(anchor="w")
            lbl = tk.Label(card, text="checking...", fg="#e6edf3", bg="#151821",
                           font=("Consolas", 10, "bold"))
            lbl.pack(anchor="w")
            self.metrics[key] = lbl

        log_frame = tk.Frame(root, bg="#0c0d10", padx=12, pady=8)
        log_frame.pack(fill="both", expand=True)
        self.log_box = tk.Text(log_frame, bg="#07080a", fg="#9ee6a0",
                               font=("Consolas", 9), relief="flat", height=8)
        self.log_box.pack(fill="both", expand=True)

        self.refresh_index()
        self.poll()

    def log(self, line):
        self.log_box.insert("end", line + "\n")
        self.log_box.see("end")

    def set_on(self):
        self.state["mode"] = "ON"
        save_state(self.state)
        self.status_var.set("MODE: ON")
        if shutil.which("wg-quick"):
            ok, out = run_short(["sudo", "-n", "wg-quick", "up", WG_CONF])
            self.log(f"[ON] wg-quick: {out or ok}")
        self.refresh_index()

    def set_off(self):
        self.state["mode"] = "OFF"
        save_state(self.state)
        self.status_var.set("MODE: OFF")
        if shutil.which("wg-quick"):
            ok, out = run_short(["sudo", "-n", "wg-quick", "down", WG_CONF])
            self.log(f"[OFF] wg-quick: {out or ok}")
        self.refresh_index()

    def set_auto(self):
        self.state["mode"] = "AUTO"
        save_state(self.state)
        self.status_var.set("MODE: AUTO (PERSISTENT)")
        if sys.platform.startswith("linux") and shutil.which("systemctl"):
            ok, out = run_short(["sudo", "-n", "systemctl", "enable", "--now", "wg-quick@wg0"])
            self.log(f"[AUTO] wg-quick@wg0: {out or ok}")
        self.refresh_index()

    def refresh_index(self):
        wg_ok, wg_out = run_short(["ip", "-br", "addr", "show", "wg0"])
        self.metrics["wg"].config(
            text=f"{GATEWAY_IP} UP" if wg_ok and "10.66." in wg_out else "DOWN",
            fg="#3fb950" if wg_ok and "10.66." in wg_out else "#f85149",
        )
        socks_ok = tcp_open(GATEWAY_IP, SOCKS_PORT) or tcp_open("127.0.0.1", SOCKS_PORT)
        http_ok = tcp_open(GATEWAY_IP, HTTP_PORT) or tcp_open("127.0.0.1", HTTP_PORT)
        api_ok = tcp_open("127.0.0.1", 4010)

        self.metrics["socks"].config(
            text=f":{SOCKS_PORT} OPEN" if socks_ok else f":{SOCKS_PORT} CLOSED",
            fg="#3fb950" if socks_ok else "#d29922",
        )
        self.metrics["http"].config(
            text=f":{HTTP_PORT} OPEN" if http_ok else f":{HTTP_PORT} CLOSED",
            fg="#3fb950" if http_ok else "#d29922",
        )
        self.metrics["api"].config(
            text="ONLINE" if api_ok else "OFFLINE",
            fg="#3fb950" if api_ok else "#8b949e",
        )
        self.pair_lbl.config(text=detect_pair_code())

    def poll(self):
        self.refresh_index()
        self.root.after(4000, self.poll)

if __name__ == "__main__":
    root = tk.Tk()
    RedVpnIndexApp(root)
    root.mainloop()
