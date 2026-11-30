import asyncio

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (CallbackQuery, InlineKeyboardButton,
                           InlineKeyboardMarkup, Message)

from sonyra.config import settings
from sonyra.ingest import GENRE_TAGS, fetch_jamendo

router = Router(name="admin")
router.message.filter(F.from_user.id.in_(settings.admin_ids))
router.callback_query.filter(F.from_user.id.in_(settings.admin_ids))


class AdminStates(StatesGroup):
    broadcast = State()
    add_title = State()
    add_artist = State()
    add_url = State()
    ban_user = State()
    import_genre = State()


def admin_panel() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 آمار", callback_data="adm:stats"),
         InlineKeyboardButton(text="👥 اعضای اخیر", callback_data="adm:users")],
        [InlineKeyboardButton(text="📣 پیام همگانی", callback_data="adm:broadcast")],
        [InlineKeyboardButton(text="➕ افزودن ترک", callback_data="adm:addtrack")],
        [InlineKeyboardButton(text="🌐 درون‌ریزی موزیک (Jamendo)", callback_data="adm:import")],
        [InlineKeyboardButton(text="🚫 بن کاربر", callback_data="adm:ban"),
         InlineKeyboardButton(text="✅ آنبن کاربر", callback_data="adm:unban")],
    ])


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🛠 <b>پنل مدیریت SONYRA</b>", reply_markup=admin_panel())


@router.callback_query(F.data == "adm:stats")
async def stats(cb: CallbackQuery, db):
    users = await db.count_users()
    tracks = await db.list_tracks(limit=1000)
    artists = await db.list_artists()
    total_plays = sum(t["plays"] for t in tracks)
    await cb.message.edit_text(
        "📊 <b>آمار SONYRA</b>\n\n"
        f"👥 اعضا: {users}\n"
        f"🎵 ترک‌ها: {len(tracks)}\n"
        f"🎤 آرتیست‌ها: {len(artists)}\n"
        f"▶️ کل پخش‌ها: {total_plays}",
        reply_markup=admin_panel())
    await cb.answer()


@router.callback_query(F.data == "adm:users")
async def recent_users(cb: CallbackQuery, db):
    users = await db.recent_users(10)
    lines = [f"• {u['full_name'] or u['username'] or u['tg_id']}"
             for u in users]
    await cb.message.edit_text(
        "👥 <b>اعضای اخیر</b>\n\n" + "\n".join(lines),
        reply_markup=admin_panel())
    await cb.answer()


@router.callback_query(F.data == "adm:broadcast")
async def broadcast_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.broadcast)
    await cb.message.answer(
        "📣 پیام/عکس/ویدیویی که می‌خوای به <b>همهٔ اعضا</b> بره رو بفرست "
        "(یا /cancel):")
    await cb.answer()


@router.message(AdminStates.broadcast, F.text == "/cancel")
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ لغو شد.", reply_markup=admin_panel())


@router.message(AdminStates.broadcast)
async def broadcast_send(message: Message, state: FSMContext, db, bot):
    await state.clear()
    ids = await db.all_user_ids()
    sent = failed = 0
    for uid in ids:
        try:
            await message.copy_to(uid)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    await message.answer(
        f"📣 ارسال تمام شد.\n✅ موفق: {sent}\n❌ ناموفق: {failed}",
        reply_markup=admin_panel())


@router.callback_query(F.data == "adm:addtrack")
async def addtrack_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.add_title)
    await cb.message.answer("🎵 عنوان ترک رو بفرست (یا /cancel):")
    await cb.answer()


@router.message(AdminStates.add_title, F.text == "/cancel")
@router.message(AdminStates.add_artist, F.text == "/cancel")
@router.message(AdminStates.add_url, F.text == "/cancel")
@router.message(AdminStates.import_genre, F.text == "/cancel")
async def state_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ لغو شد.", reply_markup=admin_panel())


@router.message(AdminStates.add_title, F.text)
async def addtrack_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(AdminStates.add_artist)
    await message.answer("🎤 اسم آرتیست رو بفرست:")


@router.message(AdminStates.add_artist, F.text)
async def addtrack_artist(message: Message, state: FSMContext):
    await state.update_data(artist=message.text.strip())
    await state.set_state(AdminStates.add_url)
    await message.answer(
        "🔗 لینک مستقیم فایل صوتی رو بفرست\n"
        "(mp3/ogg — فایل روی سرور ذخیره نمی‌شه، فقط استریم می‌شه):")


@router.message(AdminStates.add_url, F.text)
async def addtrack_url(message: Message, state: FSMContext, db):
    url = message.text.strip()
    if not url.startswith(("http://", "https://")):
        await message.answer("⚠️ لینک باید با http:// یا https:// شروع بشه. دوباره بفرست:")
        return
    data = await state.get_data()
    tid = await db.add_track(data["title"], data["artist"], url)
    await state.clear()
    await message.answer(
        f"✅ ترک #{tid} اضافه شد:\n🎵 {data['title']} — {data['artist']}",
        reply_markup=admin_panel())


# ---------- music import (Jamendo) ----------

@router.callback_query(F.data == "adm:import")
async def import_menu(cb: CallbackQuery, state: FSMContext):
    if not settings.jamendo_client_id:
        await cb.message.edit_text(
            "⚠️ <b>کلید Jamendo تنظیم نشده.</b>\n\n"
            "۱) رایگان ثبت‌نام کن: devportal.jamendo.com\n"
            "۲) یه Application بساز و <code>client_id</code> رو کپی کن\n"
            "۳) روی سرور بزن:\n"
            "<code>echo 'JAMENDO_CLIENT_ID=XXXX' >> /opt/SONYRA/.env\n"
            "systemctl restart sonyra</code>\n\n"
            "بعد دوباره این دکمه رو بزن.",
            reply_markup=admin_panel())
        await cb.answer()
        return
    rows = [[InlineKeyboardButton(text=f"🎧 {g}", callback_data=f"adm:imp:{g}")]
            for g in GENRE_TAGS]
    rows.append([InlineKeyboardButton(text="🏠 بازگشت به پنل", callback_data="adm:back")])
    await cb.message.edit_text(
        "🌐 <b>درون‌ریزی موزیک از Jamendo</b>\n"
        "دستهٔ موردنظر رو انتخاب کن (هر بار ۳۰ ترک محبوب/جدید اضافه می‌شه):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await cb.answer()


@router.callback_query(F.data == "adm:back")
async def back_to_panel(cb: CallbackQuery):
    await cb.message.edit_text("🛠 <b>پنل مدیریت SONYRA</b>",
                               reply_markup=admin_panel())
    await cb.answer()


@router.callback_query(F.data.startswith("adm:imp:"))
async def import_genre(cb: CallbackQuery, db):
    genre = cb.data.split(":", 2)[2]
    tag = GENRE_TAGS.get(genre)
    if not settings.jamendo_client_id:
        await cb.answer("کلید Jamendo تنظیم نشده", show_alert=True)
        return
    await cb.answer("⏳ در حال دریافت از Jamendo...")
    try:
        tracks = await fetch_jamendo(settings.jamendo_client_id, limit=30,
                                     order="popularity_week", tag=tag)
    except Exception as e:
        await cb.message.answer(f"❌ خطا در دریافت: <code>{e}</code>")
        return
    added = 0
    for t in tracks:
        try:
            await db.add_track(t["title"], t["artist"], t["url"])
            added += 1
        except Exception:
            pass
    await cb.message.answer(
        f"✅ <b>{added} ترک جدید</b> اضافه شد (دسته: {genre}).\n"
        "برای به‌روز نگه‌داشتن کاتالوگ، هفته‌ای یک بار این دکمه رو بزن.",
        reply_markup=admin_panel())


@router.callback_query(F.data == "adm:ban")
async def ban_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.ban_user)
    await state.update_data(mode="ban")
    await cb.message.answer("🚫 آیدی عددی کاربر رو بفرست تا بن بشه (یا /cancel):")
    await cb.answer()


@router.callback_query(F.data == "adm:unban")
async def unban_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.ban_user)
    await state.update_data(mode="unban")
    await cb.message.answer("✅ آیدی عددی کاربر رو بفرست تا آنبن بشه (یا /cancel):")
    await cb.answer()


@router.message(AdminStates.ban_user, F.text == "/cancel")
async def ban_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ لغو شد.", reply_markup=admin_panel())


@router.message(AdminStates.ban_user, F.text)
async def ban_apply(message: Message, state: FSMContext, db):
    data = await state.get_data()
    try:
        tg_id = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ آیدی عددی نامعتبره. دوباره بفرست:")
        return
    banned = data.get("mode") == "ban"
    await db.set_ban(tg_id, banned)
    await state.clear()
    await message.answer(
        f"{'🚫 کاربر بن شد' if banned else '✅ کاربر آنبن شد'}: <code>{tg_id}</code>",
        reply_markup=admin_panel())
