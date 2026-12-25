import asyncio, logging, re
import aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, MenuButtonWebApp, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from config import BOT_TOKEN, WEBAPP_URL, CHANNEL, CHANNEL_LINK, TIKTOK, INSTAGRAM, ADMIN_IDS
logging.basicConfig(level=logging.INFO); log=logging.getLogger('at-bot')
bot=Bot(token=BOT_TOKEN); dp=Dispatcher(); flow={}
PHONE_RE=re.compile(r"^\+?\d{9,15}$")
async def sub(uid):
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember",params={"chat_id":CHANNEL,"user_id":uid}) as r: d=await r.json()
        return d.get("ok") and d["result"].get("status") in ("member","administrator","creator","restricted")
    except Exception: return False
async def api_post(p,d,admin=False):
    h={}
    if admin: h['X-Admin-Id']=ADMIN_IDS[0]
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(WEBAPP_URL+'/api'+p,json=d,headers=h) as r: return r.status
    except Exception: return 0
def kb(): return InlineKeyboardMarkup(inline_keyboard=[
 [InlineKeyboardButton(text="🔊 Открыть каталог",web_app=WebAppInfo(url=WEBAPP_URL))],
 [InlineKeyboardButton(text="Канал",url=CHANNEL_LINK),InlineKeyboardButton(text="TikTok",url=TIKTOK)],
 [InlineKeyboardButton(text="Instagram",url=INSTAGRAM)]])
def sub_kb(): return InlineKeyboardMarkup(inline_keyboard=[
 [InlineKeyboardButton(text="Подписаться на канал",url=CHANNEL_LINK)],
 [InlineKeyboardButton(text="✅ Я подписался — проверить",callback_data="check_sub")]])
CKB=ReplyKeyboardMarkup(resize_keyboard=True,one_time_keyboard=True,keyboard=[[KeyboardButton(text="📱 Отправить контакт",request_contact=True)]])
async def welcome(m):
    await m.answer("🔊 <b>AudioTehnika.UZ</b>\nТолько колонки. Только мощный звук.\nДоставка по всему Узбекистану.\n\n👇 Открывай каталог:",parse_mode="HTML",reply_markup=kb())
async def ask_reg(m):
    flow[str(m.from_user.id)]={'step':'reg'}
    await m.answer("📱 Для заказов нужна регистрация.\nОтправь контакт КНОПКОЙ ниже или напиши номер текстом (+998XXXXXXXXX):",reply_markup=CKB)
@dp.message(CommandStart())
async def start(m:types.Message):
    if not await sub(m.from_user.id): return await m.answer("🔊 подпишись на канал, чтобы смотреть каталог:",reply_markup=sub_kb())
    me=await api_post('/me',{}) if False else None
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(WEBAPP_URL+'/api/me',params={"id":m.from_user.id}) as r: d=await r.json()
    except Exception: d={}
    if not d.get("registered"): await ask_reg(m)
    else: await welcome(m)
@dp.callback_query(F.data=="check_sub")
async def check(c:types.CallbackQuery):
    if await sub(c.from_user.id):
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(WEBAPP_URL+'/api/me',params={"id":c.from_user.id}) as r: d=await r.json()
        except Exception: d={}
        if not d.get("registered"): await ask_reg(c.message)
        else: await c.message.answer("✅ Подписка есть! Открывай каталог:",reply_markup=kb())
        await c.answer("Подписка подтверждена")
    else: await c.answer("Ещё не вижу подписку. Подпишись и нажми снова.",show_alert=True)
@dp.message(F.contact)
async def on_contact(m:types.Message):
    await api_post('/register',{"id":str(m.from_user.id),"phone":m.contact.phone_number,"name":m.from_user.first_name or "user","username":m.from_user.username or ""},admin=True)
    flow.pop(str(m.from_user.id),None)
    await m.answer("✅ Регистрация пройдена.",reply_markup=ReplyKeyboardRemove()); await welcome(m)
@dp.message(Command("admin"))
async def admin(m:types.Message):
    if str(m.from_user.id) not in ADMIN_IDS: return await m.answer("⛔ Только админ")
    await m.answer("🛠 Админ-панель внутри каталога (вкладка «Админ»):",reply_markup=kb())
@dp.message(Command("id"))
async def myid(m:types.Message): await m.answer(f"🆔 {m.from_user.id}")
@dp.message(F.text)
async def text_reg(m:types.Message):
    f=flow.get(str(m.from_user.id))
    if not f or f.get('step')!='reg': return
    t=m.text.strip().replace(' ','').replace('-','').replace('(','').replace(')','')
    if not PHONE_RE.match(t): return await m.answer("⚠️ Кнопка контакта или номер целиком: +998XXXXXXXXX")
    await api_post('/register',{"id":str(m.from_user.id),"phone":t,"name":m.from_user.first_name or "user","username":m.from_user.username or ""},admin=True)
    flow.pop(str(m.from_user.id),None)
    await m.answer("✅ Регистрация пройдена."); await welcome(m)
async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    try: await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Каталог",web_app=WebAppInfo(url=WEBAPP_URL)))
    except Exception as e: log.warning('menu %s',e)
    await dp.start_polling(bot,skip_updates=True,handle_signals=False)
if __name__=='__main__': asyncio.run(main())