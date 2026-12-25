import asyncio, logging, re
import aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, MenuButtonWebApp, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, FSInputFile
from config import BOT_TOKEN, WEBAPP_URL, CHANNEL, CHANNEL_LINK, TIKTOK, INSTAGRAM, ADMIN_IDS
from banner import ensure_banner, BANNER_PATH
logging.basicConfig(level=logging.INFO); log = logging.getLogger('at-bot')
bot = Bot(token=BOT_TOKEN); dp = Dispatcher(); flow = {}
PHONE_RE = re.compile(r"^\+?\d{9,15}$")

async def api_get(p, params=None):
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(WEBAPP_URL + '/api' + p, params=params or {}) as r: return await r.json() if r.status == 200 else {}
    except Exception: return {}
async def api_post(p, d, admin=False):
    h = {}
    if admin: h['X-Admin-Id'] = ADMIN_IDS[0]
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(WEBAPP_URL + '/api' + p, json=d, headers=h) as r: return r.status
    except Exception: return 0
async def sub(uid):
    d = await api_get('/me', {"id": uid}); return bool(d.get("subscribed"))
def lang_kb(): return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang_ru"), InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="lang_uz")]])
def kb(): return InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🟢 Открыть каталог", web_app=WebAppInfo(url=WEBAPP_URL))],
    [InlineKeyboardButton(text="Канал", url=CHANNEL_LINK), InlineKeyboardButton(text="TikTok", url=TIKTOK)],
    [InlineKeyboardButton(text="Instagram", url=INSTAGRAM)]])
def sub_kb(): return InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="Подписаться на канал", url=CHANNEL_LINK)],
    [InlineKeyboardButton(text="✅ Я подписался — проверить", callback_data="check_sub")]])
CKB = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True, keyboard=[[KeyboardButton(text="📱 Отправить контакт", request_contact=True)]])

async def send_banner(m, caption, markup):
    try:
        p = ensure_banner()
        await m.answer_photo(FSInputFile(p), caption=caption, parse_mode="HTML", reply_markup=markup)
    except Exception as e:
        log.warning("banner failed %s", e)
        await m.answer(caption, parse_mode="HTML", reply_markup=markup)
async def welcome(m, lang):
    cap = {"ru": "🔊 <b>AudioTehnika.UZ</b>\nТолько колонки. Только мощный звук.\nПокупка — по звонку: позвони и договорись.\nДоставка по всему Узбекистану.\n\n👇 Открывай каталог:",
           "uz": "🔊 <b>AudioTehnika.UZ</b>\nFaqat kolonkalar. Faqat kuchli ovoz.\nXarid — qo'ng'iroq orqali: qo'ng'iroq qiling va kelishing.\nButun O'zbekiston bo'ylab yetkazib berish.\n\n👇 Katalogni oching:"}[lang or "ru"]
    await send_banner(m, cap, kb())
async def ask_reg(m, lang):
    flow[str(m.from_user.id)] = {'step': 'reg', 'lang': lang}
    t = {"ru": "📱 Для заказов нужна регистрация.\nОтправь контакт КНОПКОЙ ниже или номер текстом (+998XXXXXXXXX):",
         "uz": "📱 Buyurtma uchun ro'yxatdan o'tish kerak.\nKontaktni TUGMA orqali yuboring yoki raqamni matn qilib yozing (+998XXXXXXXXX):"}[lang or "ru"]
    await m.answer(t, reply_markup=CKB)
async def after_lang(m, lang):
    if not await sub(m.from_user.id):
        t = {"ru": "🔊 Подпишись на канал, чтобы смотреть каталог:", "uz": "🔊 Katalogni ko'rish uchun kanalga obuna bo'ling:"}[lang or "ru"]
        return await send_banner(m, t, sub_kb())
    d = await api_get('/me', {"id": m.from_user.id})
    if not d.get("registered"): await ask_reg(m, lang)
    else: await welcome(m, lang)

@dp.message(CommandStart())
async def start(m: types.Message):
    d = await api_get('/me', {"id": m.from_user.id})
    if d.get("lang"): await after_lang(m, d["lang"])
    else: await send_banner(m, "🌐 Выберите язык / Tilni tanlang:", lang_kb())
@dp.callback_query(F.data.in_({"lang_ru", "lang_uz"}))
async def on_lang(c: types.CallbackQuery):
    lang = "ru" if c.data == "lang_ru" else "uz"
    await api_post('/lang', {"id": str(c.from_user.id), "lang": lang}, admin=True)
    await c.answer("OK"); await after_lang(c.message, lang)
@dp.callback_query(F.data == "check_sub")
async def check(c: types.CallbackQuery):
    d = await api_get('/me', {"id": c.from_user.id}); lang = d.get("lang") or "ru"
    if d.get("subscribed"):
        if not d.get("registered"): await ask_reg(c.message, lang)
        else: await welcome(c.message, lang)
        await c.answer("Подписка подтверждена")
    else: await c.answer("Ещё не вижу подписку / Obuna hali yo'q", show_alert=True)
@dp.message(F.contact)
async def on_contact(m: types.Message):
    f = flow.get(str(m.from_user.id), {}); lang = f.get('lang') or (await api_get('/me', {"id": m.from_user.id})).get("lang") or "ru"
    await api_post('/register', {"id": str(m.from_user.id), "phone": m.contact.phone_number, "name": m.from_user.first_name or "user", "username": m.from_user.username or "", "lang": lang}, admin=True)
    flow.pop(str(m.from_user.id), None)
    await m.answer("✅ Регистрация пройдена / Ro'yxatdan o'tdingiz.", reply_markup=ReplyKeyboardRemove()); await welcome(m, lang)
@dp.message(Command("admin"))
async def admin(m: types.Message):
    if str(m.from_user.id) not in ADMIN_IDS: return await m.answer("⛔ Только админ")
    await send_banner(m, "🛠 Админ-панель внутри каталога (вкладка «Админ»):", kb())
@dp.message(Command("id"))
async def myid(m: types.Message): await m.answer(f"🆔 {m.from_user.id}")
@dp.message(F.text)
async def text_reg(m: types.Message):
    f = flow.get(str(m.from_user.id))
    if not f or f.get('step') != 'reg': return
    t = m.text.strip().replace(' ', '').replace('-', '').replace('(', '').replace(')', '')
    if not PHONE_RE.match(t): return await m.answer("⚠️ Кнопка контакта или номер целиком: +998XXXXXXXXX")
    await api_post('/register', {"id": str(m.from_user.id), "phone": t, "name": m.from_user.first_name or "user", "username": m.from_user.username or "", "lang": f.get('lang', 'ru')}, admin=True)
    flow.pop(str(m.from_user.id), None)
    await m.answer("✅ Регистрация пройдена."); await welcome(m, f.get('lang', 'ru'))
async def main():
    try: ensure_banner()
    except Exception as e: log.warning("banner gen %s", e)
    await bot.delete_webhook(drop_pending_updates=True)
    try: await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Каталог", web_app=WebAppInfo(url=WEBAPP_URL)))
    except Exception as e: log.warning('menu %s', e)
    await dp.start_polling(bot, skip_updates=True, handle_signals=False)
if __name__ == '__main__': asyncio.run(main())