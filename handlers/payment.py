"""
Balans to'ldirish va to'lovlar bilan ishlash
"""

from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from config import settings
from database.models import User, Payment, PaymentStatus, BankCard
from keyboards.inline import get_main_menu_kb, get_cancel_kb

router = Router()


# ──────────────────────────────────────────────────────────────────────────────
# FSM States
# ──────────────────────────────────────────────────────────────────────────────

class BalanceTopUp(StatesGroup):
    waiting_amount = State()
    waiting_receipt = State()


# ──────────────────────────────────────────────────────────────────────────────
# Balans ko'rish
# ──────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "my_balance")
async def cb_my_balance(callback: CallbackQuery, session: AsyncSession):
    """Foydalanuvchi balansini ko'rsatish"""
    user = await session.get(User, callback.from_user.id)
    
    text = (
        f"💰 <b>Sizning balansingiz</b>\n\n"
        f"💵 Mavjud: <b>{user.balance:,.0f} so'm</b>\n\n"
        f"<i>Balans to'ldirish uchun quyidagi tugmani bosing.</i>"
    )
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.button(text="💳 Balans to'ldirish", callback_data="topup_balance")
    builder.button(text="📜 To'lovlar tarixi", callback_data="payment_history")
    builder.button(text="🏠 Asosiy menyu", callback_data="main_menu")
    builder.adjust(1)
    
    await callback.message.edit_text(
        text, reply_markup=builder.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


# ──────────────────────────────────────────────────────────────────────────────
# Balans to'ldirish
# ──────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "topup_balance")
async def cb_topup_balance(callback: CallbackQuery, state: FSMContext):
    """Balans to'ldirish jarayonini boshlash"""
    await state.set_state(BalanceTopUp.waiting_amount)
    
    await callback.message.edit_text(
        "💳 <b>Balans to'ldirish</b>\n\n"
        "To'ldirishni xohlagan summani kiriting (so'm):\n"
        "<i>Masalan: 10000</i>",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(BalanceTopUp.waiting_amount)
async def process_topup_amount(message: Message, state: FSMContext, session: AsyncSession):
    """Summani qabul qilish va karta raqamini ko'rsatish"""
    try:
        amount = float(message.text.strip().replace(" ", "").replace(",", ""))
        
        if amount < 1000:
            await message.answer(
                "❌ Minimal to'lov summasi: 1,000 so'm",
                reply_markup=get_cancel_kb()
            )
            return
        
        if amount > 10_000_000:
            await message.answer(
                "❌ Maksimal to'lov summasi: 10,000,000 so'm",
                reply_markup=get_cancel_kb()
            )
            return
        
    except ValueError:
        await message.answer(
            "❌ Noto'g'ri format. Faqat raqam kiriting (masalan: 10000)",
            reply_markup=get_cancel_kb()
        )
        return
    
    # Faol bank kartasini olish
    result = await session.execute(
        select(BankCard).where(BankCard.is_active == True).limit(1)
    )
    card = result.scalar_one_or_none()
    
    if not card:
        await message.answer(
            "⚠️ Hozirda to'lov qabul qilinmayapti. Keyinroq urinib ko'ring.",
            reply_markup=get_main_menu_kb()
        )
        await state.clear()
        return
    
    # To'lov yozuvini yaratish (PENDING holatida)
    payment = Payment(
        user_id=message.from_user.id,
        amount=amount,
        status=PaymentStatus.PENDING
    )
    session.add(payment)
    await session.flush()
    
    await state.update_data(payment_id=payment.id, amount=amount)
    await state.set_state(BalanceTopUp.waiting_receipt)
    
    card_text = (
        f"💳 <b>To'lov ma'lumotlari</b>\n\n"
        f"💵 Summa: <b>{amount:,.0f} so'm</b>\n\n"
        f"📌 Karta raqami:\n<code>{card.card_number}</code>\n"
        f"👤 Egasi: {card.card_holder}\n"
    )
    if card.bank_name:
        card_text += f"🏦 Bank: {card.bank_name}\n"
    
    card_text += (
        f"\n✅ Pulni yuqoridagi kartaga o'tkazing.\n"
        f"📸 So'ngra to'lov chekining <b>rasmini</b> yuboring."
    )
    
    await message.answer(
        card_text,
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )


@router.message(BalanceTopUp.waiting_receipt, F.photo)
async def process_receipt_photo(
    message: Message, state: FSMContext, session: AsyncSession, bot: Bot
):
    """Chek rasmini qabul qilish va adminlarga yuborish"""
    data = await state.get_data()
    payment_id: int = data["payment_id"]
    amount: float = data["amount"]
    
    # Rasmning file_id sini saqlash
    photo = message.photo[-1]  # Eng katta o'lchamdagi rasm
    payment = await session.get(Payment, payment_id)
    payment.receipt_file_id = photo.file_id
    await session.flush()
    
    user = await session.get(User, message.from_user.id)
    
    # Foydalanuvchiga javob
    await message.answer(
        f"✅ Chek qabul qilindi!\n\n"
        f"💵 Summa: <b>{amount:,.0f} so'm</b>\n\n"
        f"⏳ To'lovingiz admin tomonidan tekshirilmoqda.\n"
        f"Tasdiqlangandan so'ng balansingizga qo'shiladi.",
        reply_markup=get_main_menu_kb(),
        parse_mode="HTML"
    )
    
    await state.clear()
    
    # Adminga xabar yuborish
    admin_text = (
        f"🔔 <b>Yangi to'lov so'rovi!</b>\n\n"
        f"👤 Foydalanuvchi: {user.full_name}\n"
        f"🆔 ID: <code>{user.user_id}</code>\n"
        f"📱 Username: @{user.username or 'yo\'q'}\n\n"
        f"💵 Summa: <b>{amount:,.0f} so'm</b>\n"
        f"🆔 To'lov ID: {payment_id}"
    )
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Tasdiqlash", callback_data=f"confirm_payment:{payment_id}")
    builder.button(text="❌ Rad etish", callback_data=f"reject_payment:{payment_id}")
    builder.adjust(2)
    
    try:
        await bot.send_photo(
            chat_id=settings.SUPERADMIN_ID,
            photo=photo.file_id,
            caption=admin_text,
            reply_markup=builder.as_markup(),
            parse_mode="HTML"
        )
    except Exception as e:
        # Admin offline bo'lsa ham to'lov saqlanadi
        pass


@router.message(BalanceTopUp.waiting_receipt)
async def process_invalid_receipt(message: Message):
    """Agar rasm emas, matn yuborilsa"""
    await message.answer(
        "❌ Iltimos, to'lov chekining <b>rasmini</b> yuboring!",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )


# ──────────────────────────────────────────────────────────────────────────────
# To'lovlar tarixi
# ──────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "payment_history")
async def cb_payment_history(callback: CallbackQuery, session: AsyncSession):
    """Foydalanuvchining to'lovlar tarixini ko'rsatish"""
    result = await session.execute(
        select(Payment)
        .where(Payment.user_id == callback.from_user.id)
        .order_by(Payment.created_at.desc())
        .limit(10)
    )
    payments = result.scalars().all()
    
    if not payments:
        await callback.message.edit_text(
            "📜 To'lovlar tarixi bo'sh.",
            reply_markup=get_main_menu_kb()
        )
        await callback.answer()
        return
    
    lines = ["📜 <b>To'lovlar tarixi</b> (oxirgi 10 ta):\n"]
    
    status_emoji = {
        PaymentStatus.PENDING: "⏳",
        PaymentStatus.CONFIRMED: "✅",
        PaymentStatus.REJECTED: "❌"
    }
    
    for p in payments:
        emoji = status_emoji[p.status]
        date_str = p.created_at.strftime("%d.%m.%Y %H:%M")
        lines.append(
            f"{emoji} {p.amount:,.0f} so'm — {date_str}"
        )
        if p.status == PaymentStatus.REJECTED and p.admin_note:
            lines.append(f"   <i>Sabab: {p.admin_note}</i>")
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.button(text="💰 Balansim", callback_data="my_balance")
    builder.button(text="🏠 Asosiy menyu", callback_data="main_menu")
    builder.adjust(2)
    
    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await callback.answer()
