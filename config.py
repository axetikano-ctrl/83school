import os
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://eight3school.onrender.com").rstrip("/")
CHANNEL = os.getenv("CHANNEL", "@soundhub_uz")
CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/soundhub_uz")
TIKTOK = os.getenv("TIKTOK", "https://tiktok.com/@audiotehnika.uz")
INSTAGRAM = os.getenv("INSTAGRAM", "https://instagram.com/audiotehnika.uz")
ADMIN_IDS = [x.strip() for x in os.getenv("ADMIN_IDS", "8062748340").split(",") if x.strip()]
MANAGER_ID = os.getenv("MANAGER_ID", ADMIN_IDS[0] if ADMIN_IDS else "")
MANAGER_LINK = os.getenv("MANAGER_LINK", "https://t.me/" + os.getenv("MANAGER_USERNAME", "logistickon"))
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()