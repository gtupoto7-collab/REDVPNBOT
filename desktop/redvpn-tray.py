import subprocess, sys, tkinter as tk

def run_cmd(args):
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def set_on():
    run_cmd(["wg-quick", "up", "redvpn-wg"])
    status.set("STATUS: ON")

def set_off():
    run_cmd(["wg-quick", "down", "redvpn-wg"])
    status.set("STATUS: OFF")

def set_auto():
    if sys.platform.startswith("linux"):
        run_cmd(["systemctl", "enable", "--now", "redvpn-auto.service"])
    status.set("STATUS: AUTO (PERSISTENT)")

root = tk.Tk()
root.title("REDVPN")
root.geometry("260x130")
root.configure(bg="#111114")
status = tk.StringVar(value="STATUS: READY")
tk.Label(root, textvariable=status, fg="#ff3b30", bg="#111114", font=("Consolas", 11, "bold")).pack(pady=10)
row = tk.Frame(root, bg="#111114")
row.pack()
tk.Button(row, text="ON", width=6, command=set_on).pack(side="left", padx=4)
tk.Button(row, text="OFF", width=6, command=set_off).pack(side="left", padx=4)
tk.Button(row, text="AUTO", width=8, command=set_auto).pack(side="left", padx=4)
root.mainloop()
