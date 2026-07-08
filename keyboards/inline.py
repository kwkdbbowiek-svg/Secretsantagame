from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def get_main_menu_kb() -> InlineKeyboardMarkup:
    """Asosiy menyu"""
    builder = InlineKeyboardBuilder()
    builder.button(text="🎄 Tadbir yaratish",       callback_data="create_event")
    builder.button(text="📋 Mening tadbirlarim",    callback_data="my_events")
    builder.button(text="💰 Balansingiz",           callback_data="my_balance")
    builder.button(text="💳 Balans to'ldirish",     callback_data="topup_balance")
    builder.adjust(2, 2)
    return builder.as_markup()


def get_event_actions_kb(event_id: int) -> InlineKeyboardMarkup:
    """Tadbir amallari tugmalari"""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="👤 Ishtirokchi qo'shish",
        callback_data=f"add_participant:{event_id}"
    )
    builder.button(
        text="🎲 Qura tashlash (Start!)",
        callback_data=f"start_draw:{event_id}"
    )
    builder.button(
        text="👥 Ishtirokchilar ro'yxati",
        callback_data=f"list_participants:{event_id}"
    )
    builder.button(
        text="🗑️ Tadbirni o'chirish",
        callback_data=f"delete_event:{event_id}"
    )
    builder.button(
        text="🏠 Asosiy menyu",
        callback_data="main_menu"
    )
    builder.adjust(1)
    return builder.as_markup()


def get_confirm_start_kb(event_id: int) -> InlineKeyboardMarkup:
    """Qura tashlashni tasdiqlash"""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✅ Ha, boshlash!",
        callback_data=f"confirm_draw:{event_id}"
    )
    builder.button(
        text="❌ Bekor qilish",
        callback_data=f"cancel_draw:{event_id}"
    )
    builder.adjust(2)
    return builder.as_markup()


def get_back_to_menu_kb() -> InlineKeyboardMarkup:
    """Asosiy menyuga qaytish tugmasi"""
    builder = InlineKeyboardBuilder()
    builder.button(text="🏠 Asosiy menyu", callback_data="main_menu")
    return builder.as_markup()


def get_cancel_kb() -> InlineKeyboardMarkup:
    """Bekor qilish tugmasi"""
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Bekor qilish", callback_data="main_menu")
    return builder.as_markup()


def get_admin_kb() -> InlineKeyboardMarkup:
    """Admin panel tugmalari"""
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Statistika", callback_data="admin_stats")
    builder.button(text="📢 Ommaviy xabar", callback_data="admin_broadcast")
    builder.button(text="📋 Barcha tadbirlar", callback_data="admin_all_events")
    builder.button(text="🏠 Asosiy menyu", callback_data="main_menu")
    builder.adjust(2, 1, 1)
    return builder.as_markup()


def get_admin_events_kb(events: list) -> InlineKeyboardMarkup:
    """Admin uchun tadbirlar ro'yxati"""
    builder = InlineKeyboardBuilder()
    for event in events:
        status = "✅" if event.is_finished else "🔄"
        builder.button(
            text=f"{status} [{event.id}] {event.event_name}",
            callback_data=f"admin_event:{event.id}"
        )
    builder.button(text="🔙 Orqaga", callback_data="admin_panel")
    builder.adjust(1)
    return builder.as_markup()


def get_admin_event_actions_kb(event_id: int) -> InlineKeyboardMarkup:
    """Admin uchun tadbir amallari"""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="🗑️ Tadbirni o'chirish",
        callback_data=f"admin_delete_event:{event_id}"
    )
    builder.button(
        text="⏹️ Jarayonni to'xtatish",
        callback_data=f"admin_stop_event:{event_id}"
    )
    builder.button(text="🔙 Orqaga", callback_data="admin_all_events")
    builder.adjust(1)
    return builder.as_markup()
