import os, json, time, uuid, hmac, hashlib, shutil, threading
from pathlib import Path
from urllib.parse import parse_qsl, unquote, quote
import aiohttp
from fastapi import FastAPI, Request, HTTPException, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from config import BOT_TOKEN, CHANNEL, CHANNEL_LINK, TIKTOK, INSTAGRAM, MANAGER_PHONE, MANAGER_LINK, ADMIN_IDS, MANAGER_ID, WEBAPP_URL, DATABASE_URL

INDEX = Path("frontend/index.html")
UPDIR = Path("frontend/uploads"); UPDIR.mkdir(parents=True, exist_ok=True)
DATA = Path("data"); DATA.mkdir(exist_ok=True)
STORE = DATA / "store.json"
STATUSES = ["active", "reserved", "sold"]
LEAD_STATUSES = ["new", "processing", "done", "cancel"]
SEED_CATS = [{"name":"Портативные","icon":"i-spk","ord":0},{"name":"Домашние","icon":"i-home","ord":1},{"name":"Для тусовок","icon":"i-fire","ord":2},{"name":"Сабвуферы","icon":"i-box","ord":3},{"name":"Аксессуары","icon":"i-mic","ord":4}]
def spk(body, cone):
    return "data:image/svg+xml;utf8," + quote("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 200'><rect width='200' height='200' fill='%23161616'/>"+body+cone+"</svg>")
IMGS = [
 spk("<rect x='60' y='30' width='80' height='140' rx='12' fill='%23242424'/>","<circle cx='100' cy='120' r='30' fill='%233a3a3a'/><circle cx='100' cy='120' r='12' fill='%23161616'/><circle cx='100' cy='60' r='10' fill='%233a3a3a'/>"),
 spk("<rect x='40' y='70' width='120' height='60' rx='30' fill='%23242424'/>","<circle cx='70' cy='100' r='18' fill='%233a3a3a'/><circle cx='130' cy='100' r='18' fill='%233a3a3a'/>"),
 spk("<rect x='40' y='50' width='120' height='100' rx='8' fill='%23242424'/>","<circle cx='80' cy='100' r='26' fill='%233a3a3a'/><circle cx='130' cy='80' r='12' fill='%233a3a3a'/><circle cx='130' cy='120' r='12' fill='%233a3a3a'/>"),
 spk("<rect x='50' y='40' width='100' height='120' rx='14' fill='%23242424'/>","<circle cx='100' cy='110' r='34' fill='%233a3a3a'/><circle cx='100' cy='110' r='14' fill='%23161616'/><rect x='70' y='55' width='60' height='10' rx='5' fill='%233a3a3a'/>"),
 spk("<rect x='45' y='60' width='110' height='80' rx='10' fill='%23242424'/>","<circle cx='100' cy='100' r='30' fill='%233a3a3a'/><circle cx='100' cy='100' r='10' fill='%23161616'/>"),
 spk("<rect x='85' y='40' width='30' height='90' rx='15' fill='%23242424'/>","<circle cx='100' cy='55' r='14' fill='%233a3a3a'/><rect x='80' y='140' width='40' height='20' rx='6' fill='%233a3a3a'/>"),
]
SEED = [
 {"title":"JBL PartyBox 310","price":4200000,"old_price":4700000,"category":"Для тусовок","status":"active","views":182,"orders":3,"rating":4.8,"reviews":64,"badge":"ХИТ","descr":"Мощная портативная колонка для вечеринок: 240 Вт, световое шоу, IPX4, до 18 часов.","specs":{"Мощность":"240 Вт","Автономность":"18 ч","Защита":"IPX4","Вес":"17.4 кг"},"photo":IMGS[0]},
 {"title":"JBL Charge 5","price":1350000,"old_price":1600000,"category":"Портативные","status":"active","views":240,"orders":6,"rating":4.9,"reviews":120,"badge":"ХИТ","descr":"Карманная мощь: 40 Вт, powerbank, IP67, 20 часов музыки.","specs":{"Мощность":"40 Вт","Автономность":"20 ч","Защита":"IP67"},"photo":IMGS[1]},
 {"title":"Marshall Stanmore II","price":3600000,"old_price":0,"category":"Домашние","status":"reserved","views":150,"orders":1,"rating":4.7,"reviews":38,"badge":"","descr":"Классический рок-дизайн и фирменный звук Marshall для дома.","specs":{"Мощность":"80 Вт","Питание":"сеть","Bluetooth":"5.0"},"photo":IMGS[2]},
 {"title":"Sony SRS-XV800","price":5100000,"old_price":5600000,"category":"Для тусовок","status":"active","views":120,"orders":0,"rating":4.6,"reviews":21,"badge":"НОВИНКА","descr":"Огромный звук и подсветка для больших вечеринок, караоке-входы.","specs":{"Автономность":"25 ч","Защита":"IPX4","Караоке":"да"},"photo":IMGS[3]},
 {"title":"Yamaha NS-SW100","price":2400000,"old_price":0,"category":"Сабвуферы","status":"sold","views":210,"orders":4,"rating":4.8,"reviews":52,"badge":"","descr":"Активный сабвуфер 100 Вт для глубокого баса дома.","specs":{"Мощность":"100 Вт","Динамик":"20 см"},"photo":IMGS[4]},
 {"title":"Беспроводной микрофон UHF","price":900000,"old_price":1100000,"category":"Аксессуары","status":"sold","views":95,"orders":2,"rating":4.5,"reviews":17,"badge":"","descr":"Двойной беспроводной микрофон для караоке и выступлений.","specs":{"Каналы":"2","Дальность":"50 м"},"photo":IMGS[5]},
]
app = FastAPI(title="AudioTehnika.UZ")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
MEM = {"products": [], "users": {}, "leads": [], "cats": [], "seq": 1, "lseq": 1}
_lock = threading.Lock()
def conn():
    if not DATABASE_URL: return None
    try:
        import psycopg; return psycopg.connect(DATABASE_URL, autocommit=True)
    except Exception: return None
def persist():
    if conn(): return
    with _lock:
        try: STORE.write_text(json.dumps(MEM, ensure_ascii=False), encoding="utf-8")
        except Exception as e: print("persist failed", e)
def load_store():
    if STORE.exists():
        try:
            d = json.loads(STORE.read_text(encoding="utf-8"))
            for k in MEM:
                if k in d: MEM[k] = d[k]
        except Exception as e: print("load store failed", e)
def init_db():
    c = conn()
    if not c:
        load_store()
        if not MEM["cats"]: MEM["cats"] = [dict(x) for x in SEED_CATS]
        if not MEM["products"]:
            for s in SEED:
                p = dict(s); p["id"] = MEM["seq"]; MEM["seq"] += 1; p["specs"] = json.dumps(s["specs"], ensure_ascii=False)
                p["created"] = int(time.time()); p["sold_at"] = int(time.time()) if s["status"]=="sold" else None
                MEM["products"].append(p)
        persist(); return
    with c.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS at_cats(name TEXT PRIMARY KEY, icon TEXT, ord INT)")
        cur.execute("CREATE TABLE IF NOT EXISTS at_users(id TEXT PRIMARY KEY,phone TEXT,name TEXT,username TEXT,lang TEXT DEFAULT '',registered BOOLEAN DEFAULT FALSE,created BIGINT)")
        cur.execute("""CREATE TABLE IF NOT EXISTS at_products(id SERIAL PRIMARY KEY,title TEXT,price BIGINT,old_price BIGINT DEFAULT 0,category TEXT,descr TEXT,specs TEXT,photo TEXT,status TEXT DEFAULT 'active',views BIGINT DEFAULT 0,orders BIGINT DEFAULT 0,rating REAL DEFAULT 4.7,reviews INT DEFAULT 0,badge TEXT DEFAULT '',created BIGINT,sold_at BIGINT)""")
        cur.execute("CREATE TABLE IF NOT EXISTS at_leads(lid SERIAL PRIMARY KEY,uid TEXT,product_id INT,name TEXT,phone TEXT,status TEXT DEFAULT 'new',created BIGINT)")
        cur.execute("SELECT COUNT(*) FROM at_cats")
        if cur.fetchone()[0]==0:
            for x in SEED_CATS: cur.execute("INSERT INTO at_cats(name,icon,ord) VALUES(%s,%s,%s)",(x["name"],x["icon"],x["ord"]))
        cur.execute("SELECT COUNT(*) FROM at_products")
        if cur.fetchone()[0]==0:
            for s in SEED:
                cur.execute("INSERT INTO at_products(title,price,old_price,category,descr,specs,photo,status,views,orders,rating,reviews,badge,created,sold_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (s["title"],s["price"],s["old_price"],s["category"],s["descr"],json.dumps(s["specs"],ensure_ascii=False),s["photo"],s["status"],s["views"],s["orders"],s["rating"],s["reviews"],s["badge"],int(time.time()),int(time.time()) if s["status"]=="sold" else None))
    c.close()
def get_cats():
    c = conn()
    if c:
        with c.cursor() as cur: cur.execute("SELECT name,icon,ord FROM at_cats ORDER BY ord"); r=[{"name":x[0],"icon":x[1],"ord":x[2]} for x in cur.fetchall()]
        c.close(); return r
    return sorted(MEM["cats"], key=lambda x:x.get("ord",0))
def add_cat(name, icon):
    c = conn()
    if c:
        with c.cursor() as cur: cur.execute("INSERT INTO at_cats(name,icon,ord) VALUES(%s,%s,%s) ON CONFLICT(name) DO NOTHING",(name,icon,len(get_cats())))
        c.close()
    else:
        if not any(x["name"]==name for x in MEM["cats"]): MEM["cats"].append({"name":name,"icon":icon,"ord":len(MEM["cats"])}); persist()
def del_cat(name):
    rest=[x["name"] for x in get_cats() if x["name"]!=name]; fb=rest[0] if rest else "Другое"
    if not rest: add_cat("Другое","i-box")
    for p in all_products():
        if p["category"]==name: p["category"]=fb; save_p(p)
    c = conn()
    if c:
        with c.cursor() as cur: cur.execute("DELETE FROM at_cats WHERE name=%s",(name,))
        c.close()
    else: MEM["cats"]=[x for x in MEM["cats"] if x["name"]!=name]; persist()
def row2p(r):
    return {"id":r[0],"title":r[1],"price":int(r[2]),"old_price":int(r[3] or 0),"category":r[4],"descr":r[5],"specs":r[6],"photo":r[7],"status":r[8],"views":int(r[9]),"orders":int(r[10]),"rating":float(r[11] or 4.7),"reviews":int(r[12] or 0),"badge":r[13] or "","created":int(r[14]),"sold_at":int(r[15]) if r[15] else None}
def all_products():
    c = conn()
    if c:
        with c.cursor() as cur: cur.execute("SELECT id,title,price,old_price,category,descr,specs,photo,status,views,orders,rating,reviews,badge,created,sold_at FROM at_products ORDER BY id DESC"); r=[row2p(x) for x in cur.fetchall()]
        c.close(); return r
    return sorted(MEM["products"], key=lambda p:-p["id"])
def get_p(pid):
    for p in all_products():
        if p["id"]==pid: return p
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
        MEM["products"]=[x for x in MEM["products"] if x["id"]!=p["id"]]+[p]; persist()
def del_p(pid):
    c = conn()
    if c:
        with c.cursor() as cur: cur.execute("DELETE FROM at_products WHERE id=%s",(pid,))
        c.close()
    else: MEM["products"]=[x for x in MEM["products"] if x["id"]!=pid]; persist()
def get_user(uid):
    c = conn()
    if c:
        with c.cursor() as cur: cur.execute("SELECT phone,name,username,lang,registered FROM at_users WHERE id=%s",(uid,)); r=cur.fetchone()
        c.close()
        if r: return {"phone":r[0],"name":r[1],"username":r[2],"lang":r[3] or "","registered":bool(r[4])}
        return None
    return MEM["users"].get(uid)
def save_user(uid,u):
    c = conn()
    if c:
        with c.cursor() as cur:
            cur.execute("INSERT INTO at_users(id,phone,name,username,lang,registered,created) VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET phone=EXCLUDED.phone,name=EXCLUDED.name,username=EXCLUDED.username,lang=EXCLUDED.lang,registered=EXCLUDED.registered",
              (uid,u.get("phone",""),u.get("name",""),u.get("username",""),u.get("lang",""),u.get("registered",False),int(time.time())))
        c.close()
    else: MEM["users"][uid]=u; persist()
def parse_init(init):
    try:
        pairs=dict(parse_qsl(init,keep_blank_values=True)); h=pairs.pop("hash",None)
        if not h: return None
        chk="\n".join(f"{k}={v}" for k,v in sorted(pairs.items()))
        secret=hmac.new(b"WebAppData",BOT_TOKEN.encode(),hashlib.sha256).digest()
        calc=hmac.new(secret,chk.encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc,h): return None
        return json.loads(unquote(pairs.get("user","{}")))
    except Exception: return None
def admin_of(req):
    u=parse_init(req.headers.get("X-Init-Data",""))
    return u if u and str(u.get("id")) in ADMIN_IDS else None
async def check_sub(uid):
    if not BOT_TOKEN or not uid: return False
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember",params={"chat_id":CHANNEL,"user_id":int(uid)}) as r: d=await r.json()
        return d.get("ok") and d["result"].get("status") in ("member","administrator","creator","restricted")
    except Exception: return False
class PIn(BaseModel):
    title:str; price:int; old_price:int=0; category:str; descr:str=""; specs:dict={}; photo:str=""; status:str="active"; rating:float=4.7; reviews:int=0; badge:str=""
class StatusIn(BaseModel): status:str
class RegIn(BaseModel): id:str; phone:str=""; name:str="user"; username:str=""; lang:str=""
class LangIn(BaseModel): id:str; lang:str
class CatIn(BaseModel): name:str; icon:str="i-spk"
class LeadIn(BaseModel): product_id:int; name:str=""; phone:str=""
class LStatusIn(BaseModel): status:str
@app.on_event("startup")
def startup():
    try: init_db()
    except Exception as e: print("init_db failed:",e)
def serve_index(): return HTMLResponse(INDEX.read_text(encoding="utf-8"))
@app.get("/")
def index(): return serve_index()
@app.get("/api/health")
def health(): return {"ok":True}
@app.get("/api/config")
def config(): return {"channel":CHANNEL,"channel_link":CHANNEL_LINK,"tiktok":TIKTOK,"instagram":INSTAGRAM,"manager_link":MANAGER_LINK,"manager_phone":MANAGER_PHONE,"statuses":STATUSES,"webapp":WEBAPP_URL,"cats":get_cats()}
@app.get("/api/me")
async def me(request:Request,id:str=""):
    u=parse_init(request.headers.get("X-Init-Data","")); uid=str(u["id"]) if u else id
    usr=get_user(uid) or {}
    return {"subscribed":await check_sub(uid),"is_admin":bool(u and str(u.get("id")) in ADMIN_IDS),"uid":uid,"registered":bool(usr.get("registered")),"phone":usr.get("phone",""),"name":usr.get("name",""),"username":usr.get("username",""),"lang":usr.get("lang","")}
@app.post("/api/register")
def register(r:RegIn,request:Request):
    if request.headers.get("X-Admin-Id") not in ADMIN_IDS: raise HTTPException(403,"bot only")
    u=get_user(r.id) or {}
    u.update(phone=r.phone,name=r.name[:40],username=r.username.lstrip('@').lower(),registered=True)
    if r.lang: u["lang"]=r.lang
    save_user(r.id,u); return {"ok":True}
@app.post("/api/lang")
def set_lang(r:LangIn,request:Request):
    u=get_user(r.id) or {}; u["lang"]=r.lang; save_user(r.id,u); return {"ok":True}
@app.get("/api/cats")
def cats(): return {"cats":get_cats()}
@app.post("/api/cats")
def create_cat(c:CatIn,request:Request):
    if not admin_of(request): raise HTTPException(403,"admin only")
    n=c.name.strip()
    if not n: raise HTTPException(400,"empty")
    add_cat(n,c.icon); return {"ok":True,"cats":get_cats()}
@app.delete("/api/cats/{name}")
def remove_cat(name:str,request:Request):
    if not admin_of(request): raise HTTPException(403,"admin only")
    del_cat(name); return {"ok":True,"cats":get_cats()}
@app.get("/api/products")
def products(status:str="",category:str="",q:str="",sort:str="new",avail:str=""):
    ps=all_products()
    if status: ps=[p for p in ps if p["status"]==status]
    if avail=="1": ps=[p for p in ps if p["status"]=="active"]
    if category: ps=[p for p in ps if p["category"]==category]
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
def create(p:PIn,request:Request):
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
@app.post("/api/lead")
async def lead(l:LeadIn,request:Request):
    u=parse_init(request.headers.get("X-Init-Data","")); uid=str(u["id"]) if u else ""
    p=get_p(l.product_id)
    if not p: raise HTTPException(404,"not found")
    rec={"uid":uid,"product_id":l.product_id,"name":l.name or (u.get("first_name","") if u else ""),"phone":l.phone,"status":"new","created":int(time.time())}
    c=conn()
    if c:
        with c.cursor() as cur: cur.execute("INSERT INTO at_leads(uid,product_id,name,phone,status,created) VALUES(%s,%s,%s,%s,%s,%s)",(uid,l.product_id,rec["name"],l.phone,"new",rec["created"]))
        c.close()
    else:
        rec["lid"]=MEM["lseq"]; MEM["lseq"]+=1; MEM["leads"].insert(0,rec); persist()
    text=(f"📞 <b>Заявка на звонок</b>\n🔊 {p['title']}\n💵 {p['price']:,} сум\n👤 {rec['name'] or 'гость'} id <code>{uid or '?'}</code>\n📱 {l.phone or '—'}")
    if BOT_TOKEN and MANAGER_ID:
        async with aiohttp.ClientSession() as s: await s.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",json={"chat_id":int(MANAGER_ID),"text":text,"parse_mode":"HTML"})
    return {"ok":True}
@app.get("/api/leads")
def leads(request:Request,uid:str=""):
    u=parse_init(request.headers.get("X-Init-Data","")); me_id=str(u["id"]) if u else uid
    c=conn()
    if c:
        with c.cursor() as cur:
            if admin_of(request) and not uid: cur.execute("SELECT lid,uid,product_id,name,phone,status,created FROM at_leads ORDER BY lid DESC LIMIT 100")
            else: cur.execute("SELECT lid,uid,product_id,name,phone,status,created FROM at_leads WHERE uid=%s ORDER BY lid DESC LIMIT 100",(me_id,))
            r=[{"lid":x[0],"uid":x[1],"product_id":x[2],"name":x[3],"phone":x[4],"status":x[5],"created":int(x[6])} for x in cur.fetchall()]
        c.close(); return {"items":r}
    return {"items":[l for l in MEM["leads"] if (admin_of(request) and not uid) or l["uid"]==me_id]}
@app.post("/api/leads/{lid}/status")
def lead_status(lid:int,s:LStatusIn,request:Request):
    if not admin_of(request): raise HTTPException(403,"admin only")
    st=s.status if s.status in LEAD_STATUSES else "new"
    c=conn()
    if c:
        with c.cursor() as cur: cur.execute("UPDATE at_leads SET status=%s WHERE lid=%s",(st,lid))
        c.close()
    else:
        for l in MEM["leads"]:
            if l.get("lid")==lid: l["status"]=st
        persist()
    return {"ok":True}
app.mount("/static",StaticFiles(directory="frontend"),name="static")
@app.get("/{full_path:path}")
def fallback(full_path:str):
    if full_path.startswith("api/"): raise HTTPException(404)
    return serve_index()
if __name__=="__main__":
    import uvicorn; uvicorn.run(app,host="0.0.0.0",port=int(os.getenv("PORT","8000")))