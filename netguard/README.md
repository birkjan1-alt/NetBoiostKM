# NetGuard

Ikona w zasobniku Windows 11 pokazująca urządzenia w Twojej sieci i pozwalająca je rozłączyć.

## Instalacja
1. Zainstaluj Python 3.10+ ze strony python.org (zaznacz "Add to PATH").
2. W folderze z plikami: `pip install pystray pillow`
3. Uruchom: `pythonw netguard.py`

Ikona pojawi się przy zegarze (jeśli jej nie widać, kliknij strzałkę "^" i przeciągnij ją na pasek).
Kliknij ikonę, aby zobaczyć listę urządzeń (IP, nazwa, MAC).

## Autostart
Win+R -> `shell:startup` -> wstaw skrót do `pythonw.exe C:\sciezka\netguard.py`.

## Rozłączanie
Odbywa się przez blokadę MAC na routerze. Uzupełnij `router.py` pod swój model routera.
