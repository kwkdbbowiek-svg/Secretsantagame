"""Superadmin panel — to'liq boshqaruv"""

import io
from datetime import date

import openpyxl
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, BufferedInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from config import settings
from database.models import (
    User, Event, Participant, Payment, PaymentStatus,
    BankCard, SpendLog, EventType
)

router = Router()


def is_admin(uid: int) -> bool:
    return uid == settings.SUPERADMIN_ID


def admin_kb():
    b = InlineKeyboardBuilder()
    b.button(text="📊 Statistika",          callback_data="admin_stats")
    b.button(text="📢 Ommaviy xabar",       callback_data="admin_broadcast")
    b.button(text="📋 Barcha tadbirlar",     callback_data="admin_all_events")
    b.button(text="👥 Foydalanuvchilar",     callback_data="admin_users")
    b.button(text="💳 Kartalar",            callback_data="admin_cards")
    b.button(text="💰 Kutilgan to'lovlar",  callback_data="admin_pending_payments")
    b.button(text="📈 Bot hisobi",          callback_data="admin_income")
    b.button(text="🏠 Asosiy menyu",        callback_data="main_menu")
    b.adjust(2, 2, 2, 1, 1)
    return b.as_markup()


class BroadcastState(StatesGroup):
    waiting_message = State()


class CardAddState(StatesGroup):
    waiting_card_number = State()
    waiting_card_holder = State()
    waiting_bank_name   = State()


class RejectPaymentState(StatesGroup):
    waiting_reason = State()


# ── Kirish ────────────────────────────────────────────────────────────────────

@router.message(Command("admin"))
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ Sizda bu komandani ishlatish huquqi yo'q.")
        return
    await message.answer("🔑 <b>Admin Panel</b>", reply_markup=admin_kb(), parse_mode="HTML")


@router.callback_query(F.data == "admin_panel")
async def cb_admin_panel(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    await callback.message.edit_text("🔑 <b>Admin Panel</b>", reply_markup=admin_kb(), parse_mode="HTML")
    await callback.answer()


# ── Statistika ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_stats")
async def cb_admin_stats(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    today = date.today()

    user_count      = await session.scalar(select(func.count()).select_from(User))
    blocked_users   = await session.scalar(select(func.count()).select_from(User).where(User.is_blocked == True))
    total_events    = await session.scalar(select(func.count()).select_from(Event))
    active_events   = await session.scalar(select(func.count()).select_from(Event).where(Event.is_finished == False))

    # Bugungi yangi foydalanuvchilar
    from sqlalchemy import cast, Date
    new_today = await session.scalar(
        select(func.count()).select_from(User).where(
            cast(User.joined_at, Date) == today
        )
    )

    # Bugungi sotuvlar (tasdiqlangan to'lovlar)
    confirmed_today = await session.scalar(
        select(func.count()).select_from(Payment).where(
            Payment.status == PaymentStatus.CONFIRMED,
            cast(Payment.confirmed_at, Date) == today
        )
    )
    income_today = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.status == PaymentStatus.CONFIRMED,
            cast(Payment.confirmed_at, Date) == today
        )
    )
    total_income = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.status == PaymentStatus.CONFIRMED
        )
    )

    text = (
        "📊 <b>Bot Statistikasi</b>\n\n"
        f"👤 Jami foydalanuvchilar: <b>{user_count}</b>\n"
        f"🚫 Botni bloklagan: <b>{blocked_users}</b>\n"
        f"🆕 Bugun qo'shildi: <b>{new_today}</b>\n\n"
        f"🎄 Jami tadbirlar: <b>{total_events}</b>\n"
        f"🔄 Faol tadbirlar: <b>{active_events}</b>\n\n"
        f"💰 Bugungi sotuvlar: <b>{confirmed_today} ta</b>\n"
        f"💵 Bugungi daromad: <b>{income_today:,.0f} so'm</b>\n"
        f"📈 Jami daromad: <b>{total_income:,.0f} so'm</b>"
    )

    b = InlineKeyboardBuilder()
    b.button(text="🔙 Admin panel", callback_data="admin_panel")
    await callback.message.edit_text(text, reply_markup=b.as_markup(), parse_mode="HTML")
    await callback.answer()


# ── Bot hisobi ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_income")
async def cb_admin_income(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    total_income = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.status == PaymentStatus.CONFIRMED
        )
    )
    pending_count = await session.scalar(
        select(func.count()).select_from(Payment).where(Payment.status == PaymentStatus.PENDING)
    )
    pending_sum = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.status == PaymentStatus.PENDING
        )
    )
    spend_total = await session.scalar(
        select(func.coalesce(func.sum(SpendLog.amount), 0)).select_from(SpendLog)
    )
    # Hozirgi umumiy balanslar
    all_balances = await session.scalar(
        select(func.coalesce(func.sum(User.balance), 0))
    )

    text = (
        "📈 <b>Bot Hisobi</b>\n\n"
        f"✅ Jami tasdiqlangan to'lovlar: <b>{total_income:,.0f} so'm</b>\n"
        f"⏳ Kutilayotgan to'lovlar: <b>{pending_count} ta ({pending_sum:,.0f} so'm)</b>\n\n"
        f"💸 Foydalanuvchilar sarflagan: <b>{spend_total:,.0f} so'm</b>\n"
        f"💰 Foydalanuvchilar balansi (jami): <b>{all_balances:,.0f} so'm</b>"
    )

    b = InlineKeyboardBuilder()
    b.button(text="🔙 Admin panel", callback_data="admin_panel")
    await callback.message.edit_text(text, reply_markup=b.as_markup(), parse_mode="HTML")
    await callback.answer()


# ── To'lovlarni tasdiqlash/rad etish ─────────────────────────────────────────

@router.callback_query(F.data == "admin_pending_payments")
async def cb_pending_payments(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    result = await session.execute(
        select(Payment).where(Payment.status == PaymentStatus.PENDING)
        .order_by(Payment.created_at).limit(20)
    )
    payments = result.scalars().all()

    if not payments:
        b = InlineKeyboardBuilder()
        b.button(text="🔙 Admin panel", callback_data="admin_panel")
        await callback.message.edit_text(
            "✅ Kutilayotgan to'lovlar yo'q.", reply_markup=b.as_markup()
        )
        await callback.answer(); return

    b = InlineKeyboardBuilder()
    for p in payments:
        user = await session.get(User, p.user_id)
        uname = f"@{user.username}" if user and user.username else str(p.user_id)
        b.button(
            text=f"⏳ {p.amount:,.0f} so'm — {uname}",
            callback_data=f"view_payment:{p.id}"
        )
    b.button(text="🔙 Admin panel", callback_data="admin_panel")
    b.adjust(1)

    await callback.message.edit_text(
        f"💰 <b>Kutilayotgan to'lovlar ({len(payments)} ta):</b>",
        reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("view_payment:"))
async def cb_view_payment(callback: CallbackQuery, session: AsyncSession, bot: Bot):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    pid = int(callback.data.split(":")[1])
    payment = await session.get(Payment, pid)
    if not payment:
        await callback.answer("Topilmadi!", show_alert=True); return

    user = await session.get(User, payment.user_id)
    uname = f"@{user.username}" if user and user.username else "—"
    text = (
        f"💰 <b>To'lov #{pid}</b>\n\n"
        f"👤 {user.full_name if user else '—'} ({uname})\n"
        f"💵 Summa: <b>{payment.amount:,.0f} so'm</b>\n"
        f"📅 Sana: {payment.created_at.strftime('%d.%m.%Y %H:%M')}"
    )
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"confirm_payment:{pid}")
    b.button(text="❌ Rad etish",  callback_data=f"reject_payment:{pid}")
    b.button(text="🔙 Orqaga",    callback_data="admin_pending_payments")
    b.adjust(2, 1)

    if payment.receipt_file_id:
        try:
            await callback.message.delete()
            await bot.send_photo(
                chat_id=callback.from_user.id,
                photo=payment.receipt_file_id,
                caption=text, reply_markup=b.as_markup(), parse_mode="HTML"
            )
        except Exception:
            await callback.message.edit_text(text, reply_markup=b.as_markup(), parse_mode="HTML")
    else:
        await callback.message.edit_text(text, reply_markup=b.as_markup(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("confirm_payment:"))
async def cb_confirm_payment(callback: CallbackQuery, session: AsyncSession, bot: Bot):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    pid = int(callback.data.split(":")[1])
    payment = await session.get(Payment, pid)
    if not payment:
        await callback.answer("Topilmadi!", show_alert=True); return
    if payment.status != PaymentStatus.PENDING:
        await callback.answer("Bu to'lov allaqachon ko'rib chiqilgan!", show_alert=True); return

    from datetime import datetime, timezone
    payment.status = PaymentStatus.CONFIRMED
    payment.confirmed_at = datetime.now(timezone.utc)

    user = await session.get(User, payment.user_id)
    user.balance += payment.amount
    await session.flush()

    try:
        await bot.send_message(
            chat_id=payment.user_id,
            text=(
                f"✅ <b>To'lovingiz tasdiqlandi!</b>\n\n"
                f"💵 <b>{payment.amount:,.0f} so'm</b> balansingizga qo'shildi.\n"
                f"💰 Joriy balans: <b>{user.balance:,.0f} so'm</b>"
            ),
            parse_mode="HTML"
        )
    except Exception:
        pass

    await callback.answer(f"✅ {payment.amount:,.0f} so'm tasdiqlandi!", show_alert=True)
    try:
        await callback.message.edit_caption(
            caption=f"✅ <b>TASDIQLANDI</b> — {payment.amount:,.0f} so'm\n👤 user_id: {payment.user_id}",
            parse_mode="HTML"
        )
    except Exception:
        try:
            await callback.message.edit_text(
                f"✅ <b>TASDIQLANDI</b> — {payment.amount:,.0f} so'm",
                parse_mode="HTML"
            )
        except Exception:
            pass


@router.callback_query(F.data.startswith("reject_payment:"))
async def cb_reject_payment(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    pid = int(callback.data.split(":")[1])
    await state.set_state(RejectPaymentState.waiting_reason)
    await state.update_data(payment_id=pid)

    b = InlineKeyboardBuilder()
    b.button(text="❌ Bekor qilish", callback_data="admin_pending_payments")
    await callback.message.answer(
        f"❌ To'lov #{pid} ni rad etish sababi (ixtiyoriy, Enter bosing yoki yozing):",
        reply_markup=b.as_markup()
    )
    await callback.answer()


@router.message(RejectPaymentState.waiting_reason)
async def process_reject_reason(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear(); return

    data = await state.get_data()
    pid: int = data["payment_id"]
    reason = message.text.strip() if message.text else "—"

    payment = await session.get(Payment, pid)
    if not payment or payment.status != PaymentStatus.PENDING:
        await message.answer("To'lov topilmadi yoki allaqachon ko'rib chiqilgan!")
        await state.clear(); return

    payment.status = PaymentStatus.REJECTED
    payment.admin_note = reason
    await session.flush()

    try:
        await bot.send_message(
            chat_id=payment.user_id,
            text=(
                f"❌ <b>To'lovingiz rad etildi.</b>\n\n"
                f"💵 Summa: <b>{payment.amount:,.0f} so'm</b>\n"
                f"📝 Sabab: {reason}\n\n"
                f"Qayta urinib ko'ring yoki admin bilan bog'laning."
            ),
            parse_mode="HTML"
        )
    except Exception:
        pass

    await state.clear()
    await message.answer(f"✅ To'lov #{pid} rad etildi.", reply_markup=None)


# ── Bank kartalar boshqaruvi ──────────────────────────────────────────────────

@router.callback_query(F.data == "admin_cards")
async def cb_admin_cards(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    result = await session.execute(select(BankCard).order_by(BankCard.added_at.desc()))
    cards = result.scalars().all()

    b = InlineKeyboardBuilder()
    for c in cards:
        status = "✅" if c.is_active else "⛔"
        b.button(text=f"{status} {c.card_number} — {c.card_holder}",
                 callback_data=f"admin_card:{c.id}")
    b.button(text="➕ Karta qo'shish", callback_data="admin_add_card")
    b.button(text="🔙 Admin panel",    callback_data="admin_panel")
    b.adjust(1)

    await callback.message.edit_text(
        f"💳 <b>Bank kartalar ({len(cards)} ta):</b>\n\n✅ faol | ⛔ nofaol",
        reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_card:"))
async def cb_admin_card_detail(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    cid = int(callback.data.split(":")[1])
    card = await session.get(BankCard, cid)
    if not card:
        await callback.answer("Topilmadi!", show_alert=True); return

    status = "✅ Faol" if card.is_active else "⛔ Nofaol"
    text = (
        f"💳 <b>Karta ma'lumotlari</b>\n\n"
        f"Raqam: <code>{card.card_number}</code>\n"
        f"Egasi: {card.card_holder}\n"
        f"Bank: {card.bank_name or '—'}\n"
        f"Holat: {status}"
    )

    toggle_label = "⛔ O'chirish" if card.is_active else "✅ Yoqish"
    b = InlineKeyboardBuilder()
    b.button(text=toggle_label, callback_data=f"admin_toggle_card:{cid}")
    b.button(text="🗑️ O'chirish", callback_data=f"admin_delete_card:{cid}")
    b.button(text="🔙 Orqaga",    callback_data="admin_cards")
    b.adjust(2, 1)
    await callback.message.edit_text(text, reply_markup=b.as_markup(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("admin_toggle_card:"))
async def cb_toggle_card(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    cid = int(callback.data.split(":")[1])
    card = await session.get(BankCard, cid)
    if not card:
        await callback.answer("Topilmadi!", show_alert=True); return
    card.is_active = not card.is_active
    await session.flush()
    status = "yoqildi ✅" if card.is_active else "o'chirildi ⛔"
    await callback.answer(f"Karta {status}!", show_alert=True)
    await cb_admin_card_detail(callback, session)


@router.callback_query(F.data.startswith("admin_delete_card:"))
async def cb_delete_card(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    cid = int(callback.data.split(":")[1])
    card = await session.get(BankCard, cid)
    if card:
        await session.delete(card)
        await session.flush()
    await callback.answer("🗑️ Karta o'chirildi!", show_alert=True)
    await cb_admin_cards(callback, session)


@router.callback_query(F.data == "admin_add_card")
async def cb_admin_add_card(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    await state.set_state(CardAddState.waiting_card_number)
    b = InlineKeyboardBuilder()
    b.button(text="❌ Bekor qilish", callback_data="admin_cards")
    await callback.message.edit_text(
        "💳 <b>Yangi karta qo'shish</b>\n\nKarta raqamini kiriting:\n<i>Masalan: 8600 1234 5678 9012</i>",
        reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


@router.message(CardAddState.waiting_card_number)
async def process_card_number(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear(); return
    raw = message.text.strip().replace(" ", "")
    if not raw.isdigit() or not (13 <= len(raw) <= 19):
        await message.answer("❌ Noto'g'ri karta raqami. Qayta kiriting:")
        return
    formatted = " ".join(raw[i:i+4] for i in range(0, len(raw), 4))
    await state.update_data(card_number=formatted)
    await state.set_state(CardAddState.waiting_card_holder)
    await message.answer("👤 Karta egasining to'liq ismini kiriting:")


@router.message(CardAddState.waiting_card_holder)
async def process_card_holder(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear(); return
    await state.update_data(card_holder=message.text.strip())
    await state.set_state(CardAddState.waiting_bank_name)
    b = InlineKeyboardBuilder()
    b.button(text="⏭️ O'tkazib yuborish", callback_data="skip_bank_name")
    await message.answer("🏦 Bank nomini kiriting (ixtiyoriy):", reply_markup=b.as_markup())


@router.message(CardAddState.waiting_bank_name)
async def process_bank_name(message: Message, state: FSMContext, session: AsyncSession):
    if not is_admin(message.from_user.id):
        await state.clear(); return
    await _save_card(message, state, session, bank_name=message.text.strip())


@router.callback_query(F.data == "skip_bank_name", CardAddState.waiting_bank_name)
async def cb_skip_bank(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    await _save_card(callback.message, state, session, bank_name=None, answer_mode="edit")
    await callback.answer()


async def _save_card(message, state, session, bank_name, answer_mode="answer"):
    data = await state.get_data()
    card = BankCard(
        card_number=data["card_number"],
        card_holder=data["card_holder"],
        bank_name=bank_name,
        is_active=True
    )
    session.add(card)
    await session.flush()
    await state.clear()
    b = InlineKeyboardBuilder()
    b.button(text="💳 Kartalar", callback_data="admin_cards")
    text = (
        f"✅ <b>Karta qo'shildi!</b>\n\n"
        f"Raqam: <code>{data['card_number']}</code>\n"
        f"Egasi: {data['card_holder']}\n"
        f"Bank: {bank_name or '—'}"
    )
    if answer_mode == "edit":
        await message.edit_text(text, reply_markup=b.as_markup(), parse_mode="HTML")
    else:
        await message.answer(text, reply_markup=b.as_markup(), parse_mode="HTML")


# ── Foydalanuvchilar ro'yxati + Excel ────────────────────────────────────────

@router.callback_query(F.data == "admin_users")
async def cb_admin_users(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    user_count    = await session.scalar(select(func.count()).select_from(User))
    blocked_count = await session.scalar(
        select(func.count()).select_from(User).where(User.is_blocked == True))

    b = InlineKeyboardBuilder()
    b.button(text="📥 Excel yuklab olish", callback_data="admin_users_excel")
    b.button(text="🚫 Bloklangan foydalanuvchilar", callback_data="admin_blocked_users")
    b.button(text="🔙 Admin panel", callback_data="admin_panel")
    b.adjust(1)

    await callback.message.edit_text(
        f"👥 <b>Foydalanuvchilar</b>\n\n"
        f"Jami: <b>{user_count}</b>\n"
        f"Bloklagan: <b>{blocked_count}</b>",
        reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "admin_users_excel")
async def cb_users_excel(callback: CallbackQuery, session: AsyncSession, bot: Bot):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    await callback.answer("⏳ Excel tayyorlanmoqda...")

    result = await session.execute(
        select(User).order_by(User.joined_at.desc())
    )
    users = result.scalars().all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Foydalanuvchilar"

    headers = ["#", "ID", "Ism", "Username", "Balans (so'm)",
               "Bloklagan", "Qo'shilgan sana"]
    for col, h in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=h)

    for row, u in enumerate(users, 2):
        ws.cell(row=row, column=1, value=row - 1)
        ws.cell(row=row, column=2, value=u.user_id)
        ws.cell(row=row, column=3, value=u.full_name)
        ws.cell(row=row, column=4, value=f"@{u.username}" if u.username else "—")
        ws.cell(row=row, column=5, value=u.balance)
        ws.cell(row=row, column=6, value="Ha" if u.is_blocked else "Yo'q")
        ws.cell(row=row, column=7, value=u.joined_at.strftime("%d.%m.%Y %H:%M"))

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    today_str = date.today().strftime("%d_%m_%Y")
    file = BufferedInputFile(buf.read(), filename=f"users_{today_str}.xlsx")

    await bot.send_document(
        chat_id=callback.from_user.id,
        document=file,
        caption=f"👥 Foydalanuvchilar ro'yxati — {len(users)} ta\n📅 {date.today().strftime('%d.%m.%Y')}"
    )


@router.callback_query(F.data == "admin_blocked_users")
async def cb_blocked_users(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    result = await session.execute(
        select(User).where(User.is_blocked == True).limit(30)
    )
    users = result.scalars().all()

    if not users:
        b = InlineKeyboardBuilder()
        b.button(text="🔙 Orqaga", callback_data="admin_users")
        await callback.message.edit_text(
            "✅ Botni bloklagan foydalanuvchilar yo'q.", reply_markup=b.as_markup()
        )
        await callback.answer(); return

    lines = ["🚫 <b>Botni bloklagan foydalanuvchilar:</b>\n"]
    for i, u in enumerate(users, 1):
        uname = f"@{u.username}" if u.username else "—"
        lines.append(f"{i}. {u.full_name} ({uname}) — ID: <code>{u.user_id}</code>")

    b = InlineKeyboardBuilder()
    b.button(text="🔙 Orqaga", callback_data="admin_users")
    await callback.message.edit_text(
        "\n".join(lines), reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


# ── Barcha tadbirlar ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_all_events")
async def cb_admin_all_events(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    result = await session.execute(
        select(Event).order_by(Event.created_at.desc()).limit(40)
    )
    events = result.scalars().all()

    if not events:
        b = InlineKeyboardBuilder()
        b.button(text="🔙 Admin panel", callback_data="admin_panel")
        await callback.message.edit_text(
            "📋 Hali hech qanday tadbir yo'q.", reply_markup=b.as_markup()
        )
        await callback.answer(); return

    b = InlineKeyboardBuilder()
    for ev in events:
        st = "✅" if ev.is_finished else "🔄"
        tp = "👑" if ev.event_type == EventType.VIP else "📌"
        b.button(
            text=f"{st}{tp} [{ev.id}] {ev.event_name}",
            callback_data=f"admin_event:{ev.id}"
        )
    b.button(text="🔙 Admin panel", callback_data="admin_panel")
    b.adjust(1)

    await callback.message.edit_text(
        "📋 <b>Barcha tadbirlar (oxirgi 40):</b>\n✅ yakunlangan | 🔄 faol | 👑 VIP | 📌 Oddiy",
        reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_event:"))
async def cb_admin_event(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    eid = int(callback.data.split(":")[1])
    ev = await session.get(Event, eid)
    if not ev:
        await callback.answer("Topilmadi!", show_alert=True); return

    creator = await session.get(User, ev.creator_id)
    p_count = await session.scalar(
        select(func.count()).select_from(Participant).where(Participant.event_id == eid)
    )
    cinfo = f"@{creator.username}" if creator and creator.username else str(ev.creator_id)
    tp = "👑 VIP" if ev.event_type == EventType.VIP else "📌 Oddiy"
    st = "✅ Yakunlangan" if ev.is_finished else "🔄 Faol"
    text = (
        f"🎄 <b>{ev.event_name}</b>\n\n"
        f"🆔 ID: {ev.id}\n"
        f"📌 Tur: {tp}\n"
        f"📌 Holat: {st}\n"
        f"👤 Yaratuvchi: {cinfo}\n"
        f"👥 Ishtirokchilar: {p_count} ta\n"
        f"📅 Yaratilgan: {ev.created_at.strftime('%d.%m.%Y %H:%M')}"
    )
    b = InlineKeyboardBuilder()
    b.button(text="🗑️ O'chirish",      callback_data=f"admin_delete_event:{eid}")
    b.button(text="⏹️ To'xtatish",      callback_data=f"admin_stop_event:{eid}")
    b.button(text="🔙 Orqaga",          callback_data="admin_all_events")
    b.adjust(2, 1)
    await callback.message.edit_text(text, reply_markup=b.as_markup(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("admin_delete_event:"))
async def cb_admin_delete_event(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    eid = int(callback.data.split(":")[1])
    ev = await session.get(Event, eid)
    if ev:
        name = ev.event_name
        await session.delete(ev)
        await session.flush()
        await callback.answer(f"🗑️ '{name}' o'chirildi!", show_alert=True)
    await cb_admin_all_events(callback, session)


@router.callback_query(F.data.startswith("admin_stop_event:"))
async def cb_admin_stop_event(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    eid = int(callback.data.split(":")[1])
    ev = await session.get(Event, eid)
    if not ev:
        await callback.answer("Topilmadi!", show_alert=True); return
    if ev.is_finished:
        await callback.answer("Allaqachon yakunlangan!", show_alert=True); return
    ev.is_finished = True
    await session.flush()
    await callback.answer("⏹️ Tadbir to'xtatildi!", show_alert=True)
    await cb_admin_event(callback, session)


# ── Ommaviy xabar ─────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_broadcast")
async def cb_admin_broadcast(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    await state.set_state(BroadcastState.waiting_message)
    b = InlineKeyboardBuilder()
    b.button(text="❌ Bekor qilish", callback_data="admin_panel")
    await callback.message.edit_text(
        "📢 <b>Ommaviy xabar</b>\n\nYuborish uchun xabar matnini kiriting:",
        reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


@router.message(BroadcastState.waiting_message)
async def process_broadcast(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear(); return
    if not message.text:
        await message.answer("❌ Faqat matn xabar yuboring."); return

    await state.clear()
    result = await session.execute(select(User.user_id).where(User.is_blocked == False))
    user_ids = result.scalars().all()

    sent = failed = 0
    status_msg = await message.answer(f"⏳ Yuborilmoqda... 0/{len(user_ids)}")

    for i, uid in enumerate(user_ids, 1):
        try:
            await bot.send_message(uid, message.text, parse_mode="HTML")
            sent += 1
        except Exception:
            failed += 1
        if i % 50 == 0:
            try:
                await status_msg.edit_text(f"⏳ Yuborilmoqda... {i}/{len(user_ids)}")
            except Exception:
                pass

    await status_msg.edit_text(
        f"📢 <b>Ommaviy xabar yuborildi!</b>\n\n"
        f"✅ Muvaffaqiyatli: {sent}\n❌ Yetmadi: {failed}\n📊 Jami: {len(user_ids)}",
        parse_mode="HTML"
    )
