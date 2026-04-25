"""
Kanal handler — kanalda yangi video chiqsa bot avtomatik sezadi va saqlaydi.

Ishlashi uchun:
  1. Botni kanalingizga admin qilib qo'shing
  2. /admin → Kanal ulash orqali kanalni ro'yxatdan o'tkazing
"""
import logging

from aiogram import Router
from aiogram.types import Message

from config import Config
from database import Database

logger = logging.getLogger(__name__)
router = Router()


@router.channel_post()
async def handle_channel_post(message: Message, db: Database, config: Config) -> None:
    """Kanalga yangi post kelganda ishlaydi."""
    if not message.chat or not message.video:
        return  # Faqat video postlarni qayta ishlaydi

    channel_id = message.chat.id
    channel_info = await db.get_channel(channel_id)
    if not channel_info:
        return  # Bu kanal ro'yxatdan o'tmagan

    subject = str(channel_info["subject"])
    level = str(channel_info["level"])
    video_file_id = message.video.file_id

    # Dars raqamini avtomatik hisoblash
    lesson_number = await db.next_lesson_number(subject, level)

    # Sarlavha: xabar matni bo'lsa o'sha, aks holda avtomatik
    title = ""
    if message.caption:
        title = message.caption.strip().split("\n")[0][:100]
    if not title:
        title = f"{subject} — {lesson_number}-dars"

    try:
        lesson_id = await db.add_lesson(
            subject=subject,
            level=level,
            lesson_number=lesson_number,
            video_file_id=video_file_id,
            title=title,
            added_by_admin=config.admin_id,
        )
        # Adminga xabar yuborish
        await message.bot.send_message(
            config.admin_id,
            f"✅ <b>Kanaldan yangi dars saqlandi!</b>\n\n"
            f"📚 Fan: {subject}\n"
            f"📊 Daraja: {level}\n"
            f"🔢 Dars №{lesson_number}: {title}\n"
            f"🆔 Dars ID: <code>{lesson_id}</code>\n\n"
            f"📝 Test qo'shish uchun: /admin → 📝 Test qo'shish → ID: {lesson_id}",
            parse_mode="HTML",
        )
        logger.info("Channel lesson saved: id=%s subject=%s level=%s num=%s", lesson_id, subject, level, lesson_number)
    except Exception:
        logger.exception("Failed to save channel lesson")
        await message.bot.send_message(
            config.admin_id,
            f"❌ Kanaldan dars saqlashda xatolik!\n"
            f"Fan: {subject}, Daraja: {level}, Raqam: {lesson_number}\n"
            f"Bu raqamdagi dars allaqachon mavjud bo'lishi mumkin.",
        )
