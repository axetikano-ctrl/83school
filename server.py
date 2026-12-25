import os, json, time, uuid, hmac, hashlib, shutil
from pathlib import Path
from urllib.parse import parse_qsl, unquote, quote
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
ORDER_STATUSES = ["new", "processing", "done", "cancel"]

def spk(body, cone, extra=""):
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 200'><rect width='200' height='200' fill='%23161616'/>"
           + body + cone + extra + "</svg>")
    return "data:image/svg+xml;utf8," + quote(svg)
IMGS = [
 spk("<rect x='60' y='30' width='80' height='140' rx='12' fill='%23242424'/>", "<circle cx='100' cy='120' r='30' fill='%233a3a3a'/><circle cx='100' cy='120' r='12' fill='%23161616'/><circle cx='100' cy='60' r='10' fill='%233a3a3a'/>"),
 spk("<rect x='40' y='70' width='120' height='60' rx='30' fill='%23242424'/>", "<circle cx='70' cy='100' r='18' fill='%233a3a3a'/><circle cx='130' cy='100' r='18' fill='%233a3a3a'/>"),
 spk("<rect x='40' y='50' width='120' height='100' rx='8' fill='%23242424'/>", "<circle cx='80' cy='100' r='26' fill='%233a3a3a'/><circle cx='130' cy='80' r='12' fill='%233a3a3a'/><circle cx='130' cy='120' r='12' fill='%233a3a3a'/>"),
 spk("<rect x='50' y='40' width='100' height='120' rx='14' fill='%23242424'/>", "<circle cx='100' cy='110' r='34' fill='%233a3a3a'/><circle cx='100' cy='110' r='14' fill='%23161616'/><rect x='70' y='55' width='60' height='10' rx='5' fill='%233a3a3a'/>"),
 spk("<rect x='45' y='60' width='110' height='80' rx='10' fill='%23242424'/>", "<circle cx='100' cy='100' r='30' fill='%233a3a3a'/><circle cx='100' cy='100' r='10' fill='%23161616'/>"),
 spk("<rect x='85' y='40' width='30' height='90' rx='15' fill='%23242424'/>", "<circle cx='100' cy='55' r='14' fill='%233a3a3a'/><rect x='80' y='140' width='40' height='20' rx='6' fill='%233a3a3a'/>"),
]
SEED = [
 {"title":"JBL PartyBox 310","price":4200000,"old_price":4700000,"category":"Для тусовок","status":"active","views":182,"orders":3,"rating":4.8,"reviews":64,"badge":"ХИТ",
  "descr":"Мощная портативная колонка для вечеринок: 240 Вт, световое шоу, защита IPX4, до 18 часов работы.","specs":{"Мощность":"240 Вт","Автономность":"18 ч","Защита":"IPX4","Вес":"17.4 кг","Bluetooth":"5.1"},"photo":IMGS[0]},
 {"title":"JBL Charge 5","price":1350000,"old_price":1600000,"category":"Портативные","status":"active","views":240,"orders":6,"rating":4.9,"reviews":120,"badge":"ХИТ",
  "descr":"Карманная мощь: 40 Вт, функция powerbank, IP67, 20 часов музыки.","specs":{"Мощность":"40 Вт","Автономность":"20 ч","Защита":"IP67","Вес":"0.96 кг"},"photo":IMGS[1]},
 {"title":"Marshall Stanmore II","price":3600000,"old_price":0,"category":"Домашние","status":"reserved","views":150,"orders":1,"rating":4.7,"reviews":38,"badge":"",
  "descr":"Классический рок-дизайн и фирменный звук Marshall для дома.","specs":{"Мощность":"80 Вт","Питание":"сеть","Bluetooth":"5.0","Вес":"4.65 кг"},"photo":IMGS[2]},
 {"title":"Sony SRS-XV800","price":5100000,"old_price":5600000,"category":"Для тусовок","status":"active","views":120,"orders":0,"rating":4.6,"reviews":21,"badge":"НОВИНКА",
  "descr":"Огромный звук и подсветка для больших вечеринок, караоке-входы.","specs":{"Автономность":"25 ч","Защита":"IPX4","Караоке":"да"},"photo":IMGS[3]},
 {"title":"Yamaha NS-SW100","price":2400000,"old_price":0,"category":"Сабвуферы","status":"sold","views":210,"orders":4,"rating":4.8,"reviews":52,"badge":"",
  "descr":"Активный сабвуфер 100 Вт для глубокого баса дома.","specs":{"Мощность":"100 Вт","Динамик":"20 см","Вес":"12 кг"},"photo":IMGS[4]},
 {"title":"Беспроводной микрофон UHF","price":900000,"old_price":1100000,"category":"Аксессуары","status":"sold","views":95,"orders":2,"rating":4.5,"reviews":17,"badge":"",
  "descr":"Двойной беспроводной микрофон для караоке и выступлений.","specs":{"Каналы":"2","Дальность":"50 м","Питание":"AA"},"photo":IMGS[5]},
]

app = FastAPI(title="AudioTehnika.UZ")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
MEM = {"products": [], "users": {}, "orders": [], "seq": 1, "oseq": 1}

def conn():
    if not DATABASE_URL: return None
    try:
        import psycopg; return psycopg.connect(DATABASE_URL, autocommit=True)
    except Exception: return None

def init_db():
    c = conn()
    if not c: return
    with c.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS at_products(id SERIAL PRIMARY KEY,title TEXT,price BIGINT,old_price BIGINT DEFAULT 0,category TEXT,descr TEXT,specs TEXT,photo TEXT,status TEXT DEFAULT 'active',views BIGINT DEFAULT 0,orders BIGINT DEFAULT 0,rating REAL DEFAULT 4.7,reviews INT DEFAULT 0,badge TEXT DEFAULT '',created BIGINT,sold_at BIGINT)""")
        cur.execute("CREATE TABLE IF NOT EXISTS at_users(id TEXT PRIMARY KEY,phone TEXT,name TEXT,username TEXT,registered BOOLEAN DEFAULT FALSE,created BIGINT)")
        cur.execute("CREATE TABLE IF NOT EXISTS at_orders(oid TEXT PRIMARY KEY,uid TEXT,items TEXT,total BIGINT,status TEXT DEFAULT 'new',created BIGINT)")
        cur.execute("SELECT COUNT(*) FROM at_products"); n = cur.fetchone()[0]
        if n == 0:
            for s in SEED:
                cur.execute("INSERT INTO at_products(title,price,old_price,category,descr,specs,photo,status,views,orders,rating,reviews,badge,created,sold_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (s["title"],s["price"],s["old_price"],s["category"],s["descr"],json.dumps(s["specs"],ensure_ascii=False),s["photo"],s["status"],s["views"],s["orders"],s["rating"],s["reviews"],s["badge"],int(time.time()),int(time.time()) if s["status"]=="sold" else None))
    c.close()
    if not conn():
        for s in SEED:
            p = dict(s); p["id"] = MEM["seq"]; MEM["seq"] += 1; p["specs"] = json.dumps(s["specs"], ensure_ascii=False)
            p["created"] = int(time.time()); p["sold_at"] = int(time.time()) if s["status"]=="sold" else None
            MEM["products"].append(p)

def row2p(r):
    return {"id":r[0],"title":r[1],"price":int(r[2]),"old_price":int(r[3] or 0),"category":r[4],"descr":r[5],"specs":r[6],"photo":r[7],"status":r[8],"views":int(r[9]),"orders":int(r[10]),"rating":float(r[11] or 4.7),"reviews":int(r[12] or 0),"badge":r[13] or "","created":int(r[14]),"sold_at":int(r[15]) if r[15] else None}
def all_products():
    c = conn()
    if c:
        with c.cursor() as cur:
            cur.execute("SELECT id,title,price,old_price,category,descr,specs,photo,status,views,orders,rating,reviews,badge,created,sold_at FROM at_products ORDER BY id DESC")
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
            cur.execute("""INSERT INTO at_products(id,title,price,old_price,category,descr,specs,photo,status,views,orders,rating,reviews,badge,created,sold_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
              ON CONFLICT(id) DO UPDATE SET title=EXCLUDED.title,price=EXCLUDED.price,old_price=EXCLUDED.old_price,category=EXCLUDED.category,descr=EXCLUDED.descr,specs=EXCLUDED.specs,photo=EXCLUDED.photo,status=EXCLUDED.status,views=EXCLUDED.views,orders=EXCLUDED.orders,rating=EXCLUDED.rating,reviews=EXCLUDED.reviews,badge=EXCLUDED.badge,sold_at=EXCLUDED.sold_at""",
              (p["id"],p["title"],p["price"],p.get("old_price",0),p["category"],p["descr"],p["specs"],p["photo"],p["status"],p["views"],p["orders"],p.get("rating",4.7),p.get("reviews",0),p.get("badge",""),p["created"],p["sold_at"]))
        c.close()
    else:
        MEM["products"] = [x for x in MEM["products"] if x["id"] != p["id"]] + [p]
def del_p(pid):
    c = conn()
    if c:
        with c.cursor() as cur: cur.execute("DELETE FROM at_products WHERE id=%s", (pid,))
        c.close()
    else: MEM["products"] = [x for x in MEM["products"] if x["id"] != pid]

def get_user(uid):
    c = conn()
    if c:
        with c.cursor() as cur: cur.execute("SELECT phone,name,username,registered FROM at_users WHERE id=%s", (uid,)); r = cur.fetchone()
        c.close()
        if r: return {"phone":r[0],"name":r[1],"username":r[2],"registered":bool(r[3])}
        return None
    return MEM["users"].get(uid)
def save_user(uid, u):
    c = conn()
    if c:
        with c.cursor() as cur:
            cur.execute("INSERT INTO at_users(id,phone,name,username,registered,created) VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET phone=EXCLUDED.phone,name=EXCLUDED.name,username=EXCLUDED.username,registered=EXCLUDED.registered",
              (uid,u.get("phone",""),u.get("name",""),u.get("username",""),u.get("registered",False),int(time.time())))
        c.close()
    else: MEM["users"][uid] = u

def parse_init(init):
    try:
        pairs = dict(parse_qsl(init, keep_blank_values=True)); h = pairs.pop("hash", None)
        if not h: return None
        chk = "\n".join(f"{k}={v}" for k,v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, chk.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc, h): return None
        return json.loads(unquote(pairs.get("user","{}")))
    except Exception: return None
def admin_of(req):
    u = parse_init(req.headers.get("X-Init-Data",""))
    return u if u and str(u.get("id")) in ADMIN_IDS else None
async def check_sub(uid):
    if not BOT_TOKEN or not uid: return False
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember", params={"chat_id":CHANNEL,"user_id":int(uid)}) as r: d = await r.json()
        return d.get("ok") and d["result"].get("status") in ("member","administrator","creator","restricted")
    except Exception: return False

class PIn(BaseModel):
    title:str; price:int; old_price:int=0; category:str; descr:str=""; specs:dict={}; photo:str=""; status:str="active"; rating:float=4.7; reviews:int=0; badge:str=""
class StatusIn(BaseModel): status:str
class RegIn(BaseModel): id:str; phone:str=""; name:str="user"; username:str=""
class OrderItem(BaseModel): id:int; qty:int=1
class OrderIn(BaseModel): items:list[OrderItem]; contact:str=""
class OStatusIn(BaseModel): status:str

@app.on_event("startup")
def startup():
    try: init_db()
    except Exception as e: print("init_db failed:", e)
def serve_index(): return HTMLResponse(INDEX.read_text(encoding="utf-8"))
@app.get("/")
def index(): return serve_index()
@app.get("/api/health")
def health(): return {"ok":True}
@app.get("/api/config")
def config(): return {"channel":CHANNEL,"channel_link":CHANNEL_LINK,"tiktok":TIKTOK,"instagram":INSTAGRAM,"manager_link":MANAGER_LINK,"cats":CATS,"statuses":STATUSES,"webapp":WEBAPP_URL}
@app.get("/api/me")
async def me(request: Request, id:str=""):
    u = parse_init(request.headers.get("X-Init-Data","")); uid = str(u["id"]) if u else id
    usr = get_user(uid) or {}
    return {"subscribed": await check_sub(uid), "is_admin": bool(u and str(u.get("id")) in ADMIN_IDS), "uid":uid,
            "registered": bool(usr.get("registered")), "phone": usr.get("phone",""), "name": usr.get("name",""), "username": usr.get("username","")}
@app.post("/api/register")
def register(r: RegIn, request: Request):
    if request.headers.get("X-Admin-Id") not in ADMIN_IDS: raise HTTPException(403,"bot only")
    u = get_user(r.id) or {}
    u.update(phone=r.phone, name=r.name[:40], username=r.username.lstrip('@').lower(), registered=True)
    save_user(r.id, u); return {"ok":True}
@app.get("/api/products")
def products(status:str="", category:str="", q:str="", sort:str="new", avail:str=""):
    ps = all_products()
    if status: ps = [p for p in ps if p["status"]==status]
    if avail=="1": ps = [p for p in ps if p["status"]=="active"]
    if category: ps = [p for p in ps if p["category"]==category]
    if q:
        ql=q.lower(); ps=[p for p in ps if ql in p["title"].lower() or ql in p["descr"].lower()]
    if sort=="price_asc": ps.sort(key=lambda p:p["price"])
    elif sort=="price_desc": ps.sort(key=lambda p:-p["price"])
    elif sort=="popular": ps.sort(key=lambda p:-p["views"])
    elif sort=="rating": ps.sort(key=lambda p:-p["rating"])
    else: ps.sort(key=lambda p:-p["created"])
    return {"items":ps}
@app.get("/api/products/{pid}")
def product(pid:int):
    p=get_p(pid)
    if not p: raise HTTPException(404,"not found")
    return p
@app.post("/api/view")
def view(pid:int):
    p=get_p(pid)
    if p: p["views"]+=1; save_p(p)
    return {"ok":True}
@app.get("/api/stats")
def stats():
    ps=all_products()
    return {"active":sum(p["status"]=="active" for p in ps),"reserved":sum(p["status"]=="reserved" for p in ps),"sold":sum(p["status"]=="sold" for p in ps),"views":sum(p["views"] for p in ps)}
@app.post("/api/products")
def create(p:PIn, request:Request):
    if not admin_of(request): raise HTTPException(403,"admin only")
    nid=max([x["id"] for x in all_products()],default=0)+1
    np={"id":nid,"title":p.title,"price":p.price,"old_price":p.old_price,"category":p.category,"descr":p.descr,"specs":json.dumps(p.specs,ensure_ascii=False),"photo":p.photo,"status":p.status if p.status in STATUSES else "active","views":0,"orders":0,"rating":p.rating,"reviews":p.reviews,"badge":p.badge,"created":int(time.time()),"sold_at":int(time.time()) if p.status=="sold" else None}
    save_p(np); return np
@app.put("/api/products/{pid}")
def update(pid:int,p:PIn,request:Request):
    if not admin_of(request): raise HTTPException(403,"admin only")
    old=get_p(pid)
    if not old: raise HTTPException(404,"not found")
    old.update(title=p.title,price=p.price,old_price=p.old_price,category=p.category,descr=p.descr,specs=json.dumps(p.specs,ensure_ascii=False),photo=p.photo,status=p.status if p.status in STATUSES else old["status"],rating=p.rating,reviews=p.reviews,badge=p.badge)
    old["sold_at"]=int(time.time()) if old["status"]=="sold" else None
    save_p(old); return old
@app.post("/api/products/{pid}/status")
def set_status(pid:int,s:StatusIn,request:Request):
    if not admin_of(request): raise HTTPException(403,"admin only")
    p=get_p(pid)
    if not p: raise HTTPException(404,"not found")
    p["status"]=s.status if s.status in STATUSES else p["status"]; p["sold_at"]=int(time.time()) if p["status"]=="sold" else None
    save_p(p); return p
@app.delete("/api/products/{pid}")
def delete(pid:int,request:Request):
    if not admin_of(request): raise HTTPException(403,"admin only")
    p=get_p(pid)
    if not p: raise HTTPException(404,"not found")
    del_p(pid); return {"ok":True,"deleted":p}
@app.post("/api/upload")
async def upload(request:Request,file:UploadFile=File(...)):
    if not admin_of(request): raise HTTPException(403,"admin only")
    ext=(file.filename or "img").rsplit(".",1)[-1].lower()
    if ext not in ("jpg","jpeg","png","webp"): raise HTTPException(400,"bad ext")
    name=uuid.uuid4().hex[:12]+"."+ext
    with open(UPDIR/name,"wb") as f: shutil.copyfileobj(file.file,f)
    return {"url":"/static/uploads/"+name}
@app.post("/api/order")
async def order(o:OrderIn,request:Request):
    u=parse_init(request.headers.get("X-Init-Data",""))
    uid=str(u["id"]) if u else ""
    usr=get_user(uid) or {}
    if u and not usr.get("registered"): raise HTTPException(400,"not registered")
    items=[]; total=0
    for it in o.items:
        p=get_p(it.id)
        if not p: continue
        q=max(1,min(9,it.qty)); items.append({"id":p["id"],"title":p["title"],"price":p["price"],"qty":q}); total+=p["price"]*q
        p["orders"]+=q; save_p(p)
    if not items: raise HTTPException(400,"empty")
    oid=uuid.uuid4().hex[:10]
    rec={"oid":oid,"uid":uid,"items":json.dumps(items,ensure_ascii=False),"total":total,"status":"new","created":int(time.time())}
    c=conn()
    if c:
        with c.cursor() as cur: cur.execute("INSERT INTO at_orders(oid,uid,items,total,status,created) VALUES(%s,%s,%s,%s,%s,%s)",(oid,uid,rec["items"],total,"new",rec["created"]))
        c.close()
    else: MEM["orders"].insert(0,rec)
    lines="\n".join(f"• {i['title']} ×{i['qty']} — {i['price']*i['qty']:,} сум" for i in items)
    who=f"@{u.get('username')}" if u and u.get("username") else (usr.get("name") or "гость")
    text=(f"🛒 <b>Заказ</b> <code>{oid}</code>\n{lines}\n💵 <b>{total:,} сум</b>\n👤 {who} id <code>{uid or '?'}</code>\n📱 {usr.get('phone') or o.contact or '—'}")
    if BOT_TOKEN and MANAGER_ID:
        async with aiohttp.ClientSession() as s: await s.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",json={"chat_id":int(MANAGER_ID),"text":text,"parse_mode":"HTML"})
    return {"ok":True,"oid":oid,"total":total}
@app.get("/api/orders")
def orders(request:Request, uid:str=""):
    u=parse_init(request.headers.get("X-Init-Data","")); me_id=str(u["id"]) if u else uid
    c=conn()
    if c:
        with c.cursor() as cur:
            if admin_of(request) and not uid: cur.execute("SELECT oid,uid,items,total,status,created FROM at_orders ORDER BY created DESC LIMIT 100")
            else: cur.execute("SELECT oid,uid,items,total,status,created FROM at_orders WHERE uid=%s ORDER BY created DESC LIMIT 100",(me_id,))
            rows=[{"oid":r[0],"uid":r[1],"items":json.loads(r[2]),"total":int(r[3]),"status":r[4],"created":int(r[5])} for r in cur.fetchall()]
        c.close(); return {"items":rows}
    return {"items":[o for o in MEM["orders"] if (admin_of(request) and not uid) or o["uid"]==me_id]}
@app.post("/api/orders/{oid}/status")
def order_status(oid:str,s:OStatusIn,request:Request):
    if not admin_of(request): raise HTTPException(403,"admin only")
    st=s.status if s.status in ORDER_STATUSES else "new"
    c=conn()
    if c:
        with c.cursor() as cur: cur.execute("UPDATE at_orders SET status=%s WHERE oid=%s",(st,oid))
        c.close()
    else:
        for o in MEM["orders"]:
            if o["oid"]==oid: o["status"]=st
    return {"ok":True}
app.mount("/static",StaticFiles(directory="frontend"),name="static")
@app.get("/{full_path:path}")
def fallback(full_path:str):
    if full_path.startswith("api/"): raise HTTPException(404)
    return serve_index()
if __name__=="__main__":
    import uvicorn; uvicorn.run(app,host="0.0.0.0",port=int(os.getenv("PORT","8000")))