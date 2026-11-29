"""bot.py — sTONks: команды, приём Stars-оплат (товары и кошелёк), /give, /wallet"""
import asyncio, logging, re
from pathlib import Path
import aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo,
                           MenuButtonWebApp, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, FSInputFile)
from aiogram.utils.markdown import hbold
from config import BOT_TOKEN, WEBAPP_URL

API = WEBAPP_URL.rstrip('/')
CHANNEL = 'https://t.me/sTONks_shopuzb'
MANAGER_LINK = 'https://t.me/logistickon'
MANAGER_USERNAME = 'logistickon'
ADMIN_ID = 8062748340
PHONE_RE = re.compile(r"^\+?\d{9,15}$")
TIMEOUT = aiohttp.ClientTimeout(total=15)
BANNER_DIR = Path('frontend/banners')
WELCOME_NAMES = ['welcome.png', 'welcome.jpg', 'welcome.jpeg', 'welcome.webp']
logging.basicConfig(level=logging.INFO)
log = logging.getLogger('stonks-bot')
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
flow = {}

def welcome_file():
    for n in WELCOME_NAMES:
        p = BANNER_DIR / n
        if p.exists(): return p
    return None

async def api_get(path):
    try:
        async with aiohttp.ClientSession(timeout=TIMEOUT) as s:
            async with s.get(API + path) as r:
                return await r.json() if r.status == 200 else None
    except Exception:
        log.exception('api_get %s', path); return None

async def api_post(path, data, staff_id=None, admin=False):
    try:
        h = {}
        if admin: h['X-Admin-Id'] = str(ADMIN_ID)
        elif staff_id: h['X-Staff-Id'] = str(staff_id)
        async with aiohttp.ClientSession(timeout=TIMEOUT) as s:
            async with s.post(API + path, json=data, headers=h) as r:
                try: body = await r.json()
                except Exception: body = {}
                return r.status, body
    except Exception:
        log.exception('api_post %s', path); return 0, {}

async def staff_id(m: types.Message):
    if m.from_user.id == ADMIN_ID: return ('admin', str(ADMIN_ID))
    mgr = await api_get('/api/shop/manager')
    if mgr and str(m.from_user.id) == mgr.get('id'): return ('staff', str(m.from_user.id))
    return (None, None)

def kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Открыть магазин", web_app=WebAppInfo(url=API))],
        [InlineKeyboardButton(text="Канал", url=CHANNEL),
         InlineKeyboardButton(text="Менеджер", url=MANAGER_LINK)]])

CONTACT_KB = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True,
                                 keyboard=[[KeyboardButton(text="Отправить контакт", request_contact=True)]])

async def welcome(m: types.Message):
    wf = welcome_file()
    if wf:
        try:
            await m.answer_photo(FSInputFile(wf),
                caption='🟢 sTONks — баланс в звёздах, товары сразу с баланса. Жми «Открыть магазин».',
                reply_markup=kb())
            return
        except Exception as e:
            log.warning('welcome photo failed: %s', e)
    await m.answer(
        f"🟢 {hbold(m.from_user.first_name or 'друг')}, ты в sTONks Shop!\n\n"
        "⭐ Баланс пополняется звёздами 1:1 и тратится на товары\n"
        "🎮 Игры — на демо-баллах (фри-кейс, промокоды)\n\n👇 Открывай:",
        parse_mode="HTML", reply_markup=kb())

@dp.message(CommandStart())
async def start(m: types.Message):
    uid = str(m.from_user.id)
    if (m.from_user.username or "").lower() == MANAGER_USERNAME:
        await api_post("/api/shop/setmanager", {"id": uid}, admin=True)
        await m.answer("✅ Ты менеджер заказов: сюда приходят заказы и оплаты, команды стаффа в /help.")
    me = await api_get(f"/api/shop/me?id={uid}")
    if not (me and me.get("registered")):
        flow[uid] = {'step': 'reg'}
        await m.answer("🟢 Регистрация.\n\n📱 Отправь контакт КНОПКОЙ или напиши номер текстом (+998XXXXXXXXX):",
                       reply_markup=CONTACT_KB)
    else:
        await welcome(m)

@dp.message(Command("help"))
async def help(m: types.Message):
    role, _ = await staff_id(m)
    txt = ("🟢 sTONks — команды\n\n👤 /start /id /wallet /subcheck /help\n")
    if role:
        txt += ("\n🛠 Стафф:\n/addstars [id] N — демо-баллы\n/give <id> <stars> — закинуть звёзды на баланс\n"
                "/prob list | /prob case_free 1 1 1 97\n/prob case_paid 1 1 1 1 46 50 | /prob wheel 1 1 1 1 96\n"
                "/promo add CODE 500 100 | /promo list\n/reset <id> | /resetall yes\n")
    if m.from_user.id == ADMIN_ID:
        txt += "\n👑 /setmanager <id> | /moveid old new\nПерешли сообщение → ID отправителя\n"
    await m.answer(txt)

@dp.message(Command("id"))
async def my_id(m: types.Message):
    await m.answer(f"🆔 Твой ID: <code>{m.from_user.id}</code>\n@{m.from_user.username or 'нет'}", parse_mode="HTML")

@dp.message(Command("wallet"))
async def wallet(m: types.Message):
    d = await api_get(f"/api/shop/me?id={m.from_user.id}")
    if not d: return await m.answer("⚠️ Сервер недоступен")
    await m.answer(f"⭐ Баланс кошелька: {d.get('wallet',0)} Stars\n🎮 Демо-баллы: {d.get('stars',0)}\n\nПополнить: в мини-аппе кнопка «+».")

@dp.message(Command("subcheck"))
async def subcheck(m: types.Message):
    d = await api_get(f"/api/shop/me?id={m.from_user.id}")
    if not d: return await m.answer("⚠️ Сервер недоступен")
    diag = d.get("sub_diag", {})
    await m.answer(f"🔍 Подписка: {'✅' if d.get('subscribed') else '❌'} · <code>{diag.get('status','?')}</code>\nРегистрация: {'✅' if d.get('registered') else '❌'}", parse_mode="HTML")

@dp.message(Command("give"))
async def give(m: types.Message):
    role, sid = await staff_id(m)
    if not role: return await m.answer("⛔ Только стафф")
    parts = (m.text or "").split()
    if len(parts) != 3: return await m.answer("Формат: /give <id> <stars>")
    st, d = await api_post("/api/shop/wallet_credit", {"id": parts[1], "stars": int(parts[2])}, staff_id=sid, admin=(role == 'admin'))
    await m.answer(f"✅ Баланс {parts[1]}: {d.get('wallet')} Stars" if st == 200 else f"⚠️ {d}")

@dp.message(Command("addstars"))
async def addstars(m: types.Message):
    role, sid = await staff_id(m)
    if not role: return await m.answer("⛔ Только стафф")
    parts = (m.text or "").split()
    uid, amount = str(m.from_user.id), 100
    if len(parts) == 3: uid, amount = parts[1], int(parts[2])
    elif len(parts) == 2: amount = int(parts[1])
    st, d = await api_post("/api/shop/addstars", {"id": uid, "amount": amount}, staff_id=sid, admin=(role == 'admin'))
    if st == 0: return await m.answer("⚠️ Сервер недоступен")
    if st != 200: return await m.answer(f"⚠️ {d}")
    await m.answer(f"✅ Демо-баллы {uid}: {d.get('stars')}")

@dp.message(Command("prob"))
async def prob(m: types.Message):
    role, sid = await staff_id(m)
    if not role: return await m.answer("⛔ Только стафф")
    parts = (m.text or "").split()
    if len(parts) < 2: return await m.answer("Формат: /prob list | /prob case_paid 1 1 1 1 46 50")
    if parts[1] == "list":
        d = await api_get("/api/shop/prob")
        if not d: return await m.answer("⚠️ Сервер недоступен")
        lines = []
        for k in ("case_free", "case_paid", "wheel"):
            lines.append(f"• {k}:")
            for it in d[k]:
                nm = "NFT" if it["prize"] == "NFT" else f'{it["prize"]}⭐'
                lines.append(f"    {nm} → {it['chance']}%")
        return await m.answer("📊 Шансы:\n\n" + "\n".join(lines))
    key = parts[1]
    if key not in ("case_free", "case_paid", "wheel"): return await m.answer("Ключ: case_free / case_paid / wheel")
    try: vals = [int(x) for x in parts[2:]]
    except ValueError: return await m.answer("Числами")
    st, d = await api_post("/api/shop/setprob", {"key": key, "chances": vals}, staff_id=sid, admin=(role == 'admin'))
    if st == 200:
        await m.answer(f"✅ {key}:\n" + "\n".join(f"{it['prize']} → {it['chance']}%" for it in d["table"]))
    elif st == 0: await m.answer("⚠️ Сервер недоступен")
    else: await m.answer(f"⚠️ {d}")

@dp.message(Command("promo"))
async def promo(m: types.Message):
    role, sid = await staff_id(m)
    if not role: return await m.answer("⛔ Только стафф")
    parts = (m.text or "").split()
    if len(parts) >= 2 and parts[1] == "list":
        st, d = await api_post("/api/shop/promo_list", {}, staff_id=sid, admin=(role == 'admin'))
        if st != 200: return await m.answer(f"⚠️ {d}")
        if not d.get("promos"): return await m.answer("Промокодов пока нет")
        return await m.answer("🎟 Промокоды:\n" + "\n".join(f"{p['code']} · +{p['reward']} · {p['uses']}/{p['max_uses']}" for p in d["promos"]))
    if len(parts) == 5 and parts[1] == "add":
        st, d = await api_post("/api/shop/promo_create", {"code": parts[2], "reward": int(parts[3]), "max_uses": int(parts[4])}, staff_id=sid, admin=(role == 'admin'))
        return await m.answer(f"✅ Промокод {d.get('code')} создан" if st == 200 else f"⚠️ {d}")
    await m.answer("Формат: /promo add CODE 500 100 | /promo list")

@dp.message(Command("resetall"))
async def resetall(m: types.Message):
    role, sid = await staff_id(m)
    if not role: return await m.answer("⛔ Только стафф")
    parts = (m.text or "").split()
    if len(parts) < 2 or parts[1] != 'yes':
        return await m.answer("⚠️ Сбросить ВСЕ демо-балансы до 0?\nПодтверди: /resetall yes")
    st, d = await api_post("/api/shop/resetall", {"confirm": True}, staff_id=sid, admin=(role == 'admin'))
    if st == 200: await m.answer(f"✅ Сброшено у {d.get('reset')} пользователей")
    elif st == 0: await m.answer("⚠️ Сервер недоступен")
    else: await m.answer(f"⚠️ {d}")

@dp.message(Command("reset"))
async def resetone(m: types.Message):
    role, sid = await staff_id(m)
    if not role: return await m.answer("⛔ Только стафф")
    parts = (m.text or "").split()
    if len(parts) != 2: return await m.answer("Формат: /reset <id>")
    st, d = await api_post("/api/shop/resetone", {"id": parts[1]}, staff_id=sid, admin=(role == 'admin'))
    await m.answer("✅ Баланс сброшен" if st == 200 else f"⚠️ {d}")

@dp.message(Command("setmanager"))
async def setmanager(m: types.Message):
    if m.from_user.id != ADMIN_ID: return await m.answer("⛔ Только админ")
    parts = (m.text or "").split()
    mid = parts[1] if len(parts) > 1 else str(m.from_user.id)
    st, _ = await api_post("/api/shop/setmanager", {"id": mid}, admin=True)
    await m.answer("✅ Менеджер установлен" if st == 200 else "⚠️ Ошибка")

@dp.message(Command("moveid"))
async def moveid(m: types.Message):
    if m.from_user.id != ADMIN_ID: return await m.answer("⛔ Только админ")
    parts = (m.text or "").split()
    if len(parts) != 3: return await m.answer("Формат: /moveid old new")
    st, d = await api_post("/api/shop/moveid", {"old": parts[1], "new": parts[2]}, admin=True)
    await m.answer("✅ Перенесено" if st == 200 else f"⚠️ {d}")

@dp.pre_checkout_query()
async def pre_checkout(q: types.PreCheckoutQuery):
    await q.answer(ok=True)

@dp.message(F.successful_payment)
async def on_paid(m: types.Message):
    sp = m.successful_payment
    payload = sp.invoice_payload
    if payload.startswith("WALLET:"):
        _, uid, stars = payload.split(":", 2)
        st, d = await api_post("/api/shop/wallet_credit", {"id": uid, "stars": int(stars)}, admin=True)
        await m.answer(f"✅ Баланс пополнен на {stars} ⭐\nТекущий баланс: {d.get('wallet')} Stars.\nТрать в магазине кнопкой «С баланса».", parse_mode="HTML")
        return
    st, d = await api_post("/api/shop/markpaid", {"oid": payload}, admin=True)
    await m.answer(f"✅ Оплата получена: {sp.total_amount} ⭐\nЗаказ <code>{payload}</code> оплачен. Менеджер выдаст товар.", parse_mode="HTML")
    if st == 200:
        o = d.get("order", {})
        mgr = await api_get('/api/shop/manager')
        if mgr and mgr.get('id'):
            try:
                await bot.send_message(int(mgr['id']),
                    f"💰 <b>ОПЛАЧЕН заказ</b> <code>{payload}</code>\n🛒 {o.get('product')} · {o.get('options')}\n"
                    f"⭐ {o.get('amount')} звёзд\n👤 id <code>{o.get('uid')}</code>\nВыдай товар.", parse_mode="HTML")
            except Exception as e:
                log.warning('manager notify failed: %s', e)

@dp.message(F.contact)
async def on_contact(m: types.Message):
    uid = str(m.from_user.id)
    st, d = await api_post("/api/shop/register", {"id": uid, "phone": m.contact.phone_number,
        "name": m.from_user.first_name or "user", "username": m.from_user.username or ""})
    if st == 0: return await m.answer("⚠️ Сервер недоступен")
    if st != 200: return await m.answer(f"⚠️ Ошибка: {d}")
    flow.pop(uid, None)
    await m.answer("✅ Регистрация пройдена.", reply_markup=ReplyKeyboardRemove())
    await welcome(m)

@dp.message(F.forward_from)
async def fwd_id(m: types.Message):
    if m.from_user.id != ADMIN_ID: return
    await m.answer(f"🆔 ID отправителя: <code>{m.forward_from.id}</code> · {m.forward_from.first_name}", parse_mode="HTML")

@dp.message(F.text)
async def text_reg(m: types.Message):
    uid = str(m.from_user.id)
    f = flow.get(uid)
    if not f or f.get('step') != 'reg': return
    t = m.text.strip().replace(' ', '').replace('-', '').replace('(', '').replace(')', '')
    if not PHONE_RE.match(t):
        return await m.answer("⚠️ Кнопка контакта или номер целиком: +998XXXXXXXXX")
    st, d = await api_post("/api/shop/register", {"id": uid, "phone": t,
        "name": m.from_user.first_name or "user", "username": m.from_user.username or ""})
    if st == 0: return await m.answer("⚠️ Сервер недоступен")
    if st != 200: return await m.answer(f"⚠️ Ошибка: {d}")
    flow.pop(uid, None)
    await m.answer("✅ Регистрация пройдена.")
    await welcome(m)

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    try:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="sTONks Shop", web_app=WebAppInfo(url=API)))
        log.info('menu button set')
    except Exception as e:
        log.warning('menu button failed: %s', e)
    await dp.start_polling(bot, skip_updates=True, handle_signals=False,
                           allowed_updates=["message", "callback_query", "pre_checkout_query"])

if __name__ == '__main__':
    asyncio.run(main())