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
import time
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


def default_gateway():
    m = re.search(r"0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)", run(["route", "print", "-4"]))
    return m.group(1) if m else ""


def ping(ip):
    """True, jeśli urządzenie odpowiedziało na ping."""
    return "TTL=" in run(["ping", "-n", "2", "-w", "700", str(ip)], timeout=6).upper()


def neighbors():
    """{ip: (mac, stan)} z tablicy sąsiadów Windows."""
    res = {}
    ps = ("Get-NetNeighbor -AddressFamily IPv4 | ForEach-Object "
          "{ '{0} {1} {2}' -f $_.IPAddress, $_.LinkLayerAddress, $_.State }")
    for line in run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], timeout=15).splitlines():
        p = line.split()
        if len(p) == 3 and re.fullmatch(r"([0-9A-Fa-f]{2}-){5}[0-9A-Fa-f]{2}", p[1]):
            res[p[0]] = (p[1].lower(), p[2])
    if not res:  # zapas: arp -a (bez informacji o stanie)
        for ip, mac in re.findall(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-f]{2}(?:-[0-9a-f]{2}){5})",
                                  run(["arp", "-a"]), re.I):
            res[ip] = (mac.lower(), "Unknown")
    return res


OUI = {
    "00:17:F2": "Apple", "3C:22:FB": "Apple", "F0:18:98": "Apple", "A4:83:E7": "Apple",
    "DC:A6:32": "Raspberry Pi", "B8:27:EB": "Raspberry Pi", "E4:5F:01": "Raspberry Pi",
    "00:1A:11": "Google", "F4:F5:D8": "Google", "3C:5A:B4": "Google",
    "FC:A6:67": "Amazon", "44:65:0D": "Amazon", "74:C2:46": "Amazon",
    "00:12:FB": "Samsung", "8C:F5:A3": "Samsung", "34:14:5F": "Samsung", "5C:0A:5B": "Samsung",
    "00:9A:CD": "Huawei", "48:46:FB": "Huawei", "E8:CD:2D": "Huawei", "F4:C7:14": "Huawei",
    "98:DA:C4": "TP-Link", "50:C7:BF": "TP-Link", "C0:06:C3": "TP-Link", "14:EB:B6": "TP-Link",
    "00:1D:7E": "Cisco/Linksys", "00:0C:42": "MikroTik", "4C:5E:0C": "MikroTik",
    "28:6C:07": "Xiaomi", "64:09:80": "Xiaomi", "F8:A4:5F": "Xiaomi", "50:8F:4C": "Xiaomi",
    "00:50:56": "VMware", "08:00:27": "VirtualBox", "00:15:5D": "Hyper-V",
    "A0:36:9F": "Intel", "3C:97:0E": "Intel", "00:1B:21": "Intel",
    "00:04:4B": "NVIDIA", "00:1E:C2": "Apple", "AC:BC:32": "Apple",
    "F0:D1:A9": "Apple", "D8:BB:C1": "Micro-Star (MSI)", "00:D8:61": "Micro-Star (MSI)",
    "18:C0:4D": "Giga-Byte", "00:24:1D": "Giga-Byte", "30:9C:23": "Micro-Star (MSI)",
    "00:04:20": "Slim Devices", "00:0E:58": "Sonos", "5C:AA:FD": "Sonos",
    "B0:34:95": "Apple", "2C:F0:EE": "Apple", "70:3A:CB": "Google (Nest)",
    "00:1C:B3": "Apple", "04:D9:F5": "ASUS", "1C:87:2C": "ASUS", "2C:56:DC": "ASUS",
    "00:1F:3B": "Intel", "70:85:C2": "ASRock", "BC:5F:F4": "ASRock",
    "E8:9F:80": "Belkin", "94:10:3E": "Belkin", "00:0F:66": "Cisco/Linksys",
    "24:5A:4C": "Ubiquiti", "FC:EC:DA": "Ubiquiti", "78:8A:20": "Ubiquiti",
    "00:E0:4C": "Realtek", "52:54:00": "QEMU/KVM",
}


def vendor(mac):
    mac = mac.upper().replace("-", ":")
    if mac[0:8] in OUI:
        return OUI[mac[0:8]]
    try:  # losowy (prywatny) MAC w telefonach: drugi znak = 2,6,A,E
        if int(mac[1], 16) & 2:
            return "telefon/urządzenie (prywatny MAC)"
    except Exception:
        pass
    return "-"


def _name_dns(ip):
    try:
        return socket.gethostbyaddr(ip)[0].split(".")[0]
    except Exception:
        return ""


def _name_netbios(ip):
    out = run(["nbtstat", "-A", ip], timeout=4)
    m = re.search(r"^\s*(\S+)\s+<00>\s+UNIQUE", out, re.M)
    return m.group(1) if m else ""


def _name_mdns(ip):
    """Zapytanie mDNS (reverse) do samego urządzenia - działa dla Apple, Google, drukarek."""
    try:
        parts = ip.split(".")[::-1]
        qname = ".".join(parts) + ".in-addr.arpa"
        q = b"\x00\x01\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00"
        for lab in qname.split("."):
            q += bytes([len(lab)]) + lab.encode()
        q += b"\x00\x00\x0c\x00\x01"
        sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sk.settimeout(1.2)
        sk.sendto(q, (ip, 5353))
        data, _ = sk.recvfrom(1500)
        sk.close()
        # wyciągnij ostatnią etykietę tekstową z odpowiedzi
        txt = data[12 + len(q) - 12:]
        name = re.findall(rb"[A-Za-z0-9][A-Za-z0-9\- _']{2,}", txt)
        for n in name:
            n = n.decode(errors="ignore")
            if n.lower() not in ("local", "in-addr", "arpa"):
                return n
    except Exception:
        pass
    return ""


def hostname(ip):
    return _name_dns(ip) or _name_netbios(ip) or _name_mdns(ip) or "-"


def scan():
    """Zwraca listę (ip, nazwa, producent, mac) urządzeń, które TERAZ są w sieci (/24)."""
    me = local_ip()
    net = ipaddress.ip_network(f"{me}/24", strict=False)
    hosts = [str(h) for h in net.hosts()]
    with ThreadPoolExecutor(64) as ex:
        replied = {h for h, ok in zip(hosts, ex.map(ping, hosts)) if ok}
    time.sleep(1.5)  # daj Windowsowi czas na uaktualnienie stanów ARP
    found = {}
    for ip, (mac, state) in neighbors().items():
        try:
            if ipaddress.ip_address(ip) not in net or ip == me:
                continue
        except ValueError:
            continue
        if mac == "ff-ff-ff-ff-ff-ff" or mac.startswith("01-00-5e"):
            continue
        # tylko urządzenia, które odpowiedziały na ping albo mają świeży wpis ARP;
        # stare wpisy (Stale/Unreachable/Incomplete) po wyłączeniu Wi-Fi są pomijane
        if ip in replied or state in ("Reachable", "Permanent"):
            found[ip] = mac
    found[me] = "(ten komputer)"
    try:  # log diagnostyczny: %TEMP%\\netguard.log
        import os
        with open(os.path.join(os.environ.get("TEMP", "."), "netguard.log"), "w", encoding="utf-8") as f:
            f.write(f"me={me} net={net}\nreplied={sorted(replied)}\nneighbors={neighbors()}\nfound={found}\n")
    except Exception:
        pass
    gw = default_gateway()
    with ThreadPoolExecutor(32) as ex:
        names = list(ex.map(hostname, found))
    rows = []
    for ip, n in zip(found, names):
        v = vendor(found[ip]) if ip != me else "-"
        if ip == me:
            n = socket.gethostname() + " (ten komputer)"
        else:
            if n == "-":
                n = f"{v} (nazwa nieznana)" if v not in ("-",) else "(nazwa nieznana)"
            if ip == gw:
                n += " (router)"
        rows.append((ip, n, v, found[ip]))
    rows.sort(key=lambda r: ipaddress.ip_address(r[0]))
    return rows, me


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("NetGuard - urządzenia w sieci")
        self.root.geometry("760x420")
        self.root.protocol("WM_DELETE_WINDOW", self.root.withdraw)
        self.me = None

        cols = ("ip", "name", "vendor", "mac")
        self.tree = ttk.Treeview(self.root, columns=cols, show="headings", selectmode="browse")
        for c, t, w in (("ip", "Adres IP", 110), ("name", "Nazwa urządzenia", 230),
                        ("vendor", "Producent", 160), ("mac", "Adres MAC", 130)):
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
        ip, name, _vendor, mac = self.tree.item(sel[0], "values")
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
