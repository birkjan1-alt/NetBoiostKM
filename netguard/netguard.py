"""NetGuard - ikona w zasobniku Windows 11: kto jest w Twojej sieci + rozłączanie.

Uruchomienie:  pythonw netguard.py   (albo python netguard.py)
Wymagania:     pip install pystray pillow
"""
import ipaddress
import re
import socket
import subprocess
import sys
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import messagebox, ttk

import pystray
from PIL import Image, ImageDraw

import router

NOWIN = 0x08000000 if sys.platform == "win32" else 0  # bez migających okien konsoli


def run(cmd, timeout=10):
    try:
        out = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, timeout=timeout,
                             creationflags=NOWIN).stdout
    except Exception:
        return ""
    for enc in ("utf-8", "cp852", "cp1250", "cp1252"):
        try:
            return out.decode(enc)
        except UnicodeDecodeError:
            pass
    return out.decode("utf-8", "ignore")


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    finally:
        s.close()


def ping(ip):
    run(["ping", "-n", "1", "-w", "400", str(ip)], timeout=3)


def hostname(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except Exception:
        return "-"


def scan():
    """Zwraca listę (ip, nazwa, mac) urządzeń w sieci lokalnej (/24)."""
    me = local_ip()
    net = ipaddress.ip_network(f"{me}/24", strict=False)
    with ThreadPoolExecutor(64) as ex:
        list(ex.map(ping, net.hosts()))
    found = {}
    for ip, mac in re.findall(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-f]{2}(?:[-:][0-9a-f]{2}){5})",
                              run(["arp", "-a"]), re.I):
        if ipaddress.ip_address(ip) in net and not ip.endswith(".255"):
            found[ip] = mac.lower()
    found.setdefault(me, "(ten komputer)")
    with ThreadPoolExecutor(32) as ex:
        names = list(ex.map(hostname, found))
    rows = [(ip, n, found[ip]) for ip, n in zip(found, names)]
    rows.sort(key=lambda r: ipaddress.ip_address(r[0]))
    return rows, me


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("NetGuard - urządzenia w sieci")
        self.root.geometry("640x380")
        self.root.protocol("WM_DELETE_WINDOW", self.root.withdraw)
        self.me = None

        cols = ("ip", "name", "mac")
        self.tree = ttk.Treeview(self.root, columns=cols, show="headings", selectmode="browse")
        for c, t, w in (("ip", "Adres IP", 130), ("name", "Nazwa urządzenia", 280), ("mac", "Adres MAC", 170)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w)
        self.tree.pack(fill="both", expand=True, padx=8, pady=8)

        bar = ttk.Frame(self.root)
        bar.pack(fill="x", padx=8, pady=(0, 8))
        self.status = ttk.Label(bar, text="")
        self.status.pack(side="left")
        ttk.Button(bar, text="Rozłącz zaznaczone", command=self.disconnect).pack(side="right")
        ttk.Button(bar, text="Odśwież", command=self.refresh).pack(side="right", padx=6)

        self.root.withdraw()
        self.icon = pystray.Icon("NetGuard", self.make_icon(), "NetGuard", pystray.Menu(
            pystray.MenuItem("Pokaż urządzenia", lambda: self.root.after(0, self.show), default=True),
            pystray.MenuItem("Odśwież", lambda: self.root.after(0, self.refresh)),
            pystray.MenuItem("Wyjdź", lambda: self.root.after(0, self.quit))))
        self.icon.run_detached()

    @staticmethod
    def make_icon():
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((4, 4, 60, 60), fill=(30, 120, 220, 255))
        for r in (10, 20, 30):  # symbol wi-fi
            d.arc((32 - r, 44 - r, 32 + r, 44 + r), 225, 315, fill="white", width=5)
        d.ellipse((28, 40, 36, 48), fill="white")
        return img

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.refresh()

    def refresh(self):
        self.status.config(text="Skanowanie sieci...")
        threading.Thread(target=self._scan_thread, daemon=True).start()

    def _scan_thread(self):
        try:
            rows, me = scan()
        except Exception as e:
            msg = f"Błąd: {type(e).__name__}: {e}"
            self.root.after(0, lambda: self.status.config(text=msg))
            return
        self.root.after(0, lambda: self._fill(rows, me))

    def _fill(self, rows, me):
        self.me = me
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            self.tree.insert("", "end", values=r)
        self.status.config(text=f"Znaleziono urządzeń: {len(rows)}")
        self.icon.title = f"NetGuard: {len(rows)} urządzeń"

    def disconnect(self):
        sel = self.tree.selection()
        if not sel:
            return messagebox.showinfo("NetGuard", "Zaznacz urządzenie na liście.")
        ip, name, mac = self.tree.item(sel[0], "values")
        if ip == self.me:
            return messagebox.showwarning("NetGuard", "To jest ten komputer.")
        if not messagebox.askyesno("NetGuard", f"Rozłączyć {name} ({ip})?"):
            return

        def work():
            try:
                router.block(ip, mac)
                msg = f"Zablokowano {ip} na routerze."
            except Exception as e:
                msg = f"Nie udało się: {e}"
            self.root.after(0, lambda: (messagebox.showinfo("NetGuard", msg), self.refresh()))
        threading.Thread(target=work, daemon=True).start()

    def quit(self):
        self.icon.stop()
        self.root.destroy()


if __name__ == "__main__":
    App().root.mainloop()
