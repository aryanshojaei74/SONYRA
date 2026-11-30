"""SONYRA entry point: Telegram bot + Mini App web server."""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiohttp import web

from sonyra.config import settings
from sonyra.db import Database
from sonyra.api import build_app
from sonyra.handlers import start, player, admin


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    db = Database(settings.db_path)
    await db.init()

    bot = Bot(
        settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    dp = Dispatcher()
    dp["db"] = db
    dp["bot"] = bot
    dp.include_routers(start.router, player.router, admin.router)

    app = build_app(db, bot)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", settings.port)
    await site.start()
    logging.info("Mini App server listening on :%s", settings.port)

    await bot.delete_webhook(drop_pending_updates=True)
    logging.info("SONYRA bot started")
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
