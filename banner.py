"""banner.py — рисует welcome-баннер AudioTehnika.UZ (чёрный + зелёный, колонка + эквалайзер).
Вызывается автоматически при старте бота; файл кладётся в frontend/banners/welcome.png."""
import os, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

OUT = Path("frontend/banners"); OUT.mkdir(parents=True, exist_ok=True)
BANNER_PATH = OUT / "welcome.png"
W, H = 1280, 720
BG_TOP = (10, 12, 10); BG_BOT = (6, 8, 6)
GR = (34, 197, 94); GR2 = (22, 163, 74); GRD = (14, 36, 23)
TX = (245, 245, 245); MUT = (154, 154, 154)

def font(size, bold=True):
    paths = (["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
              "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"] if bold else
             ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf",
              "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf",
              "/System/Library/Fonts/Supplemental/Arial.ttf"])
    for p in paths:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, size)
            except Exception: pass
    try: return ImageFont.load_default(size)
    except Exception: return ImageFont.load_default()

def radial_mask(cx, cy, r, alpha):
    m = Image.new("L", (W, H), 0)
    g = Image.radial_gradient("L").resize((r * 2, r * 2))
    g = g.point(lambda v: max(0, 255 - v))
    m.paste(g, (cx - r, cy - r))
    return m.point(lambda v: int(v * alpha))

def ensure_banner():
    if BANNER_PATH.exists(): return BANNER_PATH
    random.seed(7)
    top = Image.new("RGB", (W, H), BG_TOP); bot = Image.new("RGB", (W, H), BG_BOT)
    mask = Image.linear_gradient("L").resize((W, H))
    base = Image.composite(bot, top, mask)
    green = Image.new("RGB", (W, H), GR2)
    base = Image.composite(green, base, radial_mask(int(W * .82), int(H * .12), 520, .30))
    base = Image.composite(green, base, radial_mask(int(W * .12), int(H * .95), 460, .22))
    deep = Image.new("RGB", (W, H), GRD)
    base = Image.composite(deep, base, radial_mask(int(W * .30), int(H * .55), 420, .55))
    # grain
    noise = Image.effect_noise((W, H), 22)
    white = Image.new("RGB", (W, H), (255, 255, 255))
    base = Image.composite(white, base, noise.point(lambda v: int(v * .05)))
    d = ImageDraw.Draw(base, "RGBA")
    # speaker cabinet
    cx, cy = 300, 400
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle([cx - 130, cy - 210, cx + 130, cy + 210], 40, fill=GR2)
    glow = glow.filter(ImageFilter.GaussianBlur(46))
    base = ImageChops.screen(base, glow.point(lambda v: int(v * .5)))
    d = ImageDraw.Draw(base, "RGBA")
    d.rounded_rectangle([cx - 130, cy - 210, cx + 130, cy + 210], 40, fill=(24, 24, 24, 255), outline=GR2 + (255,), width=3)
    d.rounded_rectangle([cx - 108, cy - 188, cx + 108, cy + 188], 30, outline=(58, 58, 58, 255), width=2)
    # tweeter
    d.ellipse([cx - 46, cy - 150, cx + 46, cy - 58], fill=(36, 36, 36, 255), outline=GR + (255,), width=3)
    d.ellipse([cx - 20, cy - 124, cx + 20, cy - 84], fill=(16, 16, 16, 255))
    d.ellipse([cx - 8, cy - 112, cx + 8, cy - 96], fill=GR + (255,))
    # woofer
    d.ellipse([cx - 92, cy - 30, cx + 92, cy + 154], fill=(30, 30, 30, 255), outline=GR2 + (255,), width=4)
    d.ellipse([cx - 66, cy - 4, cx + 66, cy + 128], fill=(22, 22, 22, 255), outline=(58, 58, 58, 255), width=2)
    d.ellipse([cx - 30, cy + 32, cx + 30, cy + 92], fill=GRD + (255,), outline=GR + (255,), width=3)
    d.ellipse([cx - 10, cy + 52, cx + 10, cy + 72], fill=GR + (255,))
    # feet
    d.rounded_rectangle([cx - 100, cy + 214, cx - 60, cy + 232], 6, fill=(36, 36, 36, 255))
    d.rounded_rectangle([cx + 60, cy + 214, cx + 100, cy + 232], 6, fill=(36, 36, 36, 255))
    # equalizer
    heights = [70, 130, 190, 250, 210, 160, 230, 120, 180, 90, 150, 60]
    bx = 520; bw = 26; gap = 16; basey = 560
    for i, h in enumerate(heights):
        x = bx + i * (bw + gap)
        col = GR if i % 3 else GR2
        d.rounded_rectangle([x, basey - h, x + bw, basey], 8, fill=col + (235,))
        d.rounded_rectangle([x, basey - h, x + bw, basey - h + 10], 5, fill=(255, 255, 255, 90))
    d.rounded_rectangle([bx - 10, basey + 14, bx + len(heights) * (bw + gap), basey + 20], 4, fill=(58, 58, 58, 255))
    # top badge
    d.rounded_rectangle([520, 96, 760, 148], 26, outline=GR + (255,), width=2)
    d.text((548, 108), "AUDIO • UZ", font=font(26), fill=GR + (255,))
    # brand
    f_brand = font(88); f_tag = font(34, False); f_pill = font(28)
    brand = "AudioTehnika"; uz = ".UZ"
    d.text((520, 190), brand, font=f_brand, fill=TX + (255,))
    wbrand = d.textlength(brand, font=f_brand)
    d.text((520 + wbrand, 190), uz, font=f_brand, fill=GR + (255,))
    d.text((522, 300), "Только колонки. Только мощный звук.", font=f_tag, fill=MUT + (255,))
    d.text((522, 348), "Портативные · Домашние · Для тусовок", font=f_tag, fill=(120, 120, 120, 255))
    # pill
    pill = "Доставка по всему Узбекистану"
    pw = d.textlength(pill, font=f_pill)
    d.rounded_rectangle([520, 620, 520 + pw + 56, 676], 28, fill=GR + (255,))
    d.text((548, 632), pill, font=f_pill, fill=(4, 20, 10, 255))
    # vignette
    vig = radial_mask(W // 2, H // 2, 760, 1.0).point(lambda v: 255 - v)
    black = Image.new("RGB", (W, H), (0, 0, 0))
    base = Image.composite(black, base, vig.point(lambda v: int(v * .55)))
    base.save(BANNER_PATH, "PNG", optimize=True)
    return BANNER_PATH

if __name__ == "__main__":
    p = ensure_banner(); print("banner:", p)