from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📹 Dars qo'shish", callback_data="admin:add_lesson"))
    builder.row(InlineKeyboardButton(text="📊 Statistika", callback_data="admin:view_stats"))
    builder.row(InlineKeyboardButton(text="📢 Xabar yuborish", callback_data="admin:broadcast"))
    builder.row(
        InlineKeyboardButton(text="📡 Kanal ulash", callback_data="admin:connect_channel"),
        InlineKeyboardButton(text="📋 Kanallar", callback_data="admin:list_channels"),
    )
    builder.row(
        InlineKeyboardButton(text="➕ Fan qo'shish", callback_data="admin:add_subject"),
        InlineKeyboardButton(text="📚 Fanlar", callback_data="admin:list_subjects"),
    )
    return builder.as_markup()


def subjects_keyboard(subjects: list[dict], prefix: str = "wizard:subject") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for s in subjects:
        label = f"{s['emoji']} {s['name']}".strip() if s.get("emoji") else s["name"]
        builder.button(text=label, callback_data=f"{prefix}:{s['name']}")
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin:cancel"))
    return builder.as_markup()


def levels_keyboard(prefix: str = "wizard:level") -> InlineKeyboardMarkup:
    levels = [("School 🏫", "School"), ("University 🎓", "University"), ("Self-Learner 📚", "Self-Learner")]
    builder = InlineKeyboardBuilder()
    for label, value in levels:
        builder.button(text=label, callback_data=f"{prefix}:{value}")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin:cancel"))
    return builder.as_markup()


def lesson_number_keyboard(auto_number: int, prefix: str = "wizard:number") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"✅ Avtomatik ({auto_number}-dars)",
            callback_data=f"{prefix}:{auto_number}",
        )],
        [InlineKeyboardButton(text="✏️ Boshqa raqam kiriting", callback_data=f"{prefix}:manual")],
        [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin:cancel")],
    ])


def yes_no_keyboard(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Ha", callback_data=f"{prefix}:yes"),
        InlineKeyboardButton(text="❌ Yo'q", callback_data=f"{prefix}:no"),
    ]])


def channels_list_keyboard(channels: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for ch in channels:
        name = ch.get("channel_username") or str(ch["channel_id"])
        label = f"🗑 {name} ({ch['subject']} / {ch['level']})"
        builder.row(InlineKeyboardButton(
            text=label,
            callback_data=f"admin:del_channel:{ch['channel_id']}",
        ))
    builder.row(InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin:menu"))
    return builder.as_markup()


def subjects_manage_keyboard(subjects: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for s in subjects:
        label = f"{s['emoji']} {s['name']}".strip() if s.get("emoji") else s["name"]
        builder.row(InlineKeyboardButton(
            text=f"🗑 {label}",
            callback_data=f"admin:del_subject:{s['name']}",
        ))
    builder.row(InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin:menu"))
    return builder.as_markup()
