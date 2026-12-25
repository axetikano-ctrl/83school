"""banner.py — находит твой баннер в frontend/banners (самый свежий welcome*/banner*).
Ничего не рисует и не генерирует: используется только твой файл."""
from pathlib import Path

DIR = Path("frontend/banners")
EXT = (".png", ".jpg", ".jpeg", ".webp")
NAMES = ["welcome.png", "welcome.jpg", "welcome.jpeg", "welcome.webp",
         "banner.png", "banner.jpg", "banner.jpeg", "banner.webp",
         "audiotehnika.png", "audiotehnika.jpg", "audio.png", "audio.jpg"]

def find_banner():
    cands = []
    for n in NAMES:
        p = DIR / n
        if p.exists(): cands.append(p)
    for pat in ("welcome*", "banner*", "audiotehnika*", "audio*"):
        for p in DIR.glob(pat):
            if p.suffix.lower() in EXT and p.is_file(): cands.append(p)
    if not cands: return None
    return max(cands, key=lambda p: p.stat().st_mtime)

if __name__ == "__main__":
    print("banner:", find_banner())