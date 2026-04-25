"""
Admin handler — v2
- Wizard bilan dars qo'shish (tugmalar orqali)
- Soddalashtirilgan quiz format (oddiy matn)
- Kanal integratsiyasi
- Dinamik fanlar boshqaruvi
"""
import logging
import re

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import Config
from data.texts import t
from database import Database
from handlers.states import AdminStates
from keyboards.admin import (
    admin_menu_keyboard,
    channels_list_keyboard,
    lesson_number_keyboard,
    levels_keyboard,
    subjects_keyboard,
    subjects_manage_keyboard,
    yes_no_keyboard,
)

logger = logging.getLogger(__name__)
router = Router()

QUIZ_HELP = """📝 <b>Test format (oddiy matn):</b>

<code>Savol 1: HTML nima?
A) Dasturlash tili
B) Belgilash tili
C) Ma'lumotlar bazasi
D) Operatsion tizim
To'g'ri: B

Savol 2: CSS qanday ishlaydi?
A) Sahifani tuzadi
B) Ko'rinishni bezaydi
C) Ma'lumot saqlaydi
D) Server boshqaradi
To'g'ri: B</code>

<i>15 ta savol, har birida "To'g'ri: A/B/C/D" bo'lishi shart.</i>"""


def _is_admin(obj: Message | CallbackQuery, config: Config) -> bool:
    user = obj.from_user
    return bool(user and user.id == config.admin_id)


# ── MENYU ────────────────────────────────────────────────────────────────────

@router.message(Command("admin"))
async def admin_panel(message: Message, config: Config) -> None:
    if not _is_admin(message, config):
        await message.answer("Bu buyruq faqat admin uchun.")
        return
    await message.answer("🛠 Admin panel:", reply_markup=admin_menu_keyboard())


@router.callback_query(F.data == "admin:menu")
async def admin_menu_back(callback: CallbackQuery, config: Config) -> None:
    if not _is_admin(callback, config):
        return
    await callback.message.answer("🛠 Admin panel:", reply_markup=admin_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "admin:cancel")
async def admin_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.answer("❌ Bekor qilindi.")
    await callback.answer()


# ── DARS QO'SHISH WIZARD ─────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:add_lesson")
async def add_lesson_start(callback: CallbackQuery, state: FSMContext, config: Config) -> None:
    if not _is_admin(callback, config):
        return
    await state.set_state(AdminStates.waiting_lesson_video)
    await callback.message.answer(
        "📹 Dars videosini yuboring yoki kanaldan <b>forward</b> qiling.\n\n"
        "<i>Kanaldan forward qilsangiz, kanal ma'lumotlari avtomatik to'ldiriladi.</i>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminStates.waiting_lesson_video)
async def wizard_receive_video(message: Message, state: FSMContext, db: Database, config: Config) -> None:
    if not _is_admin(message, config):
        return
    if not message.video:
        await message.answer("⚠️ Iltimos video yuboring.")
        return

    video_file_id = message.video.file_id

    # Kanaldan forward bo'lsa — kanal ma'lumotlarini tekshirish
    channel_info: dict | None = None
    if message.forward_from_chat:
        channel_id = message.forward_from_chat.id
        channel_info = await db.get_channel(channel_id)

    await state.update_data(video_file_id=video_file_id, channel_info=channel_info)

    # Fanlarni DB dan olish
    subjects = await db.get_all_subjects()
    if not subjects:
        await message.answer(
            "⚠️ Hech qanday fan yo'q!\n"
            "Avval /admin → Fan qo'shish orqali fan qo'shing."
        )
        await state.clear()
        return

    if channel_info:
        # Kanal ulangan bo'lsa — fan va daraja avtomatik
        await state.update_data(
            subject=channel_info["subject"],
            level=channel_info["level"],
        )
        auto_num = await db.next_lesson_number(channel_info["subject"], channel_info["level"])
        await state.update_data(auto_number=auto_num)
        await state.set_state(AdminStates.wizard_title)
        await message.answer(
            f"✅ Kanal topildi!\n"
            f"📚 Fan: <b>{channel_info['subject']}</b>\n"
            f"📊 Daraja: <b>{channel_info['level']}</b>\n\n"
            f"✏️ Dars sarlavhasini yozing:",
            parse_mode="HTML",
        )
    else:
        await state.set_state(AdminStates.wizard_subject)
        await message.answer("📚 Fanini tanlang:", reply_markup=subjects_keyboard(subjects))


@router.callback_query(F.data.startswith("wizard:subject:"))
async def wizard_subject(callback: CallbackQuery, state: FSMContext, config: Config, db: Database) -> None:
    if not _is_admin(callback, config) or not callback.data:
        return
    subject = callback.data.removeprefix("wizard:subject:")
    await state.update_data(subject=subject)
    await state.set_state(AdminStates.wizard_level)
    await callback.message.answer(f"📊 <b>{subject}</b> uchun daraja tanlang:", parse_mode="HTML",
                                  reply_markup=levels_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("wizard:level:"))
async def wizard_level(callback: CallbackQuery, state: FSMContext, config: Config, db: Database) -> None:
    if not _is_admin(callback, config) or not callback.data:
        return
    level = callback.data.removeprefix("wizard:level:")
    data = await state.get_data()
    subject = data["subject"]
    auto_num = await db.next_lesson_number(subject, level)
    await state.update_data(level=level, auto_number=auto_num)
    await state.set_state(AdminStates.wizard_title)
    await callback.message.answer(
        f"✏️ Dars sarlavhasini yozing:\n\n"
        f"<i>Masalan: HTML asoslari, Funksiyalar bilan ishlash</i>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminStates.wizard_title)
async def wizard_title(message: Message, state: FSMContext, config: Config) -> None:
    if not _is_admin(message, config) or not message.text:
        return
    title = message.text.strip()
    data = await state.get_data()
    auto_num = int(data.get("auto_number", 1))
    await state.update_data(title=title)
    await state.set_state(AdminStates.wizard_lesson_number)
    await message.answer(
        f"🔢 Dars raqamini tanlang:",
        reply_markup=lesson_number_keyboard(auto_num),
    )


@router.callback_query(F.data.startswith("wizard:number:"))
async def wizard_number(callback: CallbackQuery, state: FSMContext, config: Config, db: Database) -> None:
    if not _is_admin(callback, config) or not callback.data:
        return
    value = callback.data.removeprefix("wizard:number:")
    if value == "manual":
        await callback.message.answer("✏️ Dars raqamini yozing (faqat son):")
        await callback.answer()
        return

    lesson_number = int(value)
    await _save_lesson_from_wizard(callback.message, state, db, config, lesson_number)
    await callback.answer()


@router.message(AdminStates.wizard_lesson_number)
async def wizard_number_manual(message: Message, state: FSMContext, config: Config, db: Database) -> None:
    if not _is_admin(message, config) or not message.text:
        return
    if not message.text.strip().isdigit():
        await message.answer("⚠️ Faqat son kiriting.")
        return
    await _save_lesson_from_wizard(message, state, db, config, int(message.text.strip()))


async def _save_lesson_from_wizard(
    message: Message,
    state: FSMContext,
    db: Database,
    config: Config,
    lesson_number: int,
) -> None:
    data = await state.get_data()
    try:
        lesson_id = await db.add_lesson(
            subject=data["subject"],
            level=data["level"],
            lesson_number=lesson_number,
            video_file_id=data["video_file_id"],
            title=data["title"],
            added_by_admin=config.admin_id,
        )
        await state.clear()
        await message.answer(
            f"✅ <b>Dars saqlandi!</b>\n\n"
            f"📚 Fan: {data['subject']}\n"
            f"📊 Daraja: {data['level']}\n"
            f"🔢 Dars №{lesson_number}: {data['title']}\n"
            f"🆔 ID: <code>{lesson_id}</code>",
            parse_mode="HTML",
            reply_markup=yes_no_keyboard(f"admin:add_quiz:{lesson_id}"),
        )
        await message.answer("📝 Hozir test savollarini qo'shasizmi?",
                             reply_markup=yes_no_keyboard(f"admin:add_quiz:{lesson_id}"))
    except Exception:
        logger.exception("Failed to save lesson from wizard")
        await state.clear()
        await message.answer("❌ Xatolik. Bu dars raqami va fan uchun dars allaqachon mavjud bo'lishi mumkin.")


# ── QUIZ QO'SHISH (oddiy matn format) ────────────────────────────────────────

@router.callback_query(F.data.startswith("admin:add_quiz:"))
async def add_quiz_offer(callback: CallbackQuery, state: FSMContext, config: Config) -> None:
    if not _is_admin(callback, config) or not callback.data:
        return
    parts = callback.data.split(":")
    # format: admin:add_quiz:LESSON_ID:yes/no
    lesson_id = int(parts[2])
    decision = parts[3] if len(parts) > 3 else "yes"
    if decision == "yes":
        await state.set_state(AdminStates.waiting_quiz_text)
        await state.update_data(quiz_lesson_id=lesson_id)
        await callback.message.answer(QUIZ_HELP, parse_mode="HTML")
    else:
        await callback.message.answer(
            "✅ Dars qo'shildi. Test keyinroq /admin → 📝 Test qo'shish orqali qo'shishingiz mumkin."
        )
    await callback.answer()


@router.callback_query(F.data == "admin:add_quiz")
async def add_quiz_manual_start(callback: CallbackQuery, state: FSMContext, config: Config) -> None:
    if not _is_admin(callback, config):
        return
    await state.set_state(AdminStates.waiting_quiz_lesson_id)
    await callback.message.answer("📝 Test qo'shmoqchi bo'lgan dars ID sini yuboring:")
    await callback.answer()


@router.message(AdminStates.waiting_quiz_lesson_id)
async def receive_quiz_lesson_id(message: Message, state: FSMContext, config: Config, db: Database) -> None:
    if not _is_admin(message, config) or not message.text:
        return
    if not message.text.strip().isdigit():
        await message.answer("⚠️ Faqat raqam yuboring.")
        return
    lesson_id = int(message.text.strip())
    lesson = await db.get_lesson_by_id(lesson_id)
    if not lesson:
        await message.answer(f"❌ ID={lesson_id} dars topilmadi.")
        return
    await state.update_data(quiz_lesson_id=lesson_id)
    await state.set_state(AdminStates.waiting_quiz_text)
    await message.answer(
        f"✅ Dars: <b>{lesson['title']}</b> ({lesson['subject']} / {lesson['level']})\n\n"
        + QUIZ_HELP,
        parse_mode="HTML",
    )


def _parse_quiz_text(text: str) -> list[dict]:
    """
    Oddiy matn formatdagi test savollarini parse qiladi.
    Format:
        Savol N: Savol matni
        A) variant
        B) variant
        C) variant
        D) variant
        To'g'ri: A
    """
    questions = []
    # Savollarni ajratish
    blocks = re.split(r"\n\s*\n", text.strip())
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if len(lines) < 6:
            continue

        # 1-qator — savol matni
        q_line = re.sub(r"^[Ss]avol\s*\d+\s*[:.\-]\s*", "", lines[0]).strip()
        if not q_line:
            continue

        options: dict[str, str] = {}
        correct: str | None = None

        for line in lines[1:]:
            # A) ... yoki A. ...
            m = re.match(r"^([AaBbCcDd])[).:\-]\s+(.+)$", line)
            if m:
                options[m.group(1).lower()] = m.group(2).strip()
                continue
            # To'g'ri: A
            m2 = re.match(r"^[Tt]o[''']?g[''']?ri\s*[:.\-]\s*([AaBbCcDd])$", line)
            if m2:
                correct = m2.group(1).lower()

        if len(options) == 4 and correct and correct in options:
            questions.append({
                "question_text": q_line,
                "option_a": options.get("a", ""),
                "option_b": options.get("b", ""),
                "option_c": options.get("c", ""),
                "option_d": options.get("d", ""),
                "correct_option": correct,
            })

    return questions


@router.message(AdminStates.waiting_quiz_text)
async def receive_quiz_text(message: Message, state: FSMContext, config: Config, db: Database) -> None:
    if not _is_admin(message, config) or not message.text:
        return
    questions = _parse_quiz_text(message.text)
    if len(questions) < 5:
        await message.answer(
            f"❌ Faqat {len(questions)} ta savol topildi. Kamida 5 ta, yaxshi bo'lsa 15 ta bo'lsin.\n\n"
            "Formatni tekshirib qayta yuboring.",
        )
        return
    data = await state.get_data()
    lesson_id = int(data["quiz_lesson_id"])
    count = await db.save_quiz_questions(lesson_id, questions)
    await state.clear()
    await message.answer(
        f"✅ <b>{count} ta test savoli saqlandi!</b>\n"
        f"🆔 Dars ID: {lesson_id}",
        parse_mode="HTML",
    )


# ── KANAL ULASH ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:connect_channel")
async def connect_channel_start(callback: CallbackQuery, state: FSMContext, config: Config) -> None:
    if not _is_admin(callback, config):
        return
    await state.set_state(AdminStates.waiting_channel_forward)
    await callback.message.answer(
        "📡 <b>Kanal ulash:</b>\n\n"
        "1. Botni kanalingizga <b>admin</b> qilib qo'shing\n"
        "2. Kanaldan istalgan xabarni bu yerga <b>forward</b> qiling\n\n"
        "<i>Shundan so'ng bot kanaldan kelgan videolarni avtomatik sezadi.</i>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminStates.waiting_channel_forward)
async def connect_channel_forward(message: Message, state: FSMContext, config: Config, db: Database) -> None:
    if not _is_admin(message, config):
        return
    if not message.forward_from_chat:
        await message.answer("⚠️ Kanaldan forward qiling (oddiy xabar emas).")
        return
    channel = message.forward_from_chat
    username = channel.username or ""
    await state.update_data(
        channel_id=channel.id,
        channel_username=username,
    )
    subjects = await db.get_all_subjects()
    if not subjects:
        await message.answer("⚠️ Avval fan qo'shing.")
        await state.clear()
        return
    await state.set_state(AdminStates.waiting_channel_subject)
    name_display = f"@{username}" if username else str(channel.id)
    await message.answer(
        f"✅ Kanal: <b>{name_display}</b>\n\n📚 Bu kanal qaysi fanga tegishli?",
        parse_mode="HTML",
        reply_markup=subjects_keyboard(subjects, prefix="chan:subject"),
    )


@router.callback_query(F.data.startswith("chan:subject:"))
async def connect_channel_subject(callback: CallbackQuery, state: FSMContext, config: Config) -> None:
    if not _is_admin(callback, config) or not callback.data:
        return
    subject = callback.data.removeprefix("chan:subject:")
    await state.update_data(channel_subject=subject)
    await state.set_state(AdminStates.waiting_channel_level)
    await callback.message.answer(
        f"📊 <b>{subject}</b> — qaysi daraja?",
        parse_mode="HTML",
        reply_markup=levels_keyboard(prefix="chan:level"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("chan:level:"))
async def connect_channel_level(callback: CallbackQuery, state: FSMContext, config: Config, db: Database) -> None:
    if not _is_admin(callback, config) or not callback.data:
        return
    level = callback.data.removeprefix("chan:level:")
    data = await state.get_data()
    channel_id = int(data["channel_id"])
    username = str(data.get("channel_username", ""))
    subject = str(data["channel_subject"])
    await db.save_channel(channel_id, username, subject, level)
    await state.clear()
    name = f"@{username}" if username else str(channel_id)
    await callback.message.answer(
        f"✅ <b>Kanal ulandi!</b>\n\n"
        f"📡 Kanal: {name}\n"
        f"📚 Fan: {subject}\n"
        f"📊 Daraja: {level}\n\n"
        f"Endi kanalga video qo'yganingizda, bot avtomatik sezadi va dars saqlanadi.",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:list_channels")
async def list_channels(callback: CallbackQuery, config: Config, db: Database) -> None:
    if not _is_admin(callback, config):
        return
    channels = await db.get_all_channels()
    if not channels:
        await callback.message.answer("📭 Hozircha ulangan kanal yo'q.")
        await callback.answer()
        return
    await callback.message.answer("📡 Ulangan kanallar:", reply_markup=channels_list_keyboard(channels))
    await callback.answer()


@router.callback_query(F.data.startswith("admin:del_channel:"))
async def delete_channel(callback: CallbackQuery, config: Config, db: Database) -> None:
    if not _is_admin(callback, config) or not callback.data:
        return
    channel_id = int(callback.data.removeprefix("admin:del_channel:"))
    await db.delete_channel(channel_id)
    await callback.message.answer("✅ Kanal o'chirildi.")
    await callback.answer()


# ── FANLAR BOSHQARUVI ─────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:add_subject")
async def add_subject_start(callback: CallbackQuery, state: FSMContext, config: Config) -> None:
    if not _is_admin(callback, config):
        return
    await state.set_state(AdminStates.waiting_subject_name)
    await callback.message.answer(
        "➕ <b>Yangi fan qo'shish:</b>\n\n"
        "Fan nomini yozing. Ixtiyoriy — emoji bilan birga:\n\n"
        "<code>Matematika</code>\n"
        "<code>🔢 Matematika</code>\n"
        "<code>💻 Dasturlash</code>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminStates.waiting_subject_name)
async def save_subject(message: Message, state: FSMContext, config: Config, db: Database) -> None:
    if not _is_admin(message, config) or not message.text:
        return
    text = message.text.strip()
    # Emoji va nom ajratish
    emoji_match = re.match(r"^(\S+\s)", text)
    # oddiy usul: birinchi "so'z" emoji bo'lsa ajrat
    parts = text.split(maxsplit=1)
    if len(parts) == 2 and len(parts[0]) <= 4:
        emoji, name = parts[0], parts[1]
    else:
        emoji, name = "", text

    if not name:
        await message.answer("⚠️ Fan nomi bo'sh bo'lmasin.")
        return

    await db.add_subject(name, emoji)
    await state.clear()
    await message.answer(
        f"✅ Fan qo'shildi: <b>{emoji} {name}</b>".strip(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "admin:list_subjects")
async def list_subjects(callback: CallbackQuery, config: Config, db: Database) -> None:
    if not _is_admin(callback, config):
        return
    subjects = await db.get_all_subjects()
    if not subjects:
        await callback.message.answer("📭 Hozircha fan yo'q.")
        await callback.answer()
        return
    lines = []
    for s in subjects:
        label = f"{s['emoji']} {s['name']}".strip() if s.get("emoji") else s["name"]
        lines.append(label)
    text = "📚 Mavjud fanlar:\n" + "\n".join(f"• {l}" for l in lines)
    await callback.message.answer(text, reply_markup=subjects_manage_keyboard(subjects))
    await callback.answer()


@router.callback_query(F.data.startswith("admin:del_subject:"))
async def delete_subject(callback: CallbackQuery, config: Config, db: Database) -> None:
    if not _is_admin(callback, config) or not callback.data:
        return
    name = callback.data.removeprefix("admin:del_subject:")
    await db.delete_subject(name)
    await callback.message.answer(f"✅ Fan o'chirildi: <b>{name}</b>", parse_mode="HTML")
    await callback.answer()


# ── STATISTIKA ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:view_stats")
async def view_stats(callback: CallbackQuery, db: Database, config: Config) -> None:
    if not _is_admin(callback, config):
        return
    users_count = await db.users_count()
    popular = await db.popular_subjects()
    subjects_lines = [f"• {s}: {c} ta" for s, c in popular] or ["• Ma'lumot yo'q"]
    await callback.message.answer(
        f"📊 <b>Statistika:</b>\n\n"
        f"👤 Jami foydalanuvchilar: <b>{users_count}</b>\n\n"
        f"📚 Mashhur fanlar:\n" + "\n".join(subjects_lines),
        parse_mode="HTML",
    )
    await callback.answer()


# ── BROADCAST ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:broadcast")
async def broadcast_start(callback: CallbackQuery, state: FSMContext, config: Config) -> None:
    if not _is_admin(callback, config):
        return
    await state.set_state(AdminStates.waiting_broadcast_text)
    await callback.message.answer("📢 Barcha foydalanuvchilarga yuboriladigan matnni yozing:")
    await callback.answer()


@router.message(AdminStates.waiting_broadcast_text)
async def broadcast_send(message: Message, state: FSMContext, db: Database, config: Config) -> None:
    if not _is_admin(message, config) or not message.text:
        return
    text = message.text
    sent = failed = 0
    user_ids = await db.all_user_telegram_ids()
    for tid in user_ids:
        try:
            await message.bot.send_message(tid, text)
            sent += 1
        except Exception:
            failed += 1
    await state.clear()
    await message.answer(f"✅ Yuborildi: {sent} ta | ❌ Xato: {failed} ta")
