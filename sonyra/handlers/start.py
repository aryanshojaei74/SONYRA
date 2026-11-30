from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import (InlineKeyboardButton, InlineKeyboardMarkup,
                           Message, WebAppInfo)

from sonyra.config import settings

router = Router(name="start")

WELCOME = (
    "🎵 <b>SONYRA</b> — جایی که موزیک نفس می‌کشه\n\n"
    "🎧 تازه‌ترین آهنگ‌ها، استریم بدون محدودیت\n"
    "📥 دانلود آفلاین در گوشی خودت (بدون فضای سرور)\n"
    "🎤 فالو آرتیست‌های موردعلاقه‌ت\n"
    "⏱ تایمر خواب و پخش خودکار ترک بعدی\n\n"
    "⬇️ روی <b>PLAY SONYRA</b> بزن تا شروع کنیم!"
)

HTTPS_OK = settings.webapp_url.startswith("https://")

HTTPS_WARN = (
    "\n\n⚠️ <b>دکمهٔ مینی‌اپ موقتاً غیرفعاله</b> — تلگرام فقط HTTPS قبول می‌کنه.\n"
    "روی سرور تانل Cloudflare بساز و آدرس HTTPS را در "
    "<code>/opt/SONYRA/.env</code> بگذار و سرویس را ری‌استارت کن:\n"
    "<code>systemctl restart sonyra</code>"
)


def main_menu() -> InlineKeyboardMarkup:
    rows = []
    if HTTPS_OK:
        rows.append([InlineKeyboardButton(
            text="▶ PLAY SONYRA",
            web_app=WebAppInfo(url=settings.webapp_url),
        )])
    rows.append([
        InlineKeyboardButton(text="🔥 تازه‌ها", callback_data="tracks:top"),
        InlineKeyboardButton(text="❤️ علاقه‌مندی", callback_data="tracks:fav"),
    ])
    rows.append([
        InlineKeyboardButton(text="🎤 آرتیست‌ها", callback_data="artists:list"),
        InlineKeyboardButton(text="👤 پروفایل", callback_data="me:profile"),
    ])
    rows.append([InlineKeyboardButton(text="ℹ️ درباره", callback_data="about")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.message(CommandStart())
async def cmd_start(message: Message, db):
    await db.upsert_user(message.from_user)
    if await db.is_banned(message.from_user.id):
        return
    text = WELCOME + ("" if HTTPS_OK else HTTPS_WARN)
    await message.answer(text, reply_markup=main_menu())
