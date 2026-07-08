"""
Start handler.

/start bosilganda:
  1. Foydalanuvchi DB ga yoziladi yoki yangilanadi
  2. Agar u avval biror tugallangan tadbirning ishtirokchisi bo'lib,
     unga xabar yetmagan bo'lsa (notification_sent=False) —
     xabar avtomatik yuboriladi ("kechikkan xabar")
"""

import asyncio
import logging

from aiogram import Router, F, Bot
from aiogram.exceptions import TelegramForbiddenError
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database.models import User, Event, Participant
from keyboards.inline import get_main_menu_kb

logger = logging.getLogger(__name__)
router = Router()


# ─────────────────────────────────────────────────────────────────────────────
# Yordamchi funksiyalar
# ─────────────────────────────────────────────────────────────────────────────

async def _upsert_user(session: AsyncSession, tg_user) -> User:
    """Foydalanuvchini DB ga yozish yoki yangilash.
    tg_user — message.from_user yoki callback.from_user.
    """
    user = await session.get(User, tg_user.id)
    if not user:
        user = User(
            user_id=tg_user.id,
            username=tg_user.username,
            full_name=tg_user.full_name,
            balance=0.0,
            is_blocked=False,
        )
        session.add(user)
    else:
        # Username o'zgargan bo'lishi mumkin — yangilaymiz
        user.username    = tg_user.username
        user.full_name   = tg_user.full_name
        user.is_blocked  = False  # qayta start bosgan — bloklama belgisini olib tashlaymiz
    await session.flush()
    return user


async def _sync_participant_user_ids(
    session: AsyncSession, user: User
) -> None:
    """
    Foydalanuvchi botga kirganida, uning username'i bilan
    ro'yxatdagi barcha Participant yozuvlarini user_id bilan bog'laymiz.
    Bu keyingi xabar yuborishlar uchun muhim.
    """
    if not user.username:
        return

    result = await session.execute(
        select(Participant).where(
            Participant.telegram_username == user.username.lower(),
            Participant.telegram_user_id.is_(None)
        )
    )
    participants = result.scalars().all()
    for p in participants:
        p.telegram_user_id = user.user_id

    if participants:
        await session.flush()
        logger.info(
            "Synced user_id=%s for %d participant record(s) (username=@%s)",
            user.user_id, len(participants), user.username
        )


async def _deliver_pending_notifications(
    session: AsyncSession, bot: Bot, user: User
) -> list[str]:
    """
    Foydalanuvchiga yuborilmagan (notification_sent=False) barcha
    tugallangan tadbir xabarlarini yuboradi.

    Returns: yuborilgan xabarlar tavsifi ro'yxati (log uchun).
    """
    if not user.username:
        return []

    # Bu foydalanuvchining username'i bilan ishtirokchi bo'lib,
    # draw bo'lgan lekin xabar yetmagan yozuvlar
    result = await session.execute(
        select(Participant).where(
            Participant.telegram_username == user.username.lower(),
            Participant.notification_sent == False,        # noqa: E712
            Participant.target_username.is_not(None)       # draw bo'lgan
        )
    )
    pending = result.scalars().all()
    delivered = []

    for p in pending:
        event = await session.get(Event, p.event_id)
        if not event or not event.is_finished:
            continue

        msg_text = (
            f"🎅 Salom, <b>{p.full_name}</b>!\n\n"
            f"Siz <b>«{event.event_name}»</b> tadbiri doirasida\n"
            f"👤 <b>{p.target_full_name}</b> (@{p.target_username}) "
            f"uchun <b>Yashirin Santa</b> bo'ldingiz! 🎄\n\n"
            f"🎁 Unga chiroyli sovg'a tayyorlang — u buni bilmaydi! 🤫\n\n"
            f"<i>📬 Bu xabar sizga biroz kechikib yetdi — "
            f"draw paytida botni ishga tushirmagan edingiz.</i>"
        )

        try:
            await bot.send_message(
                chat_id=user.user_id,
                text=msg_text,
                parse_mode="HTML"
            )
            p.notification_sent  = True
            p.telegram_user_id   = user.user_id
            delivered.append(f"event_id={p.event_id} → {p.target_full_name}")
            logger.info(
                "Delivered pending notification: user_id=%s event=%s",
                user.user_id, event.event_name
            )
        except TelegramForbiddenError:
            logger.warning("User %s blocked the bot, cannot deliver.", user.user_id)
        except Exception as exc:
            logger.error("Failed to deliver pending notification: %s", exc)

        await asyncio.sleep(0.05)

    if delivered:
        await session.flush()

    return delivered


# ─────────────────────────────────────────────────────────────────────────────
# /start
# ─────────────────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, bot: Bot):
    tg = message.from_user

    # 1. Foydalanuvchini kayit qilish / yangilash
    user = await _upsert_user(session, tg)

    # 2. Bu username bilan bog'liq participant yozuvlarini user_id bilan bog'lash
    await _sync_participant_user_ids(session, user)

    # 3. Kechikkan xabarlarni yuborish
    delivered = await _deliver_pending_notifications(session, bot, user)

    # 4. Xush kelibsiz xabari
    welcome = (
        f"🎅 <b>Salom, {tg.first_name}!</b>\n\n"
        "Bu bot yordamida do'stlaringiz yoki hamkasblaringiz bilan "
        "<b>Secret Santa</b> o'yinini tashkil qila olasiz!\n\n"
        "🎁 Har bir ishtirokchi bittadan sovg'a beradi va bittadan oladi.\n"
        "🤫 Kim kimga sovg'a berayotgani sir saqlanadi!\n\n"
        f"💰 Balansingiz: <b>{user.balance:,.0f} so'm</b>"
    )

    if delivered:
        welcome += (
            f"\n\n📬 <b>{len(delivered)} ta kechikkan xabar</b> "
            f"sizga yuborildi — pastga qarang!"
        )

    await message.answer(welcome, reply_markup=get_main_menu_kb(), parse_mode="HTML")


# ─────────────────────────────────────────────────────────────────────────────
# Callback — asosiy menyu
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "main_menu")
async def cb_main_menu(callback: CallbackQuery, session: AsyncSession):
    user = await _upsert_user(session, callback.from_user)
    await callback.message.edit_text(
        f"🎅 <b>Secret Santa Bot</b>\n\n"
        f"💰 Balansingiz: <b>{user.balance:,.0f} so'm</b>",
        reply_markup=get_main_menu_kb(),
        parse_mode="HTML"
    )
    await callback.answer()


# ─────────────────────────────────────────────────────────────────────────────
# Callback — mening tadbirlarim
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "my_events")
async def cb_my_events(callback: CallbackQuery, session: AsyncSession):
    result = await session.execute(
        select(Event)
        .where(Event.creator_id == callback.from_user.id)
        .order_by(Event.created_at.desc())
        .limit(10)
    )
    events = result.scalars().all()

    if not events:
        await callback.message.edit_text(
            "📋 Siz hali hech qanday tadbir yaratmagansiz.",
            reply_markup=get_main_menu_kb()
        )
        await callback.answer()
        return

    b = InlineKeyboardBuilder()
    for ev in events:
        icon = "✅" if ev.is_finished else "🔄"
        b.button(text=f"{icon} {ev.event_name}", callback_data=f"show_event:{ev.id}")
    b.button(text="🏠 Asosiy menyu", callback_data="main_menu")
    b.adjust(1)

    await callback.message.edit_text(
        "📋 <b>Sizning tadbirlaringiz:</b>\n✅ yakunlangan | 🔄 davom etmoqda",
        reply_markup=b.as_markup(),
        parse_mode="HTML"
    )
    await callback.answer()
