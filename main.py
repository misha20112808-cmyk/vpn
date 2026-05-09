"""
траваVPN — точка входа для Railway
Запускает бота и API сервер одновременно в одном процессе
"""

import asyncio
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger(__name__)


async def main():
    from config import SERVER_HOST
    from bot import dp, bot
    from ping_monitor import ping_loop
    from api_server import start_api

    log.info("🌿 траваVPN запускается...")

    # Запускаем фоновые задачи
    asyncio.create_task(ping_loop(SERVER_HOST))
    asyncio.create_task(start_api())

    # Бот — основной цикл
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
