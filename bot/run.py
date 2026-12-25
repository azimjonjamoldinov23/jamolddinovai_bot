
import os
import asyncio

from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from aiogram import Bot, Dispatcher
from bot.storage import PersistentDjangoStorage
from bot.handlers import router
from bot.admin_panel import router as admin_panel_router


async def main():
    token = os.getenv("BOT_TOKEN")

    if not token:
        raise ValueError("BOT_TOKEN .env faylida topilmadi!")

    bot = Bot(token=token)
    dp = Dispatcher(storage=PersistentDjangoStorage())
    dp.include_router(admin_panel_router)
    dp.include_router(router)

    print("JAMOLDDINOV.AI bot ishga tushdi! (PostgreSQL FSM storage)")
    try:
        await dp.start_polling(bot)
    finally:
        await dp.storage.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
