"""
Tadbir yaratish, ishtirokchi qo'shish, qura tashlash.

Xabar yuborish mantigi:
  - Ishtirokchi qo'shilganda telegram_username saqlanadi
  - Agar o'sha username bilan foydalanuvchi botda ro'yxatda bo'lsa,
    uning user_id si ham saqlanadi → xabar to'g'ridan-to'g'ri yuboriladi
  - Aks holda: xabar yetkazilmagan deb hisoblanadi va yaratuvchiga xabar beriladi
"""

import re
import asyncio

from aiogram import Router, F, Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from database.models import Event, Participant, User, EventType
from keyboards.inline import get_main_menu_kb, get_cancel_kb, get_confirm_start_kb
from services.santa_algorithm import generate_derangement
from services.pricing import (
    get_event_creation_price, get_participant_add_price,
    deduct_balance, PRICES
)

router = Router()


class EventCreation(StatesGroup):
    waiting_event_name = State()
    waiting_event_type = State()


class ParticipantAdd(StatesGroup):
    waiting_full_name = State()
    waiting_username  = State()


# ─────────────────────────────────────────────────────────────────────────────
# TADBIR YARATISH
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "create_event")
async def cb_create_event(callback: CallbackQuery, state: FSMContext):
    await state.set_state(EventCreation.waiting_event_name)
    await callback.message.edit_text(
        "🎄 <b>Yangi tadbir yaratish</b>\n\n"
        "Tadbir nomini kiriting:\n"
        "<i>Masalan: Sinfdoshlar Yangi Yili 2025</i>",
        reply_markup=get_cancel_kb(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(EventCreation.waiting_event_name)
async def process_event_name(message: Message, state: FSMContext):
    name = message.text.strip() if message.text else ""
    if len(name) < 3:
        await message.answer("❌ Kamida 3 ta belgi kiriting!", reply_markup=get_cancel_kb())
        return
    if len(name) > 256:
        await message.answer("❌ 256 belgidan oshmasin!", reply_markup=get_cancel_kb())
        return

    await state.update_data(event_name=name)
    await state.set_state(EventCreation.waiting_event_type)

    b = InlineKeyboardBuilder()
    b.button(
        text=f"📌 Oddiy  —  {PRICES['event_create_regular']:,.0f} so'm",
        callback_data="type_regular"
    )
    b.button(
        text=f"👑 VIP  —  {PRICES['event_create_vip']:,.0f} so'm",
        callback_data="type_vip"
    )
    b.button(text="❌ Bekor qilish", callback_data="main_menu")
    b.adjust(1)

    await message.answer(
        f"✅ Nom: <b>{name}</b>\n\n"
        f"<b>Guruh turini tanlang:</b>\n\n"
        f"📌 <b>Oddiy guruh</b>\n"
        f"  • Yaratish: <b>{PRICES['event_create_regular']:,.0f} so'm</b>\n"
        f"  • Odam qo'shish: <b>{PRICES['participant_add_regular']:,.0f} so'm/kishi</b>\n\n"
        f"👑 <b>VIP guruh</b>\n"
        f"  • Yaratish: <b>{PRICES['event_create_vip']:,.0f} so'm</b>\n"
        f"  • Odam qo'shish: <b>{PRICES['participant_add_vip']:,.0f} so'm/kishi</b>",
        reply_markup=b.as_markup(),
        parse_mode="HTML"
    )


async def _create_event_with_type(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    event_type: EventType
):
    """Tadbir turini tanlagandan keyin: to'lov va yaratish"""
    data = await state.get_data()
    if "event_name" not in data:
        await state.clear()
        await callback.message.edit_text(
            "❌ Xatolik yuz berdi. Qaytadan boshlang.",
            reply_markup=get_main_menu_kb()
        )
        await callback.answer()
        return

    user = await session.get(User, callback.from_user.id)
    price = get_event_creation_price(event_type)

    if user.balance < price:
        b = InlineKeyboardBuilder()
        b.button(text="💳 Balans to'ldirish", callback_data="topup_balance")
        b.button(text="🏠 Asosiy menyu",      callback_data="main_menu")
        b.adjust(1)
        await callback.message.edit_text(
            f"❌ <b>Balansingiz yetarli emas!</b>\n\n"
            f"Kerak: <b>{price:,.0f} so'm</b>\n"
            f"Mavjud: <b>{user.balance:,.0f} so'm</b>\n\n"
            f"Balansni to'ldiring va qayta urinib ko'ring.",
            reply_markup=b.as_markup(),
            parse_mode="HTML"
        )
        await state.clear()
        await callback.answer()
        return

    ok, msg = await deduct_balance(
        session, user, price,
        f"Tadbir yaratish: {data['event_name']} ({event_type.value})"
    )
    if not ok:
        await callback.message.edit_text(msg, reply_markup=get_main_menu_kb(), parse_mode="HTML")
        await state.clear()
        await callback.answer()
        return

    event = Event(
        creator_id=callback.from_user.id,
        event_name=data["event_name"],
        event_type=event_type,
        is_finished=False
    )
    session.add(event)
    await session.flush()
    await state.clear()

    tp_label  = "👑 VIP" if event_type == EventType.VIP else "📌 Oddiy"
    add_price = get_participant_add_price(event_type)

    b = InlineKeyboardBuilder()
    b.button(text="👤 Ishtirokchi qo'shish", callback_data=f"add_participant:{event.id}")
    b.button(text="📋 Ro'yxat",              callback_data=f"list_participants:{event.id}")
    b.button(text="🎲 Qura tashlash",        callback_data=f"start_draw:{event.id}")
    b.button(text="🗑️ O'chirish",           callback_data=f"delete_event:{event.id}")
    b.button(text="🏠 Asosiy menyu",         callback_data="main_menu")
    b.adjust(2, 2, 1)

    await callback.message.edit_text(
        f"✅ <b>'{event.event_name}'</b> tadbiri yaratildi!\n\n"
        f"Tur: {tp_label}\n"
        f"💵 Sarflandi: <b>{price:,.0f} so'm</b>\n"
        f"💰 Qolgan balans: <b>{user.balance:,.0f} so'm</b>\n\n"
        f"ℹ️ Har bir ishtirokchi qo'shish: <b>{add_price:,.0f} so'm</b>",
        reply_markup=b.as_markup(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "type_regular", EventCreation.waiting_event_type)
async def cb_type_regular(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    await _create_event_with_type(callback, state, session, EventType.REGULAR)


@router.callback_query(F.data == "type_vip", EventCreation.waiting_event_type)
async def cb_type_vip(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    await _create_event_with_type(callback, state, session, EventType.VIP)


# ─────────────────────────────────────────────────────────────────────────────
# ISHTIROKCHI QO'SHISH
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("add_participant:"))
async def cb_add_participant(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):
    eid = int(callback.data.split(":")[1])
    event = await session.get(Event, eid)

    if not event or event.creator_id != callback.from_user.id:
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    if event.is_finished:
        await callback.answer("❌ Tadbir yakunlangan!", show_alert=True); return

    user  = await session.get(User, callback.from_user.id)
    price = get_participant_add_price(event.event_type)

    if user.balance < price:
        b = InlineKeyboardBuilder()
        b.button(text="💳 Balans to'ldirish", callback_data="topup_balance")
        b.button(text="🔙 Orqaga",            callback_data=f"show_event:{eid}")
        b.adjust(1)
        await callback.message.edit_text(
            f"❌ <b>Balansingiz yetarli emas!</b>\n\n"
            f"Kerak: <b>{price:,.0f} so'm</b>\n"
            f"Mavjud: <b>{user.balance:,.0f} so'm</b>",
            reply_markup=b.as_markup(), parse_mode="HTML"
        )
        await callback.answer(); return

    await state.set_state(ParticipantAdd.waiting_full_name)
    await state.update_data(event_id=eid, price=price)

    await callback.message.edit_text(
        f"👤 <b>Yangi ishtirokchi qo'shish</b>\n"
        f"📋 Tadbir: <i>{event.event_name}</i>\n"
        f"💵 Narx: <b>{price:,.0f} so'm</b>\n\n"
        f"Ishtirokchining <b>to'liq ism-familiyasini</b> kiriting:",
        reply_markup=get_cancel_kb(), parse_mode="HTML"
    )
    await callback.answer()


@router.message(ParticipantAdd.waiting_full_name)
async def process_participant_name(message: Message, state: FSMContext):
    name = message.text.strip() if message.text else ""
    if len(name) < 2:
        await message.answer("❌ Kamida 2 ta belgi kiriting!", reply_markup=get_cancel_kb())
        return
    if len(name) > 256:
        await message.answer("❌ 256 belgidan oshmasin!", reply_markup=get_cancel_kb())
        return

    await state.update_data(full_name=name)
    await state.set_state(ParticipantAdd.waiting_username)

    await message.answer(
        f"✅ Ism: <b>{name}</b>\n\n"
        f"Endi ushbu ishtirokchining <b>Telegram username</b>ini kiriting:\n"
        f"<i>Masalan: @ali_karimov yoki ali_karimov</i>",
        reply_markup=get_cancel_kb(), parse_mode="HTML"
    )


@router.message(ParticipantAdd.waiting_username)
async def process_participant_username(
    message: Message, state: FSMContext, session: AsyncSession
):
    raw = message.text.strip() if message.text else ""
    username = raw.lstrip("@").lower()

    if not re.match(r"^[a-z0-9_]{5,32}$", username):
        await message.answer(
            "❌ Noto'g'ri format. Username 5–32 belgi, faqat lotin harflari, raqam va _\n"
            "<i>Masalan: @ali_karimov</i>",
            reply_markup=get_cancel_kb(), parse_mode="HTML"
        )
        return

    data = await state.get_data()
    eid: int   = data["event_id"]
    price: float = data["price"]
    full_name: str = data["full_name"]

    # Bir xil username allaqachon ro'yxatdami?
    existing = await session.execute(
        select(Participant).where(
            Participant.event_id == eid,
            Participant.telegram_username == username
        )
    )
    if existing.scalar_one_or_none():
        await message.answer(
            f"⚠️ <b>@{username}</b> bu tadbirda allaqachon ro'yxatda bor!\n"
            f"Boshqa username kiriting:",
            reply_markup=get_cancel_kb(), parse_mode="HTML"
        )
        return

    # Bu username botda ro'yxatdan o'tganmi? (user_id ni topish)
    user_row = await session.execute(
        select(User).where(User.username == username)
    )
    known_user = user_row.scalar_one_or_none()
    telegram_user_id = known_user.user_id if known_user else None

    # Balansingizdan pul yechish
    creator = await session.get(User, message.from_user.id)
    ok, err_msg = await deduct_balance(
        session, creator, price,
        f"Ishtirokchi qo'shish: {full_name} (@{username})"
    )
    if not ok:
        await message.answer(err_msg, reply_markup=get_main_menu_kb(), parse_mode="HTML")
        await state.clear()
        return

    participant = Participant(
        event_id=eid,
        full_name=full_name,
        telegram_username=username,
        telegram_user_id=telegram_user_id
    )
    session.add(participant)
    await session.flush()

    count = await session.scalar(
        select(func.count()).select_from(Participant)
        .where(Participant.event_id == eid)
    )
    await state.clear()

    b = InlineKeyboardBuilder()
    b.button(text="👤 Yana qo'shish", callback_data=f"add_participant:{eid}")
    b.button(text="📋 Ro'yxat",       callback_data=f"list_participants:{eid}")
    b.button(text="🎲 Qura tashlash", callback_data=f"start_draw:{eid}")
    b.button(text="🏠 Asosiy menyu",  callback_data="main_menu")
    b.adjust(2, 2)

    known_note = " ✅" if telegram_user_id else " ⚠️ (botni start qilmagan)"
    await message.answer(
        f"✅ <b>{full_name}</b> (@{username}){known_note} qo'shildi!\n\n"
        f"💵 Sarflandi: <b>{price:,.0f} so'm</b>\n"
        f"💰 Qolgan balans: <b>{creator.balance:,.0f} so'm</b>\n"
        f"👥 Jami ishtirokchilar: <b>{count} ta</b>",
        reply_markup=b.as_markup(), parse_mode="HTML"
    )


# ─────────────────────────────────────────────────────────────────────────────
# TADBIR KO'RISH VA RO'YXAT
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("show_event:"))
async def cb_show_event(callback: CallbackQuery, session: AsyncSession):
    eid = int(callback.data.split(":")[1])
    event = await session.get(Event, eid)
    if not event or event.creator_id != callback.from_user.id:
        await callback.answer("❌ Topilmadi!", show_alert=True); return

    count = await session.scalar(
        select(func.count()).select_from(Participant).where(Participant.event_id == eid)
    )
    tp = "👑 VIP" if event.event_type == EventType.VIP else "📌 Oddiy"
    st = "✅ Yakunlangan" if event.is_finished else "🔄 Faol"

    b = InlineKeyboardBuilder()
    if not event.is_finished:
        b.button(text="👤 Ishtirokchi qo'shish", callback_data=f"add_participant:{eid}")
        b.button(text="📋 Ro'yxat",              callback_data=f"list_participants:{eid}")
        b.button(text="🎲 Qura tashlash",        callback_data=f"start_draw:{eid}")
        b.button(text="🗑️ O'chirish",           callback_data=f"delete_event:{eid}")
        b.adjust(2, 2)
    else:
        b.button(text="📋 Ro'yxat", callback_data=f"list_participants:{eid}")
        b.adjust(1)
    b.button(text="🏠 Asosiy menyu", callback_data="main_menu")

    await callback.message.edit_text(
        f"🎄 <b>{event.event_name}</b>\n\n"
        f"Tur: {tp}\n"
        f"Holat: {st}\n"
        f"👥 Ishtirokchilar: {count} ta\n"
        f"📅 Yaratilgan: {event.created_at.strftime('%d.%m.%Y %H:%M')}",
        reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("list_participants:"))
async def cb_list_participants(callback: CallbackQuery, session: AsyncSession):
    eid = int(callback.data.split(":")[1])
    event = await session.get(Event, eid)
    if not event or event.creator_id != callback.from_user.id:
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    result = await session.execute(
        select(Participant).where(Participant.event_id == eid).order_by(Participant.id)
    )
    participants = result.scalars().all()
    if not participants:
        await callback.answer("⚠️ Hali ishtirokchilar yo'q!", show_alert=True); return

    lines = [f"👥 <b>{event.event_name}</b> — {len(participants)} ta ishtirokchi\n"]
    for i, p in enumerate(participants, 1):
        status = "✅" if p.telegram_user_id else "⚠️"
        lines.append(f"{i}. {p.full_name} — @{p.telegram_username} {status}")

    lines.append("\n✅ = xabar yuboriladi | ⚠️ = botni start qilmagan")

    b = InlineKeyboardBuilder()
    b.button(text="🔙 Orqaga", callback_data=f"show_event:{eid}")
    await callback.message.edit_text(
        "\n".join(lines), reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


# ─────────────────────────────────────────────────────────────────────────────
# QURA TASHLASH — ASOSIY MANTIQ
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("start_draw:"))
async def cb_start_draw(callback: CallbackQuery, session: AsyncSession):
    eid = int(callback.data.split(":")[1])
    event = await session.get(Event, eid)
    if not event or event.creator_id != callback.from_user.id:
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    if event.is_finished:
        await callback.answer("❌ Tadbir allaqachon yakunlangan!", show_alert=True); return

    count = await session.scalar(
        select(func.count()).select_from(Participant).where(Participant.event_id == eid)
    )
    if count < 3:
        await callback.answer(
            f"⚠️ Kamida 3 ta ishtirokchi kerak! Hozir: {count} ta.",
            show_alert=True
        ); return

    # Botni start qilmagan ishtirokchilarni ogohlantirish
    not_started = await session.scalar(
        select(func.count()).select_from(Participant).where(
            Participant.event_id == eid,
            Participant.telegram_user_id.is_(None)
        )
    )

    warning = ""
    if not_started:
        warning = (
            f"\n\n⚠️ <b>{not_started} ta ishtirokchi</b> botni hali "
            f"start qilmagan — ularga xabar yetmaydi!"
        )

    await callback.message.edit_text(
        f"🎲 <b>Qura tashlashni boshlash</b>\n\n"
        f"📋 Tadbir: <b>{event.event_name}</b>\n"
        f"👥 Ishtirokchilar: <b>{count} ta</b>"
        f"{warning}\n\n"
        f"Davom etasizmi?",
        reply_markup=get_confirm_start_kb(eid),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cancel_draw:"))
async def cb_cancel_draw(callback: CallbackQuery):
    eid = int(callback.data.split(":")[1])
    b = InlineKeyboardBuilder()
    b.button(text="🔙 Orqaga", callback_data=f"show_event:{eid}")
    await callback.message.edit_text(
        "❌ Qura tashlash bekor qilindi.", reply_markup=b.as_markup()
    )
    await callback.answer()


@router.callback_query(F.data.startswith("confirm_draw:"))
async def cb_confirm_draw(callback: CallbackQuery, session: AsyncSession, bot: Bot):
    eid = int(callback.data.split(":")[1])
    event = await session.get(Event, eid)
    if not event or event.creator_id != callback.from_user.id:
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    if event.is_finished:
        await callback.answer("❌ Allaqachon yakunlangan!", show_alert=True); return

    result = await session.execute(
        select(Participant).where(Participant.event_id == eid).order_by(Participant.id)
    )
    participants = result.scalars().all()
    if len(participants) < 3:
        await callback.answer("❌ Kamida 3 ta ishtirokchi kerak!", show_alert=True); return

    await callback.message.edit_text("⏳ Qura tashlanyapti, iltimos kuting...")
    await callback.answer()

    # Derangement algoritmi
    try:
        pairs = generate_derangement(participants)
    except ValueError as e:
        b = InlineKeyboardBuilder()
        b.button(text="🔙 Orqaga", callback_data=f"show_event:{eid}")
        await callback.message.edit_text(
            f"❌ <b>Algoritm xatoligi:</b> {e}", reply_markup=b.as_markup(), parse_mode="HTML"
        ); return

    # Juftliklarni DB ga yozish
    for giver, receiver in pairs:
        giver.target_username  = receiver.telegram_username
        giver.target_full_name = receiver.full_name

    event.is_finished = True
    await session.flush()

    # ── Xabar yuborish ────────────────────────────────────────────────────────
    success_list: list[str] = []
    failed_list:  list[str] = []

    for giver, receiver in pairs:
        msg_text = (
            f"🎅 Salom, <b>{giver.full_name}</b>!\n\n"
            f"Siz <b>«{event.event_name}»</b> tadbiri doirasida\n"
            f"👤 <b>{receiver.full_name}</b> (@{receiver.telegram_username}) "
            f"uchun <b>Yashirin Santa</b> bo'ldingiz! 🎄\n\n"
            f"🎁 Unga chiroyli sovg'a tayyorlang — u buni bilmaydi! 🤫"
        )

        sent = False

        # 1-usul: user_id orqali (eng ishonchli)
        if giver.telegram_user_id:
            try:
                await bot.send_message(
                    chat_id=giver.telegram_user_id,
                    text=msg_text,
                    parse_mode="HTML"
                )
                sent = True
            except TelegramForbiddenError:
                pass
            except Exception:
                pass

        # 2-usul: username orqali fallback
        if not sent:
            try:
                await bot.send_message(
                    chat_id=f"@{giver.telegram_username}",
                    text=msg_text,
                    parse_mode="HTML"
                )
                sent = True
            except Exception:
                pass

        # Natijani yozib qo'yamiz
        giver.notification_sent = sent

        if sent:
            success_list.append(f"✅ {giver.full_name}")
        else:
            failed_list.append(f"❌ {giver.full_name} (@{giver.telegram_username})")

        await asyncio.sleep(0.05)

    await session.flush()  # notification_sent ni saqlash

    # ── Hisobot ───────────────────────────────────────────────────────────────
    lines = [
        f"🎉 <b>Qura tashlash yakunlandi!</b>\n",
        f"🎄 Tadbir: <b>{event.event_name}</b>",
        f"👥 Jami: {len(participants)} ta",
        f"✅ Xabar yetdi: {len(success_list)} ta",
        f"❌ Yetmadi: {len(failed_list)} ta",
    ]

    if failed_list:
        lines.append(f"\n⚠️ <b>Quyidagilarga xabar yetmadi</b>")
        lines.append("<i>(botni start qilmaganlar yoki bloklagan):</i>")
        for u in failed_list:
            lines.append(f"  • {u}")

    b = InlineKeyboardBuilder()
    b.button(text="🏠 Asosiy menyu", callback_data="main_menu")
    await callback.message.edit_text(
        "\n".join(lines), reply_markup=b.as_markup(), parse_mode="HTML"
    )


# ─────────────────────────────────────────────────────────────────────────────
# TADBIR O'CHIRISH
# ─────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("delete_event:"))
async def cb_delete_event(callback: CallbackQuery, session: AsyncSession):
    eid = int(callback.data.split(":")[1])
    event = await session.get(Event, eid)
    if not event or event.creator_id != callback.from_user.id:
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return

    b = InlineKeyboardBuilder()
    b.button(text="🗑️ Ha, o'chirish!", callback_data=f"confirm_delete:{eid}")
    b.button(text="❌ Bekor qilish",   callback_data=f"show_event:{eid}")
    b.adjust(1)
    await callback.message.edit_text(
        f"⚠️ <b>'{event.event_name}'</b> tadbirini o'chirasizmi?\n"
        f"Bu amalni qaytarib bo'lmaydi!",
        reply_markup=b.as_markup(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("confirm_delete:"))
async def cb_confirm_delete(callback: CallbackQuery, session: AsyncSession):
    eid = int(callback.data.split(":")[1])
    event = await session.get(Event, eid)
    if not event or event.creator_id != callback.from_user.id:
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True); return
    name = event.event_name
    await session.delete(event)
    await session.flush()
    await callback.message.edit_text(
        f"🗑️ <b>'{name}'</b> o'chirildi.",
        reply_markup=get_main_menu_kb(), parse_mode="HTML"
    )
    await callback.answer()
