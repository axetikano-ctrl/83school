import asyncio, logging
import aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, MenuButtonWebApp
from config import BOT_TOKEN, WEBAPP_URL, CHANNEL, CHANNEL_LINK, TIKTOK, INSTAGRAM, ADMIN_IDS
logging.basicConfig(level=logging.INFO); log = logging.getLogger('at-bot')
bot = Bot(token=BOT_TOKEN); dp = Dispatcher()

async def sub(uid):
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember", params={"chat_id": CHANNEL, "user_id": uid}) as r: d = await r.json()
        return d.get("ok") and d["result"].get("status") in ("member","administrator","creator","restricted")
    except Exception: return False

def kb(): return InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🔊 Открыть каталог", web_app=WebAppInfo(url=WEBAPP_URL))],
    [InlineKeyboardButton(text="Канал", url=CHANNEL_LINK), InlineKeyboardButton(text="TikTok", url=TIKTOK)],
    [InlineKeyboardButton(text="Instagram", url=INSTAGRAM)]])
def sub_kb(): return InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="Подписаться на канал", url=CHANNEL_LINK)],
    [InlineKeyboardButton(text="✅ Я подписался — проверить", callback_data="check_sub")]])

@dp.message(CommandStart())
async def start(m: types.Message):
    if await sub(m.from_user.id):
        await m.answer("🔊 <b>AudioTehnika.UZ</b>\nТолько колонки. Только мощный звук.\nПортативные, домашние, для тусовок. Доставка по всему Узбекистану.\n\n👇 Открывай каталог:", parse_mode="HTML", reply_markup=kb())
    else:
        await m.answer("🔊 Чтобы смотреть каталог и заказывать, подпишись на наш канал:", reply_markup=sub_kb())
@dp.callback_query(F.data == "check_sub")
async def check(c: types.CallbackQuery):
    if await sub(c.from_user.id):
        await c.message.answer("✅ Подписка есть! Открывай каталог:", reply_markup=kb()); await c.answer("Подписка подтверждена")
    else: await c.answer("Ещё не вижу подписку. Подпишись и нажми снова.", show_alert=True)
@dp.message(Command("admin"))
async def admin(m: types.Message):
    if str(m.from_user.id) not in ADMIN_IDS: return await m.answer("⛔ Только админ")
    await m.answer("🛠 Админ-панель внутри каталога (вкладка «Админ»):", reply_markup=kb())
@dp.message(Command("id"))
async def myid(m: types.Message): await m.answer(f"🆔 {m.from_user.id}")
async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    try: await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Каталог", web_app=WebAppInfo(url=WEBAPP_URL)))
    except Exception as e: log.warning('menu %s', e)
    await dp.start_polling(bot, skip_updates=True, handle_signals=False)
if __name__ == '__main__': asyncio.run(main())