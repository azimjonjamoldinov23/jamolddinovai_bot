import html
from datetime import timedelta

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from bot.db import database_sync_to_async
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from academy.models import (
    TelegramUser,
    CoursePlan,
    Lesson,
    Payment,
    CardSettings,
    WalletTransaction,
    CourseChannel,
    BotSetting,
    MediaAsset,
    ReferralSetting,
)
from .keyboards import admin_menu
from .admin_navigation import is_admin, render_panel

router = Router()


class StudentState(StatesGroup):
    search = State()
    add_name = State()
    add_username = State()
    add_telegram_id = State()
    add_phone = State()
    add_balance = State()


class WalletState(StatesGroup):
    search = State()
    amount = State()
    reason = State()


class PlanState(StatesGroup):
    title = State()
    emoji = State()
    dollar = State()
    som = State()
    description = State()
    confirm = State()


class LessonState(StatesGroup):
    module = State()
    title = State()
    description = State()
    video = State()
    order = State()
    plans = State()
    confirm = State()


class CardStateNew(StatesGroup):
    number = State()
    owner = State()


class SettingsState(StatesGroup):
    key = State()
    value = State()


class SettingCardState(StatesGroup):
    number = State()
    owner = State()


class MediaSettingState(StatesGroup):
    key = State()
    file = State()


class ReferralSettingState(StatesGroup):
    percent = State()


class WalletAdminState(StatesGroup):
    search = State()
    amount = State()
    reason = State()


@database_sync_to_async
def get_users_page(page=1, per_page=10, search=""):
    qs = TelegramUser.objects.select_related("active_plan").order_by("-joined_at")
    if search:
        search = search.strip().lstrip("@")
        qs = qs.filter(telegram_id__contains=search) if search.isdigit() else qs.filter(username__icontains=search)
    total = qs.count()
    start = (page - 1) * per_page
    return list(qs[start:start + per_page]), total


@database_sync_to_async
def get_user_by_id(user_id):
    return TelegramUser.objects.select_related("active_plan").filter(id=user_id).first()


@database_sync_to_async
def get_user_by_telegram(telegram_id):
    return TelegramUser.objects.select_related("active_plan").filter(telegram_id=telegram_id).first()


@database_sync_to_async
def get_plans():
    return list(CoursePlan.objects.all().order_by("sort_order", "id"))


@database_sync_to_async
def get_lessons():
    return list(Lesson.objects.select_related("plan").prefetch_related("access_plans").order_by("module", "order"))


@database_sync_to_async
def get_stats():
    today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    week = timezone.now() - timedelta(days=7)
    month = timezone.now() - timedelta(days=30)
    plans = {}
    for title in ("START", "PLUS", "PREMIUM"):
        plans[title] = TelegramUser.objects.filter(active_plan__title__iexact=title).count()
    return {
        "users": TelegramUser.objects.count(),
        "today_users": TelegramUser.objects.filter(joined_at__gte=today).count(),
        "week_users": TelegramUser.objects.filter(joined_at__gte=week).count(),
        "month_users": TelegramUser.objects.filter(joined_at__gte=month).count(),
        "plans": plans,
        "pending": Payment.objects.filter(status="pending").count(),
        "approved": Payment.objects.filter(status="approved").count(),
        "rejected": Payment.objects.filter(status="rejected").count(),
        "today": Payment.objects.filter(status="approved", reviewed_at__gte=today).aggregate(v=Sum("amount"))["v"] or 0,
        "month_total": Payment.objects.filter(status="approved", reviewed_at__gte=month).aggregate(v=Sum("amount"))["v"] or 0,
        "total": Payment.objects.filter(status="approved").aggregate(v=Sum("amount"))["v"] or 0,
    }


@database_sync_to_async
def change_wallet(user_id, amount, reason, kind):
    with transaction.atomic():
        user = TelegramUser.objects.select_for_update().filter(id=user_id).first()
        if not user:
            return None
        if kind == "add":
            user.balance += amount
            action = "deposit"
        else:
            if user.balance < amount:
                return False
            user.balance -= amount
            action = "refund"
        user.save(update_fields=["balance"])
        WalletTransaction.objects.create(
            user=user,
            kind=action,
            amount=amount,
            status="completed",
        )
        return True


@database_sync_to_async
def toggle_plan(plan_id):
    plan = CoursePlan.objects.filter(id=plan_id).first()
    if not plan:
        return None
    plan.is_active = not plan.is_active
    plan.save(update_fields=["is_active"])
    return plan


@database_sync_to_async
def delete_plan(plan_id):
    plan = CoursePlan.objects.filter(id=plan_id).first()
    if not plan:
        return False
    if plan.active_users.exists() or plan.payments.exists():
        return False
    plan.delete()
    return True


@database_sync_to_async
def toggle_user(user_id):
    user = TelegramUser.objects.filter(id=user_id).first()
    if not user:
        return None
    user.is_blocked = not user.is_blocked
    user.save(update_fields=["is_blocked"])
    return user


@database_sync_to_async
def delete_user(user_id):
    user = TelegramUser.objects.filter(id=user_id).first()
    if not user:
        return False
    user.delete()
    return True


@database_sync_to_async
def get_card():
    return CardSettings.objects.order_by("-updated_at").first()


@database_sync_to_async
def save_card(number, owner):
    card = CardSettings.objects.order_by("-updated_at").first()
    if card:
        card.card_number = number
        card.card_owner = owner
        card.save(update_fields=["card_number", "card_owner", "updated_at"])
    else:
        CardSettings.objects.create(card_number=number, card_owner=owner)


@database_sync_to_async
def get_settings():
    return BotSetting.objects.order_by("-updated_at").first()


@database_sync_to_async
def save_setting(key, value):
    setting = BotSetting.objects.order_by("-updated_at").first()
    if not setting:
        setting = BotSetting.objects.create()
    setattr(setting, key, value)
    setting.save(update_fields=[key, "updated_at"])


@database_sync_to_async
def save_media_asset(key, file_id):
    asset = MediaAsset.objects.filter(key=key).first()
    if not asset:
        return False
    asset.telegram_file_id = file_id
    asset.is_active = True
    asset.save(update_fields=["telegram_file_id", "is_active", "updated_at"])
    return True


@database_sync_to_async
def save_referral_percent(percent):
    setting = ReferralSetting.objects.order_by("-updated_at").first()
    if setting:
        setting.percent = percent
        setting.save(update_fields=["percent", "updated_at"])
    else:
        ReferralSetting.objects.create(percent=percent)


@database_sync_to_async
def create_course_plan(title, price, description):
    return CoursePlan.objects.create(
        title=title,
        price=price,
        description=description,
        is_active=True,
        sort_order=CoursePlan.objects.count() + 1,
    )


def nav_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_courses"),
         InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home")],
    ])


@router.callback_query(F.data == "admin_home")
async def admin_home(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await render_panel(
        callback,
        "👑 <b>JAMOLDDINOV.AI</b>\n━━━━━━━━━━━━━━━━\n⚙️ <b>Boshqaruv paneli</b>",
        admin_menu(),
        "main_menu",
    )
    await callback.answer()


@router.callback_query(F.data == "admin_courses")
async def courses_menu(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Tariflar ro'yxati", callback_data="course_list"),
         InlineKeyboardButton(text="➕ Tarif qo'shish", callback_data="course_add")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_home"),
         InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home")],
    ])
    await render_panel(callback, "🎓 <b>TARIFLAR</b>\n━━━━━━━━━━━━━━━━\nTarif boshqaruvi:", keyboard, "courses_menu")
    await callback.answer()


@router.callback_query(F.data == "course_list")
async def course_list(callback: CallbackQuery):
    plans = await get_plans()
    rows = []
    text_lines = ["🎓 <b>TARIFLAR</b>\n"]
    for plan in plans:
        status = "🟢" if plan.is_active else "🔴"
        text_lines.append(f"{status} <b>{html.escape(plan.title)}</b> — {plan.price:,} so'm".replace(",", " "))
        rows.append([
            InlineKeyboardButton(text=f"✏️ {plan.title}", callback_data=f"course_edit:{plan.id}"),
            InlineKeyboardButton(
                text="🟢 Faollashtirish" if not plan.is_active else "🔴 Faolsizlantirish",
                callback_data=f"course_toggle:{plan.id}",
            ),
        ])
    rows.append([InlineKeyboardButton(text="➕ Tarif qo'shish", callback_data="course_add")])
    rows.append([
        InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_courses"),
        InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home"),
    ])
    await render_panel(callback, "\n".join(text_lines), InlineKeyboardMarkup(inline_keyboard=rows), "courses_menu")
    await callback.answer()


@router.callback_query(F.data.startswith("course_toggle:"))
async def course_toggle(callback: CallbackQuery):
    plan_id = int(callback.data.split(":", 1)[1])
    plan = await toggle_plan(plan_id)
    if not plan:
        await callback.answer("Tarif topilmadi.", show_alert=True)
        return
    await callback.answer(
        f"{plan.title} {'faollashtirildi' if plan.is_active else 'faolsizlantirildi'}.",
        show_alert=True,
    )
    await course_list(callback)


@router.callback_query(F.data.startswith("course_edit:"))
async def course_edit(callback: CallbackQuery, state: FSMContext):
    plan_id = int(callback.data.split(":", 1)[1])
    plan = next((item for item in await get_plans() if item.id == plan_id), None)
    if not plan:
        await callback.answer("Tarif topilmadi.", show_alert=True)
        return
    await state.clear()
    await state.set_state(PlanState.som)
    await state.update_data(plan_id=plan_id)
    await render_panel(
        callback,
        f"✏️ <b>{html.escape(plan.title)} tarifini tahrirlash</b>\n\n"
        f"Hozirgi narx: <b>{plan.price:,} so'm</b>\n\nYangi so'm narxini yuboring:",
        nav_keyboard(),
        "courses_menu",
    )
    await callback.answer()


@router.message(PlanState.som)
async def plan_som(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    if "plan_id" in data:
        try:
            price = int((message.text or "").replace(" ", "").replace(",", "").strip())
        except ValueError:
            await message.answer("Narx faqat raqam bo'lishi kerak.")
            return
        plan = await database_sync_to_async(CoursePlan.objects.filter(id=data["plan_id"]).first)()
        if plan:
            plan.price = price
            plan.save(update_fields=["price"])
            await message.answer(f"✅ Tarif narxi {price:,} so'mga o'zgartirildi.")
        await state.clear()
        return
    try:
        price = int((message.text or "").replace(" ", "").replace(",", "").strip())
    except ValueError:
        await message.answer("Narx faqat raqam bo'lishi kerak.")
        return
    await state.update_data(som=price)
    await state.set_state(PlanState.description)
    await message.answer("Tarif tavsifini yuboring:")


@router.callback_query(F.data == "course_add")
async def course_add(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(PlanState.title)
    await render_panel(callback, "➕ <b>Yangi tarif</b>\n\n1/3. Tarif nomini yuboring:", nav_keyboard(), "courses_menu")
    await callback.answer()


@router.message(PlanState.title)
async def plan_title(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    title = (message.text or "").strip()
    if not title:
        await message.answer("Tarif nomi bo‘sh bo‘lmasin.")
        return
    await state.update_data(title=title)
    await state.set_state(PlanState.som)
    await message.answer("2/3. So'm narxini yuboring:")


@router.message(PlanState.description)
async def plan_description(message: Message, state: FSMContext):
    await state.update_data(description=(message.text or "").strip())
    data = await state.get_data()
    await state.set_state(PlanState.confirm)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Saqlash", callback_data="course_save"),
         InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_courses")],
    ])
    await message.answer(
        f"💾 <b>Saqlash tasdiqi</b>\n\n"
        f"<b>{html.escape(data['title'])}</b>\n"
        f"Narx: {data['som']:,} so'm\n\n"
        f"{html.escape(data['description'])}",
        parse_mode="HTML",
        reply_markup=keyboard,
    )


@router.callback_query(F.data == "course_save")
async def course_save(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q.", show_alert=True)
        return
    data = await state.get_data()
    if not all(data.get(key) for key in ("title", "som", "description")):
        await callback.answer("Ma'lumotlar to'liq emas.", show_alert=True)
        return
    plan = await create_course_plan(
        data["title"],
        int(data["som"]),
        data["description"],
    )
    await state.clear()
    await render_panel(
        callback,
        f"✅ <b>{html.escape(plan.title)}</b> tarifi saqlandi.",
        nav_keyboard(),
        "courses_menu",
    )
    await callback.answer()


@router.callback_query(F.data == "admin_students")
async def students_menu(callback: CallbackQuery):
    users, total = await get_users_page(page=1)
    rows = []
    text = [f"👥 <b>O‘QUVCHILAR</b> — {total} ta\n"]
    for user in users:
        plan = user.active_plan.title if user.active_plan else "Yo‘q"
        username = f"@{user.username}" if user.username else "yo‘q"
        text.append(
            f"• {html.escape(user.full_name or 'Nomsiz')} | {username}\n"
            f"ID: <code>{user.telegram_id}</code> | {html.escape(plan)}"
        )
        rows.append([
            InlineKeyboardButton(text=f"✏️ {user.full_name or user.telegram_id}", callback_data=f"student_edit:{user.id}")
        ])
    rows.append([
        InlineKeyboardButton(text="🔍 Qidirish", callback_data="student_search"),
        InlineKeyboardButton(text="➕ Qo‘lda qo‘shish", callback_data="student_add"),
    ])
    rows.append([
        InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_home"),
        InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home"),
    ])
    await render_panel(callback, "\n".join(text), InlineKeyboardMarkup(inline_keyboard=rows), "students_menu")
    await callback.answer()


@router.callback_query(F.data.startswith("student_edit:"))
async def student_edit(callback: CallbackQuery):
    user_id = int(callback.data.split(":", 1)[1])
    user = await get_user_by_id(user_id)
    if not user:
        await callback.answer("O‘quvchi topilmadi.", show_alert=True)
        return
    plan = user.active_plan.title if user.active_plan else "Yo‘q"
    status = "🔴 Faol emas" if user.is_blocked else "🟢 Faol"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎓 Tarifni almashtirish", callback_data=f"student_plan:{user.id}")],
        [InlineKeyboardButton(text="🔒 Kursdan chiqarish" if not user.is_blocked else "🔓 Kursga kirish", callback_data=f"student_toggle:{user.id}")],
        [InlineKeyboardButton(text="🗑 O‘chirish", callback_data=f"student_delete:{user.id}")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_students"),
         InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home")],
    ])
    await render_panel(
        callback,
        f"👤 <b>O‘QUVCHI</b>\n\n"
        f"Ism: {html.escape(user.full_name or 'Nomsiz')}\n"
        f"Username: @{html.escape(user.username or 'yo‘q')}\n"
        f"Telefon: {html.escape(user.phone or 'Kiritilmagan')}\n"
        f"ID: <code>{user.telegram_id}</code>\n"
        f"Tarif: <b>{html.escape(plan)}</b>\n"
        f"Hamyon: <b>{user.balance:,} so'm</b>\n"
        f"Holat: {status}",
        keyboard,
        "students_menu",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("student_toggle:"))
async def student_toggle(callback: CallbackQuery):
    user_id = int(callback.data.split(":", 1)[1])
    user = await toggle_user(user_id)
    if not user:
        await callback.answer("O‘quvchi topilmadi.", show_alert=True)
        return
    await callback.answer("Kurs kirish holati o‘zgartirildi.", show_alert=True)
    await student_edit(callback)


@router.callback_query(F.data.startswith("student_delete:"))
async def student_delete(callback: CallbackQuery):
    user_id = int(callback.data.split(":", 1)[1])
    deleted = await delete_user(user_id)
    await callback.answer("O‘quvchi o‘chirildi." if deleted else "O‘quvchi topilmadi.", show_alert=True)
    if deleted:
        await students_menu(callback)


@router.callback_query(F.data == "student_search")
async def student_search(callback: CallbackQuery, state: FSMContext):
    await state.set_state(StudentState.search)
    await render_panel(callback, "🔍 <b>O‘quvchini qidirish</b>\n\nTelegram ID yoki username yuboring:", nav_keyboard(), "students_menu")
    await callback.answer()


@router.message(StudentState.search)
async def student_search_result(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    users, total = await get_users_page(search=message.text or "")
    await state.clear()
    if not users:
        await message.answer("O‘quvchi topilmadi.")
        return
    lines = [f"🔍 <b>Qidiruv natijasi:</b> {total}\n"]
    for user in users:
        plan = user.active_plan.title if user.active_plan else "Yo‘q"
        lines.append(f"• {html.escape(user.full_name or 'Nomsiz')} | <code>{user.telegram_id}</code> | {html.escape(plan)}")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.callback_query(F.data == "admin_wallet")
async def wallet_menu(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Balans qo‘shish", callback_data="wallet_add"),
         InlineKeyboardButton(text="➖ Balansdan ayirish", callback_data="wallet_reduce")],
        [InlineKeyboardButton(text="📜 Tranzaksiyalar", callback_data="wallet_history")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_home"),
         InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home")],
    ])
    await render_panel(callback, "💰 <b>HAMYON BOSHQARUVI</b>\n━━━━━━━━━━━━━━━━", keyboard, "wallet_menu")
    await callback.answer()


@router.callback_query(F.data == "wallet_history")
async def wallet_history(callback: CallbackQuery):
    items = await database_sync_to_async(list)(
        WalletTransaction.objects.select_related("user").order_by("-created_at")[:30]
    )
    text = ["📜 <b>Tranzaksiyalar</b>\n"]
    for item in items:
        text.append(
            f"#{item.id} · {item.kind} · {item.amount:,} so'm · "
            f"{item.status} · <code>{item.user.telegram_id}</code>"
        )
    await render_panel(
        callback,
        "\n".join(text) if items else "📜 Tranzaksiyalar yo‘q.",
        InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_wallet"),
            InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home"),
        ]]),
        "wallet_menu",
    )
    await callback.answer()


@router.callback_query(F.data == "wallet_add")
async def wallet_adjust_start(callback: CallbackQuery, state: FSMContext):
    action = "add"
    await state.clear()
    await state.set_state(WalletAdminState.search)
    await state.update_data(action=action)
    await render_panel(
        callback,
        "💰 <b>HAMYON</b>\n\nO‘quvchi Telegram ID yoki username yuboring:",
        nav_keyboard(),
        "wallet_menu",
    )
    await callback.answer()


@router.callback_query(F.data == "wallet_reduce")
async def wallet_adjust_reduce(callback: CallbackQuery, state: FSMContext):
    action = "reduce"
    await state.clear()
    await state.set_state(WalletAdminState.search)
    await state.update_data(action=action)
    await render_panel(
        callback,
        "💰 <b>HAMYON</b>\n\nO‘quvchi Telegram ID yoki username yuboring:",
        nav_keyboard(),
        "wallet_menu",
    )
    await callback.answer()


@router.message(WalletAdminState.search)
async def wallet_adjust_search(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    text = (message.text or "").strip().lstrip("@")
    user = await get_user_by_telegram(int(text)) if text.isdigit() else await database_sync_to_async(
        TelegramUser.objects.filter(username__iexact=text).first
    )()
    if not user:
        await message.answer("O‘quvchi topilmadi.")
        return
    await state.update_data(user_id=user.id)
    await state.set_state(WalletAdminState.amount)
    await message.answer(
        f"O‘quvchi: {html.escape(user.full_name or str(user.telegram_id))}\n"
        f"Hozirgi balans: {user.balance:,} so'm\n\nSummani kiriting:"
    )


@router.message(WalletAdminState.amount)
async def wallet_adjust_amount(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    try:
        amount = int((message.text or "").replace(" ", "").replace(",", "").strip())
    except ValueError:
        await message.answer("Summa faqat raqam bo‘lishi kerak.")
        return
    if amount <= 0:
        await message.answer("Summa 0 dan katta bo‘lishi kerak.")
        return
    await state.update_data(amount=amount)
    await state.set_state(WalletAdminState.reason)
    await message.answer("O‘zgarish sababini yozing:")


@router.message(WalletAdminState.reason)
async def wallet_adjust_reason(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    action = data["action"]
    result = await change_wallet(data["user_id"], int(data["amount"]), message.text or "", action)
    await state.clear()
    if result is False:
        await message.answer("Balansda yetarli mablag‘ yo‘q.")
        return
    if not result:
        await message.answer("O‘quvchi topilmadi.")
        return
    await message.answer(
        "✅ Balans o‘zgardi."
        if action == "add"
        else "✅ Balansdan mablag‘ ayirildi."
    )


@router.callback_query(F.data == "admin_stats")
async def stats_menu(callback: CallbackQuery):
    stats = await get_stats()
    text = (
        "📊 <b>STATISTIKA</b>\n━━━━━━━━━━━━━━━━\n"
        f"👥 Jami o‘quvchilar: <b>{stats['users']}</b>\n"
        f"Bugun: <b>{stats['today_users']}</b> | 7 kun: <b>{stats['week_users']}</b> | "
        f"30 kun: <b>{stats['month_users']}</b>\n\n"
        f"🥉 START: <b>{stats['plans']['START']}</b>\n"
        f"🥈 PLUS: <b>{stats['plans']['PLUS']}</b>\n"
        f"👑 PREMIUM: <b>{stats['plans']['PREMIUM']}</b>\n\n"
        f"⏳ Kutilmoqda: <b>{stats['pending']}</b>\n"
        f"✅ Tasdiqlangan: <b>{stats['approved']}</b>\n"
        f"❌ Rad etilgan: <b>{stats['rejected']}</b>\n\n"
        f"Bugungi tushum: <b>{stats['today']:,} so'm</b>\n"
        f"Oylik tushum: <b>{stats['month_total']:,} so'm</b>\n"
        f"Umumiy tushum: <b>{stats['total']:,} so'm</b>"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_home"),
        InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home"),
    ]])
    await render_panel(callback, text, keyboard, "statistics_menu")
    await callback.answer()


@router.callback_query(F.data == "admin_settings")
async def settings_menu(callback: CallbackQuery):
    setting = await get_settings()
    card = await get_card()
    text = (
        "⚙️ <b>BOT SOZLAMALARI</b>\n━━━━━━━━━━━━━━━━\n"
        f"Kurs: {html.escape(setting.course_name if setting else 'JAMOLDDINOV.AI')}\n"
        f"Karta: <code>{html.escape(card.card_number if card else 'Sozlanmagan')}</code>\n"
        f"Karta egasi: {html.escape(card.card_owner if card else 'Sozlanmagan')}"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Kartani o'zgartirish", callback_data="setting_card")],
        [InlineKeyboardButton(text="🖼 Rasmlar", callback_data="setting_media"),
         InlineKeyboardButton(text="🎁 Referal foizi", callback_data="setting_referral")],
        [InlineKeyboardButton(text="📝 Kurs nomi", callback_data="setting_course_name"),
         InlineKeyboardButton(text="📝 Kurs tavsifi", callback_data="setting_course_description")],
        [InlineKeyboardButton(text="👋 Xush kelibsiz", callback_data="setting_welcome_text"),
         InlineKeyboardButton(text="📞 Yordam matni", callback_data="setting_help_text")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_home"),
         InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home")],
    ])
    await render_panel(callback, text, keyboard, "settings_menu")
    await callback.answer()


@router.callback_query(F.data.startswith("setting_"))
async def setting_value(callback: CallbackQuery, state: FSMContext):
    key = callback.data.replace("setting_", "", 1)
    if key == "card":
        await state.set_state(SettingCardState.number)
        await render_panel(callback, "💳 Yangi karta raqamini yuboring:", nav_keyboard(), "settings_menu")
        await callback.answer()
        return
    if key == "referral":
        await state.set_state(ReferralSettingState.percent)
        await render_panel(callback, "🎁 Referal foizini raqam bilan yuboring (masalan: 10):", nav_keyboard(), "settings_menu")
        await callback.answer()
        return
    if key == "media":
        rows = [
            [InlineKeyboardButton(text="🏠 Asosiy rasm", callback_data="media:set:main"),
             InlineKeyboardButton(text="🎓 Kurs rasmi", callback_data="media:set:course")],
            [InlineKeyboardButton(text="🥉 START", callback_data="media:set:start"),
             InlineKeyboardButton(text="🥈 PLUS", callback_data="media:set:plus")],
            [InlineKeyboardButton(text="👑 PREMIUM", callback_data="media:set:premium"),
             InlineKeyboardButton(text="🎬 Video buyurtma", callback_data="media:set:video")],
            [InlineKeyboardButton(text="📣 Reklama", callback_data="media:set:ads"),
             InlineKeyboardButton(text="📚 Darslar", callback_data="media:set:lessons")],
            [InlineKeyboardButton(text="👑 Admin panel", callback_data="media:set:admin")],
        ]
        rows.append([
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="admin_settings"),
            InlineKeyboardButton(text="🏠 Asosiy panel", callback_data="admin_home"),
        ])
        await render_panel(
            callback,
            "🖼 <b>RASMLAR</b>\nJAMOLDDINOV.AI bo‘limiga mos rasm yuklang:",
            InlineKeyboardMarkup(inline_keyboard=rows),
            "settings_menu",
        )
        await callback.answer()
        return
    await state.set_state(SettingsState.value)
    await state.update_data(key=key)
    await render_panel(callback, "✏️ Yangi qiymatni yuboring:", nav_keyboard(), "settings_menu")
    await callback.answer()


@router.message(SettingsState.value)
async def setting_save_value(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    await save_setting(data["key"], message.text or "")
    await state.clear()
    await message.answer("✅ Sozlama saqlandi.")


@router.message(ReferralSettingState.percent)
async def setting_referral_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    try:
        percent = int((message.text or "").strip())
    except ValueError:
        await message.answer("Foiz faqat raqam bo‘lishi kerak.")
        return
    if percent < 0 or percent > 100:
        await message.answer("Foiz 0 dan 100 gacha bo‘lishi kerak.")
        return
    await save_referral_percent(percent)
    await state.clear()
    await message.answer(f"✅ Referal foizi {percent}% qilib saqlandi.")


@router.callback_query(F.data.startswith("media:set:"))
async def media_asset_select(callback: CallbackQuery, state: FSMContext):
    key = callback.data.rsplit(":", 1)[1]
    await state.set_state(MediaSettingState.file)
    await state.update_data(media_key=key)
    await render_panel(
        callback,
        "🖼 <b>Rasm yuklash</b>\n\nTelegram rasmni yuboring:",
        nav_keyboard(),
        "settings_menu",
    )
    await callback.answer()


@router.message(MediaSettingState.file, F.photo)
async def media_asset_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    saved = await save_media_asset(data["media_key"], message.photo[-1].file_id)
    await state.clear()
    await message.answer("✅ Rasm saqlandi." if saved else "Rasm bo‘limi topilmadi.")


@router.message(SettingCardState.number)
async def setting_card_number(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    await state.update_data(number=(message.text or "").strip())
    await state.set_state(SettingCardState.owner)
    await message.answer("Karta egasini yuboring:")


@router.message(SettingCardState.owner)
async def setting_card_owner(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    if not data.get("number"):
        await state.clear()
        await message.answer("Karta raqami topilmadi.")
        return
    await save_card(data["number"], message.text or "")
    await state.clear()
    await message.answer("✅ Karta sozlamalari saqlandi.")
