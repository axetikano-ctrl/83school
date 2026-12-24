import os, json, time, uuid, hmac, hashlib, shutil
from pathlib import Path
from urllib.parse import parse_qsl, unquote
import aiohttp
from fastapi import FastAPI, Request, HTTPException, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from config import BOT_TOKEN, CHANNEL, CHANNEL_LINK, TIKTOK, INSTAGRAM, ADMIN_IDS, MANAGER_ID, MANAGER_LINK, WEBAPP_URL, DATABASE_URL

INDEX = Path("frontend/index.html")
UPDIR = Path("frontend/uploads"); UPDIR.mkdir(parents=True, exist_ok=True)
CATS = ["Портативные", "Домашние", "Для тусовок", "Сабвуферы", "Аксессуары"]
STATUSES = ["active", "reserved", "sold"]

SEED = [
 {"title":"JBL PartyBox 310","price":4200000,"category":"Для тусовок","status":"active","views":182,"orders":3,
  "descr":"Мощная портативная колонка для вечеринок: 240 Вт, световое шоу, защита IPX4, до 18 часов работы.","specs":{"Мощность":"240 Вт","Автономность":"18 ч","Защита":"IPX4","Вес":"17.4 кг","Bluetooth":"5.1"},"photo":""},
 {"title":"JBL Charge 5","price":1350000,"category":"Портативные","status":"active","views":240,"orders":6,
  "descr":"Карманная мощь: 40 Вт,(powerbank) функция, IP67, 20 часов музыки.","specs":{"Мощность":"40 Вт","Автономность":"20 ч","Защита":"IP67","Вес":"0.96 кг"},"photo":""},
 {"title":"Marshall Stanmore II","price":3600000,"category":"Домашние","status":"reserved","views":150,"orders":1,
  "descr":"Классический рок-дизайн и фирменный звук Marshall для дома.","specs":{"Мощность":"80 Вт","Питание":"сеть","Bluetooth":"5.0","Вес":"4.65 кг"},"photo":""},
 {"title":"Sony SRS-XV800","price":5100000,"category":"Для тусовок","status":"active","views":120,"orders":0,
  "descr":"Огромный звук и подсветка для больших вечеринок, караоке-входы.","specs":{"Мощность":"—","Автономность":"25 ч","Защита":"IPX4","Караоке":"да"},"photo":""},
 {"title":"Yamaha NS-SW100","price":2400000,"category":"Сабвуферы","status":"sold","views":210,"orders":4,
  "descr":"Активный сабвуфер 100 Вт для глубокого баса дома.","specs":{"Мощность":"100 Вт","Динамик":"20 см","Вес":"12 кг"},"photo":""},
 {"title":"Беспроводной микрофон UHF","price":900000,"category":"Аксессуары","status":"sold","views":95,"orders":2,
  "descr":"Двойной беспроводной микрофон для караоке и выступлений.","specs":{"Каналы":"2","Дальность":"50 м","Питание":"AA"},"photo":""},
]

app = FastAPI(title="AudioTehnika.UZ")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
MEM = {"products": [], "seq": 1}

def conn():
    if not DATABASE_URL: return None
    try:
        import psycopg; return psycopg.connect(DATABASE_URL, autocommit=True)
    except Exception: return None

def init_db():
    c = conn()
    if not c: return
    with c.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS at_products(
            id SERIAL PRIMARY KEY, title TEXT, price BIGINT, category TEXT, descr TEXT,
            specs TEXT, photo TEXT, status TEXT DEFAULT 'active', views BIGINT DEFAULT 0,
            orders BIGINT DEFAULT 0, created BIGINT, sold_at BIGINT)""")
        cur.execute("SELECT COUNT(*) FROM at_products"); n = cur.fetchone()[0]
        if n == 0:
            for s in SEED:
                cur.execute("INSERT INTO at_products(title,price,category,descr,specs,photo,status,views,orders,created,sold_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (s["title"], s["price"], s["category"], s["descr"], json.dumps(s["specs"], ensure_ascii=False), s["photo"], s["status"], s["views"], s["orders"], int(time.time()), int(time.time()) if s["status"]=="sold" else None))
    c.close()
    if not conn():
        for s in SEED:
            p = dict(s); p["id"] = MEM["seq"]; MEM["seq"] += 1; p["specs"] = json.dumps(s["specs"], ensure_ascii=False)
            p["created"] = int(time.time()); p["sold_at"] = int(time.time()) if s["status"]=="sold" else None
            MEM["products"].append(p)

def row2p(r):
    return {"id": r[0], "title": r[1], "price": int(r[2]), "category": r[3], "descr": r[4], "specs": r[5],
            "photo": r[6], "status": r[7], "views": int(r[8]), "orders": int(r[9]), "created": int(r[10]), "sold_at": int(r[11]) if r[11] else None}

def all_products():
    c = conn()
    if c:
        with c.cursor() as cur:
            cur.execute("SELECT id,title,price,category,descr,specs,photo,status,views,orders,created,sold_at FROM at_products ORDER BY id DESC")
            rows = [row2p(r) for r in cur.fetchall()]
        c.close(); return rows
    return sorted(MEM["products"], key=lambda p: -p["id"])

def get_p(pid):
    for p in all_products():
        if p["id"] == pid: return p
    return None

def save_p(p):
    c = conn()
    if c:
        with c.cursor() as cur:
            cur.execute("""INSERT INTO at_products(id,title,price,category,descr,specs,photo,status,views,orders,created,sold_at)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT(id) DO UPDATE SET title=EXCLUDED.title,price=EXCLUDED.price,category=EXCLUDED.category,descr=EXCLUDED.descr,specs=EXCLUDED.specs,photo=EXCLUDED.photo,status=EXCLUDED.status,views=EXCLUDED.views,orders=EXCLUDED.orders,sold_at=EXCLUDED.sold_at""",
                (p["id"], p["title"], p["price"], p["category"], p["descr"], p["specs"], p["photo"], p["status"], p["views"], p["orders"], p["created"], p["sold_at"]))
        c.close()
    else:
        MEM["products"] = [x for x in MEM["products"] if x["id"] != p["id"]] + [p]

def del_p(pid):
    c = conn()
    if c:
        with c.cursor() as cur: cur.execute("DELETE FROM at_products WHERE id=%s", (pid,))
        c.close()
    else:
        MEM["products"] = [x for x in MEM["products"] if x["id"] != pid]

def parse_init(init):
    try:
        pairs = dict(parse_qsl(init, keep_blank_values=True))
        h = pairs.pop("hash", None)
        if not h: return None
        chk = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, chk.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc, h): return None
        return json.loads(unquote(pairs.get("user", "{}")))
    except Exception: return None

def admin_of(req):
    u = parse_init(req.headers.get("X-Init-Data", ""))
    return u if u and str(u.get("id")) in ADMIN_IDS else None

async def check_sub(uid):
    if not BOT_TOKEN or not uid: return False
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember", params={"chat_id": CHANNEL, "user_id": int(uid)}) as r: d = await r.json()
        return d.get("ok") and d["result"].get("status") in ("member","administrator","creator","restricted")
    except Exception: return False

class PIn(BaseModel):
    title: str; price: int; category: str; descr: str = ""; specs: dict = {}; photo: str = ""; status: str = "active"
class StatusIn(BaseModel): status: str
class OrderIn(BaseModel): product_id: int; contact: str = ""

@app.on_event("startup")
def startup():
    try: init_db()
    except Exception as e: print("init_db failed:", e)

def serve_index(): return HTMLResponse(INDEX.read_text(encoding="utf-8"))
@app.get("/")
def index(): return serve_index()
@app.get("/api/health")
def health(): return {"ok": True}
@app.get("/api/config")
def config():
    return {"channel": CHANNEL, "channel_link": CHANNEL_LINK, "tiktok": TIKTOK, "instagram": INSTAGRAM,
            "manager_link": MANAGER_LINK, "cats": CATS, "statuses": STATUSES, "webapp": WEBAPP_URL}
@app.get("/api/me")
async def me(request: Request, id: str = ""):
    u = parse_init(request.headers.get("X-Init-Data", ""))
    uid = str(u["id"]) if u else id
    return {"subscribed": await check_sub(uid), "is_admin": bool(u and str(u.get("id")) in ADMIN_IDS), "uid": uid}
@app.get("/api/products")
def products(status: str = "", category: str = "", q: str = "", sort: str = "new"):
    ps = all_products()
    if status: ps = [p for p in ps if p["status"] == status]
    if category: ps = [p for p in ps if p["category"] == category]
    if q:
        ql = q.lower(); ps = [p for p in ps if ql in p["title"].lower() or ql in p["descr"].lower()]
    if sort == "price_asc": ps.sort(key=lambda p: p["price"])
    elif sort == "price_desc": ps.sort(key=lambda p: -p["price"])
    elif sort == "popular": ps.sort(key=lambda p: -p["views"])
    else: ps.sort(key=lambda p: -p["created"])
    return {"items": ps}
@app.get("/api/products/{pid}")
def product(pid: int):
    p = get_p(pid)
    if not p: raise HTTPException(404, "not found")
    return p
@app.post("/api/view")
def view(pid: int):
    p = get_p(pid)
    if p: p["views"] += 1; save_p(p)
    return {"ok": True}
@app.get("/api/stats")
def stats():
    ps = all_products()
    return {"active": sum(p["status"]=="active" for p in ps), "reserved": sum(p["status"]=="reserved" for p in ps),
            "sold": sum(p["status"]=="sold" for p in ps), "views": sum(p["views"] for p in ps)}
@app.post("/api/products")
def create(p: PIn, request: Request):
    if not admin_of(request): raise HTTPException(403, "admin only")
    ps = all_products(); nid = max([x["id"] for x in ps], default=0) + 1
    np = {"id": nid, "title": p.title, "price": p.price, "category": p.category, "descr": p.descr,
          "specs": json.dumps(p.specs, ensure_ascii=False), "photo": p.photo, "status": p.status if p.status in STATUSES else "active",
          "views": 0, "orders": 0, "created": int(time.time()), "sold_at": int(time.time()) if p.status=="sold" else None}
    save_p(np); return np
@app.put("/api/products/{pid}")
def update(pid: int, p: PIn, request: Request):
    if not admin_of(request): raise HTTPException(403, "admin only")
    old = get_p(pid)
    if not old: raise HTTPException(404, "not found")
    old.update(title=p.title, price=p.price, category=p.category, descr=p.descr,
               specs=json.dumps(p.specs, ensure_ascii=False), photo=p.photo, status=p.status if p.status in STATUSES else old["status"])
    if old["status"] == "sold" and not old["sold_at"]: old["sold_at"] = int(time.time())
    if old["status"] != "sold": old["sold_at"] = None
    save_p(old); return old
@app.post("/api/products/{pid}/status")
def set_status(pid: int, s: StatusIn, request: Request):
    if not admin_of(request): raise HTTPException(403, "admin only")
    p = get_p(pid)
    if not p: raise HTTPException(404, "not found")
    p["status"] = s.status if s.status in STATUSES else p["status"]
    p["sold_at"] = int(time.time()) if p["status"]=="sold" else None
    save_p(p); return p
@app.delete("/api/products/{pid}")
def delete(pid: int, request: Request):
    if not admin_of(request): raise HTTPException(403, "admin only")
    p = get_p(pid)
    if not p: raise HTTPException(404, "not found")
    del_p(pid); return {"ok": True, "deleted": p}
@app.post("/api/upload")
async def upload(request: Request, file: UploadFile = File(...)):
    if not admin_of(request): raise HTTPException(403, "admin only")
    ext = (file.filename or "img").rsplit(".", 1)[-1].lower()
    if ext not in ("jpg","jpeg","png","webp"): raise HTTPException(400, "bad ext")
    name = uuid.uuid4().hex[:12] + "." + ext
    with open(UPDIR / name, "wb") as f: shutil.copyfileobj(file.file, f)
    return {"url": "/static/uploads/" + name}
@app.post("/api/order")
async def order(o: OrderIn, request: Request):
    u = parse_init(request.headers.get("X-Init-Data", ""))
    p = get_p(o.product_id)
    if not p: raise HTTPException(404, "not found")
    p["orders"] += 1; save_p(p)
    who = f"@{u.get('username')}" if u and u.get("username") else (u.get("first_name","гость") if u else "гость")
    text = (f"🛒 <b>Заказ</b>\n🔊 {p['title']}\n💵 {p['price']:,} сум\n👤 {who} id <code>{u.get('id') if u else '?'}</code>\n📱 {o.contact or '—'}")
    if BOT_TOKEN and MANAGER_ID:
        async with aiohttp.ClientSession() as s:
            await s.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json={"chat_id": int(MANAGER_ID), "text": text, "parse_mode": "HTML"})
    return {"ok": True}
app.mount("/static", StaticFiles(directory="frontend"), name="static")
@app.get("/{full_path:path}")
def fallback(full_path: str):
    if full_path.startswith("api/"): raise HTTPException(404)
    return serve_index()
if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT","8000")))