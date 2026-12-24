import json
import math
import os
import shutil
import socket
import subprocess
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = Path.home() / ".config" / "redvpn-tray-state.json"
ROUTING_FILE = ROOT / "cli" / "dist" / "app-routing.json"
WG_CONF = os.environ.get("REDVPN_WG_CONF", "/etc/wireguard/wg0.conf")
GATEWAY_IP = os.environ.get("REDVPN_WG_IP", "10.66.66.1")
SOCKS_PORT = int(os.environ.get("REDVPN_TOR_SOCKS", "19050"))
HTTP_PORT = int(os.environ.get("REDVPN_TOR_HTTP", "18118"))

DEFAULT_APPS = [
    "com.whatsapp",
    "org.telegram.messenger",
    "com.android.chrome",
    "com.discord",
    "org.thoughtcrime.securesms",
    "windows.terminal.exe",
    "code.exe",
]

def load_state():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "mode": "AUTO-FULL-DEFENSE",
        "auto_full_defense": True,
        "hide_selected": True,
        "selected_apps": list(DEFAULT_APPS),
        "all_apps": list(DEFAULT_APPS),
    }

def save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")

def discover_device_apps():
    found = set(DEFAULT_APPS)
    if shutil.which("adb"):
        try:
            p = subprocess.run(
                ["adb", "shell", "pm", "list", "packages", "-3"],
                capture_output=True, text=True, timeout=2
            )
            if p.returncode == 0:
                for line in p.stdout.splitlines():
                    pkg = line.replace("package:", "").strip()
                    if pkg:
                        found.add(pkg)
        except Exception:
            pass
    for d in ("/usr/bin", "/usr/local/bin"):
        p = Path(d)
        if p.exists():
            for name in ("tor", "curl", "firefox", "chromium", "telegram-desktop", "signal-desktop"):
                if (p / name).exists():
                    found.add(f"linux:{name}")
    return sorted(found)

def run_short(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=4)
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
    return "RV-AUTO-247"

class RedVpn4DFullDefenseApp:
    def __init__(self, root):
        self.root = root
        self.state = load_state()
        self.phase = 0.0
        self.app_vars = {}

        root.title("REDVPN // 4D AUTOFULLDEFENSE + APP ROUTER")
        root.geometry("860x660")
        root.minsize(720, 560)
        root.configure(bg="#06070b")

        self.hud = tk.Canvas(root, height=72, bg="#090b12", highlightthickness=0)
        self.hud.pack(fill="x")

        ctrl = tk.Frame(root, bg="#0c0f18", padx=12, pady=8)
        ctrl.pack(fill="x")

        self.mode_lbl = tk.Label(
            ctrl, text="AUTOFULLDEFENSE: ARMED 24/7/365",
            fg="#00f5d4", bg="#0c0f18", font=("Consolas", 11, "bold")
        )
        self.mode_lbl.pack(side="left")

        self.afd_var = tk.BooleanVar(value=bool(self.state.get("auto_full_defense", True)))
        self.hide_var = tk.BooleanVar(value=bool(self.state.get("hide_selected", True)))

        tk.Checkbutton(
            ctrl, text="AutoFullDefense", variable=self.afd_var, command=self.toggle_afd,
            bg="#0c0f18", fg="#ff2e4c", selectcolor="#161b2e",
            activebackground="#0c0f18", font=("Consolas", 9, "bold")
        ).pack(side="right", padx=6)

        tk.Checkbutton(
            ctrl, text="Hide Selected", variable=self.hide_var,
            command=lambda: self.export_routing(silent=False),
            bg="#0c0f18", fg="#00f5d4", selectcolor="#161b2e",
            activebackground="#0c0f18", font=("Consolas", 9, "bold")
        ).pack(side="right", padx=6)

        for label, fn, bg in [
            ("TAKE ALL", self.select_all, "#238636"),
            ("AUTO-SELECT", self.auto_select_apps, "#3a0ca3"),
            ("APPLY ROUTING", lambda: self.export_routing(silent=False), "#00b4d8"),
            ("AUTO 24/7", self.enforce_full_defense, "#d90429"),
        ]:
            tk.Button(
                ctrl, text=label, command=fn, bg=bg, fg="#ffffff",
                relief="flat", padx=10, pady=4, font=("Consolas", 9, "bold")
            ).pack(side="right", padx=3)

        grid = tk.Frame(root, bg="#06070b", padx=12, pady=6)
        grid.pack(fill="x")
        self.cards = {}
        for i, (title, key) in enumerate([
            ("WG0 GATEWAY", "wg"),
            ("TOR SOCKS5", "socks"),
            ("TOR HTTP", "http"),
            ("DEFENSE SHIELD", "shield"),
        ]):
            r, c = divmod(i, 2)
            box = tk.Frame(grid, bg="#101422", highlightbackground="#ff2e4c",
                           highlightthickness=1, padx=10, pady=6)
            box.grid(row=r, column=c, sticky="ew", padx=4, pady=4)
            grid.columnconfigure(c, weight=1)
            tk.Label(box, text=title, fg="#8d99ae", bg="#101422", font=("Consolas", 8, "bold")).pack(anchor="w")
            lbl = tk.Label(box, text="SCAN...", fg="#edf2f4", bg="#101422", font=("Consolas", 11, "bold"))
            lbl.pack(anchor="w")
            self.cards[key] = lbl

        picker_wrap = tk.Frame(root, bg="#0c101d", padx=10, pady=8,
                               highlightbackground="#00f5d4", highlightthickness=1)
        picker_wrap.pack(fill="both", expand=True, padx=12, pady=4)

        hdr = tk.Frame(picker_wrap, bg="#0c101d")
        hdr.pack(fill="x")
        tk.Label(hdr, text="ORBOT APP ROUTING + STEALTH HIDE (ALL SELECTED)",
                 fg="#00f5d4", bg="#0c101d", font=("Consolas", 9, "bold")).pack(side="left")

        tk.Button(hdr, text="SCAN DEVICE", command=self.rescan_apps, bg="#1f6feb", fg="#fff",
                  relief="flat", padx=8, pady=2, font=("Consolas", 8, "bold")).pack(side="right", padx=2)
        tk.Button(hdr, text="ALL", command=self.select_all, bg="#238636", fg="#fff",
                  relief="flat", padx=8, pady=2, font=("Consolas", 8, "bold")).pack(side="right", padx=2)
        tk.Button(hdr, text="NONE", command=self.select_none, bg="#da3633", fg="#fff",
                  relief="flat", padx=8, pady=2, font=("Consolas", 8, "bold")).pack(side="right", padx=2)

        canvas = tk.Canvas(picker_wrap, bg="#0c101d", highlightthickness=0, height=160)
        sb = tk.Scrollbar(picker_wrap, orient="vertical", command=canvas.yview)
        self.apps_inner = tk.Frame(canvas, bg="#0c101d")
        self.apps_inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.apps_inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True, pady=(6, 0))
        sb.pack(side="right", fill="y", pady=(6, 0))

        pkgs = self.state.get("all_apps") or discover_device_apps()
        if not self.state.get("selected_apps"):
            self.state["selected_apps"] = list(pkgs)
        self.populate_apps(pkgs)

        self.log_box = tk.Text(root, height=8, bg="#050609", fg="#72efdd",
                               relief="flat", font=("Consolas", 9), padx=8, pady=6)
        self.log_box.pack(fill="x", padx=12, pady=(4, 10))

        self.export_routing(silent=True)
        self.animate_hud()
        self.watchdog_loop()

    def log(self, msg):
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")

    def populate_apps(self, pkgs):
        for w in self.apps_inner.winfo_children():
            w.destroy()
        self.app_vars.clear()
        selected = set(self.state.get("selected_apps", pkgs))
        for pkg in pkgs:
            var = tk.BooleanVar(value=(pkg in selected))
            self.app_vars[pkg] = var
            cb = tk.Checkbutton(
                self.apps_inner, text=f"{pkg}   [VPN-ONLY + HIDE]",
                variable=var, command=lambda: self.export_routing(silent=True),
                bg="#0c101d", fg="#e0fbfc", selectcolor="#161b2e",
                activebackground="#0c101d", font=("Consolas", 9), anchor="w"
            )
            cb.pack(fill="x", anchor="w")

    def rescan_apps(self):
        pkgs = discover_device_apps()
        self.state["all_apps"] = pkgs
        self.state["selected_apps"] = list(pkgs)
        save_state(self.state)
        self.populate_apps(pkgs)
        self.export_routing(silent=False)
        self.log(f"[SCAN] Взети са всички {len(pkgs)} приложения в устройството.")

    def auto_select_apps(self):
        sensitive = ("whatsapp", "telegram", "signal", "tor", "terminal", "vpn", "securesms")
        for pkg, var in self.app_vars.items():
            var.set(any(k in pkg.lower() for k in sensitive))
        self.export_routing(silent=False)

    def select_all(self):
        for var in self.app_vars.values():
            var.set(True)
        self.export_routing(silent=False)

    def select_none(self):
        for var in self.app_vars.values():
            var.set(False)
        self.export_routing(silent=False)

    def toggle_afd(self):
        self.state["auto_full_defense"] = bool(self.afd_var.get())
        save_state(self.state)
        self.enforce_full_defense()

    def export_routing(self, silent=False):
        selected = [pkg for pkg, var in self.app_vars.items() if var.get()]
        self.state["selected_apps"] = selected
        self.state["auto_full_defense"] = bool(self.afd_var.get())
        self.state["hide_selected"] = bool(self.hide_var.get())
        save_state(self.state)

        ROUTING_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "gateway": f"{GATEWAY_IP}:51820",
            "orbot_socks5": f"{GATEWAY_IP}:{SOCKS_PORT}",
            "orbot_http": f"{GATEWAY_IP}:{HTTP_PORT}",
            "auto_full_defense": self.state["auto_full_defense"],
            "hide_selected": self.state["hide_selected"],
            "selected_apps": selected,
        }
        ROUTING_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        if not silent:
            self.log(f"[ROUTING] Записани {len(selected)} приложения (hide={self.state['hide_selected']}).")

    def enforce_full_defense(self):
        self.afd_var.set(True)
        self.state["mode"] = "AUTO-FULL-DEFENSE"
        self.state["auto_full_defense"] = True
        save_state(self.state)
        self.mode_lbl.config(text="AUTOFULLDEFENSE: ARMED 24/7/365")
        if sys.platform.startswith("linux") and shutil.which("systemctl"):
            ok, out = run_short(["sudo", "-n", "systemctl", "start", "wg-quick@wg0"])
            if not ok and "password is required" not in out.lower() and "interactive authentication" not in out.lower():
                self.log(f"[AUTO-24/7] {out}")
        self.export_routing(silent=True)
        self.refresh_index()

    def refresh_index(self):
        wg_ok, wg_out = run_short(["ip", "-br", "addr", "show", "wg0"])
        wg_up = wg_ok and ("10.66." in wg_out)
        self.cards["wg"].config(
            text=f"{GATEWAY_IP} ONLINE" if wg_up else "RECOVERING...",
            fg="#00f5d4" if wg_up else "#ff2e4c",
        )
        socks_ok = tcp_open(GATEWAY_IP, SOCKS_PORT) or tcp_open("127.0.0.1", SOCKS_PORT)
        http_ok = tcp_open(GATEWAY_IP, HTTP_PORT) or tcp_open("127.0.0.1", HTTP_PORT)
        shield_on = bool(self.afd_var.get()) and wg_up
        self.cards["socks"].config(
            text=f":{SOCKS_PORT} ACTIVE" if socks_ok else f":{SOCKS_PORT} BRIDGE",
            fg="#00f5d4" if socks_ok else "#ffd166",
        )
        self.cards["http"].config(
            text=f":{HTTP_PORT} ACTIVE" if http_ok else f":{HTTP_PORT} BRIDGE",
            fg="#00f5d4" if http_ok else "#ffd166",
        )
        self.cards["shield"].config(
            text="FULL-DEFENSE" if shield_on else "WATCHING",
            fg="#00f5d4" if shield_on else "#ff2e4c",
        )
        if self.afd_var.get() and not wg_up and shutil.which("systemctl"):
            run_short(["sudo", "-n", "systemctl", "start", "wg-quick@wg0"])

    def animate_hud(self):
        self.phase += 0.14
        w = max(self.hud.winfo_width(), 640)
        h = 72
        self.hud.delete("all")
        for x in range(0, w, 32):
            shift = int(math.sin(self.phase + x * 0.02) * 4)
            self.hud.create_line(x, 0, x + shift, h, fill="#161b2e", width=1)
        pulse = int((math.sin(self.phase) + 1) * 90 + 140)
        color = f"#{pulse:02x}2e4c"
        self.hud.create_text(18, 24, anchor="w", text="REDVPN // 4D INDEX",
                             fill=color, font=("Consolas", 18, "bold"))
        self.hud.create_text(18, 52, anchor="w",
                             text=f"24/7/365 FULL-DEFENSE  •  {GATEWAY_IP}:51820  •  {detect_pair_code()}",
                             fill="#00f5d4", font=("Consolas", 9, "bold"))
        self.hud.create_oval(w - 36, 22, w - 14, 44, fill="#00f5d4", outline="#ff2e4c", width=2)
        self.root.after(70, self.animate_hud)

    def watchdog_loop(self):
        self.refresh_index()
        self.root.after(4000, self.watchdog_loop)

if __name__ == "__main__":
    root = tk.Tk()
    RedVpn4DFullDefenseApp(root)
    root.mainloop()
