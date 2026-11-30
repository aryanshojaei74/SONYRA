from aiogram import F, Router
from aiogram.types import (CallbackQuery, InlineKeyboardButton,
                           InlineKeyboardMarkup, WebAppInfo)

from sonyra.config import settings

router = Router(name="player")

ABOUT = (
    "🎵 <b>SONYRA</b>\n"
    "پلتفرم موزیک نسل جدید تلگرام\n"
    "استریم + آفلاین + آرتیست‌ها — همه در یک جا."
)

HTTPS_OK = settings.webapp_url.startswith("https://")


def _tracks_kb(tracks: list) -> InlineKeyboardMarkup:
    rows = []
    for t in tracks[:15]:
        label = f"🎧 {t['title']} — {t['artist']}"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"play:{t['id']}")])
    if HTTPS_OK:
        rows.append([InlineKeyboardButton(
            text="▶ PLAY SONYRA", web_app=WebAppInfo(url=settings.webapp_url))])
    rows.append([InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data == "home")
async def home(cb: CallbackQuery):
    from .start import main_menu, WELCOME
    await cb.message.edit_text(WELCOME, reply_markup=main_menu())
    await cb.answer()


@router.callback_query(F.data == "about")
async def about(cb: CallbackQuery):
    from .start import main_menu
    await cb.message.edit_text(ABOUT, reply_markup=main_menu())
    await cb.answer()


@router.callback_query(F.data == "tracks:top")
async def top_tracks(cb: CallbackQuery, db):
    tracks = await db.list_tracks()
    if not tracks:
        await cb.answer("هنوز ترکی اضافه نشده — از پنل ادمین اضافه کن 🎵", show_alert=True)
        return
    await cb.message.edit_text("🔥 <b>تازه‌ترین ترک‌ها</b>", reply_markup=_tracks_kb(tracks))
    await cb.answer()


@router.callback_query(F.data == "tracks:fav")
async def favorites(cb: CallbackQuery, db):
    tracks = await db.list_favorites(cb.from_user.id)
    if not tracks:
        await cb.answer("لیست علاقه‌مندی‌هات خالیه ❤️", show_alert=True)
        return
    await cb.message.edit_text("❤️ <b>علاقه‌مندی‌های تو</b>", reply_markup=_tracks_kb(tracks))
    await cb.answer()


@router.callback_query(F.data == "artists:list")
async def artists_list(cb: CallbackQuery, db):
    artists = await db.list_artists()
    if not artists:
        await cb.answer("هنوز آرتیستی ثبت نشده 🎤", show_alert=True)
        return
    rows = [[InlineKeyboardButton(
        text=f"🎤 {a['name']} ({a['tracks']})", callback_data=f"artist:{a['id']}")]
        for a in artists[:15]]
    rows.append([InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="home")])
    await cb.message.edit_text("🎤 <b>آرتیست‌ها</b>",
                               reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await cb.answer()


@router.callback_query(F.data.startswith("artist:"))
async def artist_page(cb: CallbackQuery, db):
    aid = int(cb.data.split(":")[1])
    artists = await db.list_artists()
    artist = next((a for a in artists if a["id"] == aid), None)
    if not artist:
        await cb.answer("آرتیست پیدا نشد", show_alert=True)
        return
    follows = {a["id"] for a in await db.list_followed_artists(cb.from_user.id)}
    following = aid in follows
    tracks = await db.list_artist_tracks(aid)
    rows = [[InlineKeyboardButton(
        text=("✅ فالو شده — آنفالو" if following else "➕ فالو"),
        callback_data=f"follow:{aid}")]]
    for t in tracks[:10]:
        rows.append([InlineKeyboardButton(
            text=f"🎧 {t['title']}", callback_data=f"play:{t['id']}")])
    rows.append([InlineKeyboardButton(text="⬅️ بازگشت", callback_data="artists:list")])
    await cb.message.edit_text(
        f"🎤 <b>{artist['name']}</b>\nترک‌ها: {artist['tracks']}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await cb.answer()


@router.callback_query(F.data.startswith("follow:"))
async def follow(cb: CallbackQuery, db):
    aid = int(cb.data.split(":")[1])
    added = await db.toggle_follow(cb.from_user.id, aid)
    await cb.answer("✅ فالو شد!" if added else "آنفالو شد")
    await artist_page(cb, db)


@router.callback_query(F.data.startswith("play:"))
async def play(cb: CallbackQuery, db):
    tid = int(cb.data.split(":")[1])
    track = await db.get_track(tid)
    if not track:
        await cb.answer("ترک پیدا نشد", show_alert=True)
        return
    await db.increment_plays(tid)
    player_rows = []
    if HTTPS_OK:
        player_rows.append([InlineKeyboardButton(
            text="▶ پخش در مینی‌اپ", web_app=WebAppInfo(url=settings.webapp_url))])
    player_rows.append([InlineKeyboardButton(text="❤️", callback_data=f"fav:{tid}")])
    kb = InlineKeyboardMarkup(inline_keyboard=player_rows)
    try:
        await cb.message.answer_audio(
            audio=track["url"],
            title=track["title"][:64],
            performer=track["artist"] or "SONYRA",
            reply_markup=kb,
        )
    except Exception:
        await cb.message.answer(
            f"🎧 <b>{track['title']}</b> — {track['artist']}", reply_markup=kb)
    await cb.answer()


@router.callback_query(F.data.startswith("fav:"))
async def fav_toggle(cb: CallbackQuery, db):
    tid = int(cb.data.split(":")[1])
    added = await db.toggle_favorite(cb.from_user.id, tid)
    await cb.answer("❤️ ذخیره شد" if added else "از علاقه‌مندی حذف شد")


@router.callback_query(F.data == "me:profile")
async def profile(cb: CallbackQuery, db):
    favs = await db.list_favorites(cb.from_user.id)
    follows = await db.list_followed_artists(cb.from_user.id)
    text = (
        f"👤 <b>{cb.from_user.full_name}</b>\n\n"
        f"❤️ علاقه‌مندی‌ها: {len(favs)}\n"
        f"🎤 آرتیست‌های فالوشده: {len(follows)}"
    )
    from .start import main_menu
    await cb.message.edit_text(text, reply_markup=main_menu())
    await cb.answer()
