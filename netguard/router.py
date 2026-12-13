"""Rozłączanie urządzeń przez panel Twojego routera.

Jedyny niezawodny i uczciwy sposób wyrzucenia urządzenia z sieci to blokada
na routerze (filtr MAC / lista zablokowanych). Każdy router robi to inaczej,
więc tę funkcję trzeba dopasować do modelu.

Uzupełnij zmienne poniżej i ciało funkcji block() / unblock().
"""

ROUTER_IP = "192.168.1.1"
ROUTER_USER = "admin"
ROUTER_PASSWORD = ""  # hasło do panelu routera


def block(ip: str, mac: str):
    """Zablokuj urządzenie (po MAC) na routerze."""
    # PRZYKŁAD SZKIELETU (po dopasowaniu do routera):
    #   import requests
    #   s = requests.Session()
    #   s.post(f"http://{ROUTER_IP}/login", data={"user": ROUTER_USER, "pass": ROUTER_PASSWORD})
    #   s.post(f"http://{ROUTER_IP}/macfilter/add", data={"mac": mac})
    raise NotImplementedError(
        "Nie skonfigurowano routera. Edytuj router.py - potrzebny jest model Twojego routera."
    )


def unblock(mac: str):
    raise NotImplementedError("Nie skonfigurowano routera.")
