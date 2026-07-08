"""
Secret Santa Bot — asosiy kirish nuqtasi
Railway va local uchun mos.
"""

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import settings
from database.engine import init_db
from handlers import start_router, event_router, admin_router, payment_router
from middlewares import DatabaseMiddleware

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


def get_storage():
    """Redis mavjud bo'lsa RedisStorage, aks holda MemoryStorage."""
    if settings.REDIS_URL:
        try:
            from aiogram.fsm.storage.redis import RedisStorage
            storage = RedisStorage.from_url(settings.REDIS_URL)
            logger.info("✅ Redis storage ulandi: %s", settings.REDIS_URL)
            return storage
        except Exception as e:
            logger.warning("⚠️  Redis ulanmadi (%s). MemoryStorage ishlatiladi.", e)
    logger.info("ℹ️  MemoryStorage ishlatilmoqda.")
    return MemoryStorage()


async def main() -> None:
    logger.info("🚀 Secret Santa Bot ishga tushmoqda...")

    # DB yaratish / migrate
    await init_db()
    logger.info("✅ Ma'lumotlar bazasi tayyor.")

    storage = get_storage()

    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    dp = Dispatcher(storage=storage)
    dp.update.middleware(DatabaseMiddleware())

    # Routerlar (tartib muhim: admin /admin commandni birinchi olishi uchun)
    dp.include_router(admin_router)
    dp.include_router(payment_router)
    dp.include_router(start_router)
    dp.include_router(event_router)

    # Polling
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("✅ Polling boshlandi — @%s", (await bot.get_me()).username)

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("🛑 Bot to'xtatildi.")


if __name__ == "__main__":
    asyncio.run(main())
