import html
import logging
import os
import re
from datetime import timedelta
from pathlib import Path

from aiogram import Router, F
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    FSInputFile,
)
from bot.db import database_sync_to_async
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from academy.models import (
    TelegramUser,
    CoursePlan,
    CoursePreview,
    Lesson,
    Payment,
    CardSettings,
    WalletTransaction,
    CourseChannel,
    PremiumRequest,
    BotSetting,
    ReferralSetting,
    ReferralEarning,
    VideoOrder,
    AdOrder,
    SupportMessage,
    MediaAsset,
)
from .keyboards import (
    main_menu,
    course_menu,
    plans_menu,
    plan_payment_menu,
    admin_menu,
    admin_payment_menu,
    plan_detail_menu,
)

router = Router()
logger = logging.getLogger(__name__)
USER_MENU_MESSAGES = {}


class ReceiptState(StatesGroup):
    waiting_receipt = State()


class BroadcastState(StatesGroup):
    waiting_content = State()
    waiting_confirm = State()


class CardState(StatesGroup):
    waiting_number = State()
    waiting_owner = State()


class PremiumState(StatesGroup):
    waiting_request = State()


class HelpState(StatesGroup):
    waiting_message = State()


class WalletTopupState(StatesGroup):
    waiting_amount = State()
    waiting_receipt = State()


class VideoOrderState(StatesGroup):
    waiting_duration = State()
    waiting_receipt = State()
    waiting_brief = State()


class AdOrderState(StatesGroup):
    waiting_package = State()
    waiting_receipt = State()
    waiting_details = State()


class SupportReplyState(StatesGroup):
    waiting_message = State()


class VideoDeliveryState(StatesGroup):
    waiting_video = State()


class ChannelSetupState(StatesGroup):
    waiting_channel_post = State()


def course_invite_url(plan_title):
    key = f"COURSE_CHANNEL_{plan_title.strip().upper()}_URL"
    return os.getenv(key, "").strip()


def configured_admin_ids():
    raw = os.getenv("ADMIN_ID", "").strip() or os.getenv("ADMIN_IDS", "").strip()
    ids = []
    for value in raw.split(","):
        try:
            item = int(value.strip())
        except ValueError:
            continue
        if item not in ids:
            ids.append(item)
    return ids


def tariff_detail_text(plan):
    title = plan.title.upper()
    if title == "START":
        return (
            "🥉 <b>START · BOSHLANG‘ICH TARIF</b>\n━━━━━━━━━━━━━━━━\n\n"
            "🎯 AI video yaratishni noldan o‘rganishni boshlang!\n\n"
            "Ushbu tarif sun'iy intellekt yordamida video yaratishni o'rganmoqchi "
            "bo'lgan boshlovchilar uchun mo'ljallangan.\n\n"
            "<b>📚 Tarif tarkibi:</b>\n"
            "✅ AI video yaratish asoslari\n"
            "✅ Video uchun kreativ g‘oya topish\n"
            "✅ Professional prompt yozish\n"
            "✅ Gemini va Google Flow bilan ishlash asoslari\n"
            "✅ Premium rasm yaratish\n"
            "✅ Oddiy AI video generatsiya\n"
            "✅ Generatsiyadagi xatolarni tuzatish\n"
            "✅ Tayyor videoni montaj qilish\n\n"
            "<b>📖 O‘quv dasturi:</b>\n"
            "1-MODUL. ASOSLAR\n"
            "• 1.1 AI video nima?\n"
            "• 1.3 Gemini va Flow: umumiy tushuncha\n"
            "• 1.4 AI Pro obunasi\n\n"
            "2-MODUL. G‘OYADAN SSENARIYGACHA\n"
            "• 2.1 G‘oya topish\n"
            "• 2.2 Ssenariy yozish\n"
            "• 2.4 Ssenariydan professional prompt\n\n"
            "3-MODUL. PREMIUM RASM\n"
            "• 3.1 Premium rasm yaratish\n\n"
            "4-MODUL. VIDEO GENERATSIYA\n"
            "• 4.1 Oddiy video generatsiya\n"
            "• 4.3 Xatolarni tuzatish\n\n"
            "5-MODUL. YAKUNLASH\n"
            "• 5.1 Montaj\n\n"
            "🎬 <b>Ta'lim formati:</b> Mustaqil video darsliklar.\n"
            f"💰 <b>Narxi:</b> ~~$25~~ <b>{plan.price:,} so‘m</b>"
        )
    if title == "PLUS":
        return (
            "🥈 <b>PLUS · KENGAYTIRILGAN TARIF</b>\n━━━━━━━━━━━━━━━━\n\n"
            "🚀 AI video yaratish bo‘yicha bilimlaringizni yangi bosqichga olib chiqing!\n\n"
            "START tarifidagi barcha darslar va qo‘shimcha professional mavzular ushbu tarifga kiritilgan.\n\n"
            "<b>📚 Tarif imkoniyatlari:</b>\n"
            "✅ START tarifidagi barcha darslar\n"
            "✅ Pixar 3D trend videolar yaratish\n"
            "✅ AI kreditlarini tejash\n"
            "✅ Kino tili va professional kamera yondashuvi\n"
            "✅ Personajni bir xil saqlash\n"
            "✅ Uzunroq videolar yaratish\n"
            "✅ Serial videolar tayyorlash\n"
            "✅ Professional montaj\n"
            "✅ Videolarni joylash va algoritmni tushunish\n"
            "✅ AI video orqali daromad topish\n"
            "✅ Yakuniy amaliy loyiha\n\n"
            "<b>📖 To‘liq o‘quv dasturi:</b>\n"
            "0-MODUL. KIRISH — 0.1 Kurs qanday o'tadi\n"
            "1-MODUL. ASOSLAR — 1.1 AI video nima, 1.2 Pixar 3D trendi, "
            "1.3 Gemini va Flow, 1.4 AI Pro obunasi, 1.5 Kreditni tejash\n"
            "2-MODUL. G‘OYADAN SSENARIYGACHA — 2.1 G‘oya topish, 2.2 Ssenariy, "
            "2.3 Kino tili, 2.4 Professional prompt\n"
            "3-MODUL. PREMIUM RASM — 3.1 Premium rasm, 3.2 Personajni bir xil saqlash\n"
            "4-MODUL. VIDEO GENERATSIYA — 4.1 Oddiy video, 4.2 Uzunroq videolar, "
            "4.3 Xatolarni tuzatish, 4.4 Serial videolar\n"
            "5-MODUL. YAKUNLASH VA PUL TOPISH — 5.1 Montaj, 5.2 Joylash va algoritm, "
            "5.3 AI video bilan pul topish, 5.4 Yakuniy loyiha\n\n"
            "🎬 <b>Ta'lim formati:</b> To‘liq video darsliklar.\n"
            f"💰 <b>Narxi:</b> ~~$50~~ <b>{plan.price:,} so‘m</b>"
        )
    return (
        "👑 <b>PREMIUM · INDIVIDUAL TA'LIM</b>\n━━━━━━━━━━━━━━━━\n\n"
        "🌟 Professional AI video yaratishni individual ta’lim va qo‘shimcha yordam bilan o‘rganing!\n\n"
        "<b>📚 Tarif imkoniyatlari:</b>\n"
        "✅ START va PLUS tarifidagi barcha darsliklar\n"
        "✅ Shaxsiy Telegram orqali ta’lim\n"
        "✅ Individual onlayn darslar\n"
        "✅ Tushunilmagan mavzularni individual tushuntirish\n"
        "✅ Qo‘shimcha professional maslahatlar\n"
        "✅ Belgilangan vaqtlarda guruhli jonli savol-javob\n"
        "✅ Professional promptlar to‘plami\n"
        "✅ Instagram profilini tahlil qilish va maslahatlar\n\n"
        "<b>🎓 PREMIUM uchun maxsus xizmatlar:</b>\n"
        "1. Individual yordam\n"
        "2. Individual onlayn darslar\n"
        "3. Guruhli jonli savol-javob\n"
        "4. Professional promptlar\n"
        "5. Instagram profil tahlili\n\n"
        "🎬 <b>Ta'lim formati:</b> Video darsliklar + individual ta'lim.\n"
        f"💰 <b>Narxi:</b> ~~$75~~ <b>{plan.price:,} so‘m</b>"
    )


def is_admin(user_id):
    return user_id in configured_admin_ids()


@database_sync_to_async
def save_user(tg):
    user, _ = TelegramUser.objects.update_or_create(
        telegram_id=tg.id,
        defaults={"username": tg.username or "", "full_name": tg.full_name or ""},
    )
    if not user.referral_code:
        user.referral_code = f"jai{tg.id}"
        user.save(update_fields=["referral_code"])


@database_sync_to_async
def get_user(telegram_id):
    return TelegramUser.objects.select_related("active_plan").filter(
        telegram_id=telegram_id
    ).first()


@database_sync_to_async
def get_plans():
    return list(CoursePlan.objects.filter(is_active=True).order_by("sort_order", "id"))


@database_sync_to_async
def get_plan(plan_id):
    return CoursePlan.objects.filter(id=plan_id, is_active=True).first()


@database_sync_to_async
def get_card():
    return CardSettings.objects.order_by("-updated_at").first()


@database_sync_to_async
def get_media_asset(key):
    asset = MediaAsset.objects.filter(key=key, is_active=True).first()
    return asset.telegram_file_id if asset and asset.telegram_file_id else None


@database_sync_to_async
def create_video_order(telegram_id, duration_label, seconds, price, receipt_file_id, receipt_type):
    user = TelegramUser.objects.filter(telegram_id=telegram_id).first()
    if not user:
        return None
    return VideoOrder.objects.create(
        user=user,
        duration_label=duration_label,
        seconds=seconds,
        price=price,
        receipt_file_id=receipt_file_id,
        receipt_type=receipt_type,
    )


@database_sync_to_async
def create_ad_order(telegram_id, package_name, price, details, receipt_file_id, receipt_type):
    user = TelegramUser.objects.filter(telegram_id=telegram_id).first()
    if not user:
        return None
    return AdOrder.objects.create(
        user=user,
        package_name=package_name,
        price=price,
        details=details,
        receipt_file_id=receipt_file_id,
        receipt_type=receipt_type,
    )


@database_sync_to_async
def update_ad_details(order_id, details):
    order = AdOrder.objects.filter(id=order_id).first()
    if not order:
        return False
    order.details = details
    order.save(update_fields=["details", "updated_at"])
    return True


@database_sync_to_async
def update_video_brief(order_id, brief):
    order = VideoOrder.objects.filter(id=order_id).first()
    if not order:
        return False
    order.brief = brief
    order.save(update_fields=["brief", "updated_at"])
    return True


@database_sync_to_async
def save_support_message(telegram_id, direction, message_type, text="", file_id=""):
    user = TelegramUser.objects.filter(telegram_id=telegram_id).first()
    if not user:
        return None
    return SupportMessage.objects.create(
        user=user,
        direction=direction,
        message_type=message_type,
        text=text,
        file_id=file_id,
    )


@database_sync_to_async
def get_referral_info(telegram_id):
    user = TelegramUser.objects.filter(telegram_id=telegram_id).first()
    if not user:
        return None
    if not user.referral_code:
        user.referral_code = f"jai{user.telegram_id}"
        user.save(update_fields=["referral_code"])
    referrals = TelegramUser.objects.filter(referred_by=user).count()
    earnings = ReferralEarning.objects.filter(referrer=user).aggregate(
        total=Sum("amount")
    )["total"] or 0
    purchases = ReferralEarning.objects.filter(referrer=user).count()
    return {
        "code": user.referral_code,
        "referrals": referrals,
        "earnings": earnings,
        "purchases": purchases,
    }


@database_sync_to_async
def get_previews():
    return list(
        CoursePreview.objects.filter(is_active=True)
        .exclude(telegram_file_id="")
        .order_by("sort_order", "id")
    )


@database_sync_to_async
def create_payment(telegram_id, plan_id, file_id, receipt_type):
    user = TelegramUser.objects.filter(telegram_id=telegram_id).first()
    plan = CoursePlan.objects.filter(id=plan_id, is_active=True).first()
    if not user or not plan:
        return None
    return Payment.objects.create(
        user=user,
        plan=plan,
        amount=plan.price,
        receipt_file_id=file_id,
        receipt_type=receipt_type,
        status="pending",
    )


@database_sync_to_async
def create_wallet_deposit(telegram_id, amount, file_id):
    user = TelegramUser.objects.filter(telegram_id=telegram_id).first()
    if not user:
        return None
    return WalletTransaction.objects.create(
        user=user,
        kind="deposit",
        amount=amount,
        status="pending",
        receipt_file_id=file_id,
    )


@database_sync_to_async
def wallet_buy(telegram_id, plan_id):
    with transaction.atomic():
        # Lock only the TelegramUser row. Joining nullable active_plan while
        # using SELECT FOR UPDATE causes PostgreSQL NotSupportedError.
        user = TelegramUser.objects.select_for_update().filter(
            telegram_id=telegram_id
        ).first()
        plan = CoursePlan.objects.select_for_update().filter(
            id=plan_id,
            is_active=True,
        ).first()
        if not user or not plan:
            return False, "Tarif topilmadi."
        if user.balance < plan.price:
            return False, f"Hamyoningizda yetarli mablag' yo'q. Yana {plan.price - user.balance:,} so'm kerak.".replace(",", " ")
        user.balance -= plan.price
        user.active_plan = plan
        user.active_until = timezone.now() + timedelta(days=365)
        user.save(update_fields=["balance", "active_plan", "active_until"])
        WalletTransaction.objects.create(
            user=user,
            kind="purchase",
            amount=plan.price,
            status="completed",
        )
        if user.referred_by_id:
            already_earned = ReferralEarning.objects.filter(
                referrer=user.referred_by,
                referred_user=user,
                source="course",
            ).exists()
            if not already_earned:
                setting = ReferralSetting.objects.order_by("-updated_at").first()
                percent = setting.percent if setting else 10
                earning_amount = int(plan.price * percent / 100)
                if earning_amount > 0:
                    ReferralEarning.objects.create(
                        referrer=user.referred_by,
                        referred_user=user,
                        amount=earning_amount,
                        source="course",
                    )
                    referrer = TelegramUser.objects.select_for_update().get(
                        id=user.referred_by_id
                    )
                    referrer.balance += earning_amount
                    referrer.save(update_fields=["balance"])
    return True, "Tarif hamyoningizdan sotib olindi."


@database_sync_to_async
def approve_payment(payment_id):
    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related("user", "plan").filter(
            id=payment_id
        ).first()
        if not payment or payment.status != "pending":
            return None
        payment.status = "approved"
        payment.reviewed_at = timezone.now()
        payment.save(update_fields=["status", "reviewed_at"])
        user = payment.user
        user.active_plan = payment.plan
        user.active_until = timezone.now() + timedelta(days=365)
        user.save(update_fields=["active_plan", "active_until"])
        if user.referred_by_id:
            already_earned = ReferralEarning.objects.filter(
                referrer=user.referred_by,
                referred_user=user,
                source="course",
            ).exists()
            if not already_earned:
                setting = ReferralSetting.objects.order_by("-updated_at").first()
                percent = setting.percent if setting else 10
                earning_amount = int(payment.amount * percent / 100)
                if earning_amount > 0:
                    ReferralEarning.objects.create(
                        referrer=user.referred_by,
                        referred_user=user,
                        amount=earning_amount,
                        source="course",
                    )
                    referrer = TelegramUser.objects.select_for_update().get(
                        id=user.referred_by_id
                    )
                    referrer.balance += earning_amount
                    referrer.save(update_fields=["balance"])
        return {
            "user_id": user.telegram_id,
            "plan_title": payment.plan.title,
            "amount": payment.amount,
            "payment_id": payment.id,
        }


@database_sync_to_async
def reject_payment(payment_id):
    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related("user", "plan").filter(
            id=payment_id
        ).first()
        if not payment or payment.status != "pending":
            return None
        payment.status = "rejected"
        payment.reviewed_at = timezone.now()
        payment.save(update_fields=["status", "reviewed_at"])
        return {
            "user_id": payment.user.telegram_id,
            "plan_title": payment.plan.title,
            "payment_id": payment.id,
        }


@database_sync_to_async
def approve_wallet_transaction(transaction_id):
    with transaction.atomic():
        wallet_transaction = WalletTransaction.objects.select_for_update().select_related("user").filter(
            id=transaction_id,
            kind="deposit",
            status="pending",
        ).first()
        if not wallet_transaction:
            return None
        wallet_transaction.status = "completed"
        wallet_transaction.save(update_fields=["status"])
        user = wallet_transaction.user
        user.balance += wallet_transaction.amount
        user.save(update_fields=["balance"])
        return {
            "user_id": user.telegram_id,
            "amount": wallet_transaction.amount,
            "transaction_id": wallet_transaction.id,
        }


@database_sync_to_async
def reject_wallet_transaction(transaction_id):
    with transaction.atomic():
        wallet_transaction = WalletTransaction.objects.select_for_update().select_related("user").filter(
            id=transaction_id,
            kind="deposit",
            status="pending",
        ).first()
        if not wallet_transaction:
            return None
        wallet_transaction.status = "rejected"
        wallet_transaction.save(update_fields=["status"])
        return {
            "user_id": wallet_transaction.user.telegram_id,
            "amount": wallet_transaction.amount,
            "transaction_id": wallet_transaction.id,
        }


@database_sync_to_async
def approve_video_order(order_id):
    with transaction.atomic():
        order = VideoOrder.objects.select_for_update().select_related("user").filter(
            id=order_id,
            status="pending",
        ).first()
        if not order:
            return None
        order.status = "approved"
        order.save(update_fields=["status", "updated_at"])
        return {
            "user_id": order.user.telegram_id,
            "duration": order.duration_label,
            "price": order.price,
            "order_id": order.id,
        }


@database_sync_to_async
def approve_ad_order(order_id):
    with transaction.atomic():
        order = AdOrder.objects.select_for_update().select_related("user").filter(
            id=order_id,
            status="pending",
        ).first()
        if not order:
            return None
        order.status = "approved"
        order.save(update_fields=["status", "updated_at"])
        return {
            "user_id": order.user.telegram_id,
            "package": order.package_name,
            "price": order.price,
            "order_id": order.id,
        }


@database_sync_to_async
def reject_service_order(model_name, order_id):
    model = VideoOrder if model_name == "video" else AdOrder
    with transaction.atomic():
        order = model.objects.select_for_update().select_related("user").filter(
            id=order_id,
            status="pending",
        ).first()
        if not order:
            return None
        order.status = "rejected"
        order.save(update_fields=["status", "updated_at"])
        return {
            "user_id": order.user.telegram_id,
            "order_id": order.id,
        }


@database_sync_to_async
def deliver_video_order(order_id, file_id):
    with transaction.atomic():
        order = VideoOrder.objects.select_for_update().select_related("user").filter(
            id=order_id,
        ).exclude(status="rejected").first()
        if not order:
            return None
        order.deliverable_file_id = file_id
        order.status = "done"
        order.save(update_fields=["deliverable_file_id", "status", "updated_at"])
        return {
            "user_id": order.user.telegram_id,
            "order_id": order.id,
        }


@database_sync_to_async
def get_pending_payments():
    return list(
        Payment.objects.filter(status="pending")
        .select_related("user", "plan")
        .order_by("-created_at")
    )


@database_sync_to_async
def get_lessons(telegram_id):
    user = TelegramUser.objects.select_related("active_plan").filter(
        telegram_id=telegram_id
    ).first()
    if not user or not user.active_plan:
        return [], None
    if not user.active_until or timezone.now() > user.active_until:
        return [], user.active_plan
    lessons = Lesson.objects.filter(
        is_published=True,
    ).filter(
        access_plans=user.active_plan
    ).order_by("module", "order")
    if not lessons.exists():
        lessons = Lesson.objects.filter(
            is_published=True,
            plan=user.active_plan,
        ).order_by("module", "order")
    return list(lessons), user.active_plan


@database_sync_to_async
def save_premium_request(telegram_id, service_type, message):
    user = TelegramUser.objects.filter(telegram_id=telegram_id).first()
    if not user:
        return None
    return PremiumRequest.objects.create(
        user=user,
        service_type=service_type,
        message=message,
    )


@database_sync_to_async
def get_platform_stats():
    from django.db.models import Sum
    now = timezone.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    users_count = TelegramUser.objects.count()
    by_plan = {}
    for title in ("START", "PLUS", "PREMIUM"):
        by_plan[title] = TelegramUser.objects.filter(active_plan__title__iexact=title).count()
    pending = Payment.objects.filter(status="pending").count()
    approved = Payment.objects.filter(status="approved").count()
    total = Payment.objects.filter(status="approved").aggregate(total=Sum("amount"))["total"] or 0
    today_total = Payment.objects.filter(status="approved", reviewed_at__gte=today).aggregate(total=Sum("amount"))["total"] or 0
    return users_count, by_plan, pending, approved, total, today_total


@database_sync_to_async
def get_users(limit=30):
    return list(TelegramUser.objects.select_related("active_plan").order_by("-joined_at")[:limit])


@database_sync_to_async
def update_card(number, owner):
    card = CardSettings.objects.order_by("-updated_at").first()
    if card:
        card.card_number = number
        card.card_owner = owner
        card.save(update_fields=["card_number", "card_owner", "updated_at"])
        return card
    return CardSettings.objects.create(card_number=number, card_owner=owner)


@database_sync_to_async
def toggle_plan(plan_id):
    plan = CoursePlan.objects.filter(id=plan_id).first()
    if not plan:
        return None
    plan.is_active = not plan.is_active
    plan.save(update_fields=["is_active"])
    return plan


@database_sync_to_async
def get_channels():
    return list(CourseChannel.objects.select_related("plan").filter(is_active=True).order_by("plan__sort_order"))


@database_sync_to_async
def save_course_channel(plan_title, chat_id, channel_name):
    plan = CoursePlan.objects.filter(title__iexact=plan_title).first()
    if not plan:
        return None
    channel, _ = CourseChannel.objects.update_or_create(
        plan=plan,
        defaults={
            "chat_id": str(chat_id),
            "name": channel_name or f"{plan.title} kurs kanali",
            "is_active": True,
        },
    )
    return {"plan_title": plan.title, "channel_name": channel.name}


@database_sync_to_async
def get_premium_requests():
    return list(PremiumRequest.objects.select_related("user").order_by("-created_at")[:30])


@database_sync_to_async
def get_bot_setting():
    return BotSetting.objects.order_by("-updated_at").first()


@database_sync_to_async
def get_all_plans():
    return list(CoursePlan.objects.all().order_by("sort_order", "id"))


@database_sync_to_async
def apply_referral(tg, code):
    if not code:
        return
    user = TelegramUser.objects.filter(telegram_id=tg.id).first()
    if not user or user.referred_by_id:
        return
    referrer = TelegramUser.objects.filter(referral_code=code).first()
    if not referrer or referrer.telegram_id == tg.id:
        return
    user.referred_by = referrer
    user.save(update_fields=["referred_by"])


@router.message(CommandStart())
async def start(message: Message):
    await save_user(message.from_user)
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) == 2:
        await apply_referral(message.from_user, parts[1].strip())
    if is_admin(message.from_user.id):
        sent = await message.answer(
            "👑 <b>JAMOLDDINOV.AI — ADMIN PANEL</b>\n━━━━━━━━━━━━━━━━\n"
            "Kerakli bo'limni tanlang:",
            reply_markup=admin_menu(),
            parse_mode="HTML",
        )
        old = USER_MENU_MESSAGES.get(message.from_user.id)
        if old and old != sent.message_id:
            try:
                await message.bot.delete_message(message.chat.id, old)
            except TelegramAPIError:
                pass
        USER_MENU_MESSAGES[message.from_user.id] = sent.message_id
        return
    setting = await get_bot_setting()
    welcome = setting.welcome_text if setting and setting.welcome_text else (
        "JAMOLDDINOV.AI platformasiga xush kelibsiz!\n"
        "Bu yerda siz sun'iy intellekt yordamida professional video yaratishni o'rganasiz."
    )
    welcome_text = (
        f"👋 Assalomu alaykum, {html.escape(message.from_user.full_name or 'foydalanuvchi')}!\n\n"
        "<b>JAMOLDDINOV.AI platformasiga xush kelibsiz!</b>\n\n"
        "🤖 Sun'iy intellekt yordamida professional video yaratishni noldan o'rganing!\n\n"
        "🎬 G'oyadan tayyor videoga qadar barcha jarayonlarni bosqichma-bosqich o'zlashtiring.\n\n"
        "🎓 O'zingizga mos ta'lim tarifini tanlang va o'rganishni boshlang!\n\n"
        "<b>Kerakli bo'limni tanlang:</b>"
    )
    main_media = await get_media_asset("main")
    local_main_image = Path(__file__).resolve().parent / "assets" / "start_welcome.jpeg"
    if not main_media and local_main_image.is_file():
        main_media = FSInputFile(local_main_image)
    if main_media:
        sent = await message.answer_photo(
            main_media,
            caption=welcome_text,
            reply_markup=main_menu(),
            parse_mode="HTML",
        )
    else:
        sent = await message.answer(
            welcome_text,
            reply_markup=main_menu(),
            parse_mode="HTML",
        )
    old = USER_MENU_MESSAGES.get(message.from_user.id)
    if old and old != sent.message_id:
        try:
            await message.bot.delete_message(message.chat.id, old)
        except TelegramAPIError:
            pass
    USER_MENU_MESSAGES[message.from_user.id] = sent.message_id


@router.message(F.text == "🎓 AI kursga yozilish")
async def course(message: Message):
    active_plans = await get_plans()
    if not active_plans:
        await message.answer("📭 Hozircha faol tariflar mavjud emas.")
        return
    await message.answer(
        "🎓 <b>AI VIDEO COURSE — KURS TARIFLARI</b>\n━━━━━━━━━━━━━━━━\n\n"
        "Sun'iy intellekt yordamida professional video yaratishni o'rganing!\n\n"
        "Uchta ta'lim tarifidan o'zingizga mosini tanlang.",
        reply_markup=plans_menu(active_plans),
        parse_mode="HTML",
    )


@router.message(F.text == "🎬 AI video buyurtma")
async def video_order_menu(message: Message):
    durations = [
        ("10 soniya", "10 soniya", 30_000),
        ("15 soniya", "15 soniya", 45_000),
        ("30 soniya", "30 soniya", 80_000),
        ("45 soniya", "45 soniya", 115_000),
        ("1 daqiqa", "1 daqiqa", 150_000),
        ("1 daqiqa 30 soniya", "1 daqiqa 30 soniya", 200_000),
        ("2 daqiqa", "2 daqiqa", 250_000),
        ("3 daqiqa", "3 daqiqa", 350_000),
    ]
    rows = []
    for label, callback_label, price in durations:
        seconds = {
            "10 soniya": 10,
            "15 soniya": 15,
            "30 soniya": 30,
            "45 soniya": 45,
            "1 daqiqa": 60,
            "1 daqiqa 30 soniya": 90,
            "2 daqiqa": 120,
            "3 daqiqa": 180,
        }[callback_label]
        rows.append([InlineKeyboardButton(
            text=f"⏱ {label} — {price:,} so'm".replace(",", " "),
            callback_data=f"video:{seconds}:{price}:{label}",
        )])
    await message.answer(
        "🎬 <b>AI VIDEO BUYURTMA</b>\n━━━━━━━━━━━━━━━━\n\n"
        "Kerakli video davomiyligini tanlang:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data.startswith("video:"))
async def video_order_select(callback: CallbackQuery, state: FSMContext):
    try:
        _, seconds_raw, price_raw, label = callback.data.split(":", 3)
        seconds = int(seconds_raw)
        price = int(price_raw)
    except (ValueError, TypeError):
        await callback.answer("Buyurtma ma'lumoti noto'g'ri.", show_alert=True)
        return
    await state.clear()
    await state.set_state(VideoOrderState.waiting_receipt)
    await state.update_data(
        duration_label=label,
        seconds=seconds,
        price=price,
    )
    card = await get_card()
    card_number = card.card_number if card else "4073 4200 8370 5412"
    card_owner = card.card_owner if card else "U*******X*******"
    await callback.message.edit_text(
        "💳 <b>AI VIDEO BUYURTMA TO'LOVI</b>\n━━━━━━━━━━━━━━━━\n\n"
        f"🎬 Davomiylik: <b>{html.escape(label)}</b>\n"
        f"💰 Summa: <b>{price:,} so'm</b>\n\n".replace(",", " ")
        + "💳 <b>To'lov kartasi</b>\n"
        f"Karta raqami: <code>{html.escape(card_number)}</code>\n"
        f"Karta egasi: <b>{html.escape(card_owner)}</b>\n\n"
        "2️⃣ To‘lov chekini rasm yoki PDF sifatida shu yerga yuboring.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="video_back"),
        ]]),
    )
    await callback.answer()


@router.callback_query(F.data == "video_back")
async def video_back(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "🎬 <b>AI VIDEO BUYURTMA</b>\nDavomiylikni qayta tanlang.",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(VideoOrderState.waiting_receipt, F.photo)
async def video_receipt_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    await finish_video_receipt(message, state, data, message.photo[-1].file_id, "photo")


@router.message(VideoOrderState.waiting_receipt, F.document)
async def video_receipt_document(message: Message, state: FSMContext):
    data = await state.get_data()
    await finish_video_receipt(message, state, data, message.document.file_id, "document")


async def finish_video_receipt(message: Message, state: FSMContext, data: dict, file_id: str, receipt_type: str):
    # Keep registration automatic even when the customer skipped /start.
    await save_user(message.from_user)
    order = await create_video_order(
        message.from_user.id,
        data["duration_label"],
        int(data["seconds"]),
        int(data["price"]),
        file_id,
        receipt_type,
    )
    if not order:
        await message.answer("Buyurtma yaratilmadi.")
        await state.clear()
        return
    await state.set_state(VideoOrderState.waiting_brief)
    await state.update_data(order_id=order.id)
    await message.answer(
        "✅ <b>To‘lov cheki qabul qilindi!</b>\n"
        "Chekingiz administratorga tekshirish uchun yuborildi.\n"
        "To‘lov tasdiqlanishini kuting.\n\n"
        "Tasdiqlashdan keyin ssenariy va materiallarni yuborishingiz mumkin.",
        parse_mode="HTML",
    )
    admin_text = (
        "🎬 <b>Yangi AI video buyurtma</b>\n\n"
        f"Ariza: <code>{order.id}</code>\n"
        f"Davomiylik: {html.escape(order.duration_label)}\n"
        f"Summa: <b>{order.price:,} so‘m</b>\n"
        f"Foydalanuvchi: {html.escape(message.from_user.full_name or 'Noma’lum')}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>"
    )
    for admin_id in configured_admin_ids():
        try:
            if receipt_type == "photo":
                await message.bot.send_photo(admin_id, file_id, caption=admin_text, parse_mode="HTML")
            else:
                await message.bot.send_document(admin_id, file_id, caption=admin_text, parse_mode="HTML")
        except TelegramAPIError:
            logger.warning("Video chek adminga yuborilmadi.", exc_info=True)


@router.message(VideoOrderState.waiting_brief)
async def video_brief(message: Message, state: FSMContext):
    data = await state.get_data()
    text = message.text or ""
    if message.caption:
        text = message.caption
    if not text and not message.photo and not message.document and not message.video:
        await message.answer("Iltimos, ssenariy yoki material yuboring.")
        return
    brief = text
    if message.photo:
        brief = f"{text}\nRasm file_id: {message.photo[-1].file_id}" if text else f"Rasm file_id: {message.photo[-1].file_id}"
    elif message.document:
        brief = f"{text}\nHujjat file_id: {message.document.file_id}" if text else f"Hujjat file_id: {message.document.file_id}"
    elif message.video:
        brief = f"{text}\nVideo file_id: {message.video.file_id}" if text else f"Video file_id: {message.video.file_id}"
    await update_video_brief(int(data["order_id"]), brief)
    await state.clear()
    await message.answer("✅ Ssenariy va materiallar buyurtmaga qo‘shildi.")


@router.message(F.text == "📣 Reklama berish")
async def ad_order_menu(message: Message):
    packages = [
        ("1 ta Story", 100_000),
        ("3 ta Story", 200_000),
        ("1 ta Reels", 500_000),
        ("Reels + 3 ta Story", 650_000),
        ("3 ta Reels", 1_200_000),
        ("1 oylik hamkorlik", 2_500_000),
    ]
    rows = [
        [InlineKeyboardButton(
            text=f"📣 {name} — {price:,} so'm".replace(",", " "),
            callback_data=f"ad:{name}:{price}",
        )]
        for name, price in packages
    ]
    await message.answer(
        "📣 <b>REKLAMA NARXLARI</b>\n━━━━━━━━━━━━━━━━\n\n"
        "Kerakli reklama turini tanlang.\n\n"
        "⚠️ Reklama natijasi kafolatlanmaydi.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data.startswith("ad:"))
async def ad_order_select(callback: CallbackQuery, state: FSMContext):
    try:
        _, name, price_raw = callback.data.rsplit(":", 2)
        price = int(price_raw)
    except (ValueError, TypeError):
        await callback.answer("Reklama turi noto'g'ri.", show_alert=True)
        return
    await state.clear()
    await state.set_state(AdOrderState.waiting_receipt)
    await state.update_data(package_name=name, price=price)
    card = await get_card()
    card_number = card.card_number if card else "4073 4200 8370 5412"
    card_owner = card.card_owner if card else "U*******X*******"
    await callback.message.edit_text(
        "📣 <b>REKLAMA TO'LOVI</b>\n━━━━━━━━━━━━━━━━\n\n"
        f"Turi: <b>{html.escape(name)}</b>\n"
        f"Summa: <b>{price:,} so‘m</b>\n\n"
        f"Karta raqami: <code>{html.escape(card_number)}</code>\n"
        f"Karta egasi: <b>{html.escape(card_owner)}</b>\n\n"
        "2️⃣ To‘lov chekini rasm yoki PDF sifatida yuboring.",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdOrderState.waiting_receipt, F.photo)
async def ad_receipt_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    await finish_ad_receipt(message, state, data, message.photo[-1].file_id, "photo")


@router.message(AdOrderState.waiting_receipt, F.document)
async def ad_receipt_document(message: Message, state: FSMContext):
    data = await state.get_data()
    await finish_ad_receipt(message, state, data, message.document.file_id, "document")


async def finish_ad_receipt(message: Message, state: FSMContext, data: dict, file_id: str, receipt_type: str):
    # Keep registration automatic even when the customer skipped /start.
    await save_user(message.from_user)
    order = await create_ad_order(
        message.from_user.id,
        data["package_name"],
        int(data["price"]),
        "",
        file_id,
        receipt_type,
    )
    if not order:
        await message.answer("Reklama arizasi yaratilmadi.")
        await state.clear()
        return
    await state.set_state(AdOrderState.waiting_details)
    await state.update_data(order_id=order.id)
    await message.answer(
        "✅ <b>To‘lov cheki qabul qilindi!</b>\n"
        "Chekingiz administratorga tekshirish uchun yuborildi.\n"
        "Endi reklama tafsilotlarini, manzil/sshenariy va materiallarni yuboring.",
        parse_mode="HTML",
    )
    admin_text = (
        "📣 <b>Yangi reklama buyurtmasi</b>\n\n"
        f"Ariza: <code>{order.id}</code>\n"
        f"Paket: {html.escape(order.package_name)}\n"
        f"Summa: <b>{order.price:,} so‘m</b>\n"
        f"Foydalanuvchi: {html.escape(message.from_user.full_name or 'Noma’lum')}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>"
    )
    for admin_id in configured_admin_ids():
        try:
            if receipt_type == "photo":
                await message.bot.send_photo(admin_id, file_id, caption=admin_text, parse_mode="HTML")
            else:
                await message.bot.send_document(admin_id, file_id, caption=admin_text, parse_mode="HTML")
        except TelegramAPIError:
            logger.warning("Reklama chek adminga yuborilmadi.", exc_info=True)


@router.message(AdOrderState.waiting_details)
async def ad_details(message: Message, state: FSMContext):
    data = await state.get_data()
    details = message.text or message.caption or ""
    if message.photo:
        details = f"{details}\nRasm file_id: {message.photo[-1].file_id}".strip()
    elif message.document:
        details = f"{details}\nHujjat file_id: {message.document.file_id}".strip()
    elif message.video:
        details = f"{details}\nVideo file_id: {message.video.file_id}".strip()
    if not details:
        await message.answer("Reklama tafsilotini kiriting.")
        return
    await update_ad_details(int(data["order_id"]), details)
    await state.clear()
    await message.answer("✅ Reklama tafsilotlari adminga yuborildi.")


@router.callback_query(F.data == "plans")
async def plans(callback: CallbackQuery):
    active_plans = await get_plans()
    if not active_plans:
        await callback.message.edit_text("📭 Hozircha faol tariflar mavjud emas.")
    else:
        await callback.message.edit_text(
            "🎓 <b>AI VIDEO COURSE — KURS TARIFLARI</b>\n━━━━━━━━━━━━━━━━\n\n"
            "Sun'iy intellekt yordamida professional video yaratishni o'rganing!\n\n"
            "Uchta ta'lim tarifidan o'zingizga mosini tanlang.",
            reply_markup=plans_menu(active_plans),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("plan:"))
async def plan_payment(callback: CallbackQuery):
    try:
        plan_id = int(callback.data.split(":", 1)[1])
    except (AttributeError, ValueError):
        await callback.answer("Tarif topilmadi.", show_alert=True)
        return
    plan = await get_plan(plan_id)
    if not plan:
        await callback.answer("Bu tarif endi faol emas.", show_alert=True)
        return
    media_key = plan.title.lower()
    plan_media = await get_media_asset(media_key)
    detail = tariff_detail_text(plan)
    if plan_media:
        try:
            await callback.message.delete()
        except TelegramAPIError:
            pass
        await callback.message.answer_photo(
            plan_media,
            caption=detail,
            reply_markup=plan_detail_menu(plan.id),
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text(
            detail,
            reply_markup=plan_detail_menu(plan.id),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("purchase:"))
async def purchase_plan(callback: CallbackQuery):
    try:
        plan_id = int(callback.data.split(":", 1)[1])
    except (AttributeError, ValueError):
        await callback.answer("Tarif topilmadi.", show_alert=True)
        return
    plan = await get_plan(plan_id)
    if not plan:
        await callback.answer("Bu tarif endi faol emas.", show_alert=True)
        return
    user = await get_user(callback.from_user.id)
    balance = user.balance if user else 0
    card = await get_card()
    card_number = card.card_number if card else "Hozircha sozlanmagan"
    card_owner = card.card_owner if card else "Hozircha sozlanmagan"
    needed = max(plan.price - balance, 0)
    warning = (
        "✅ Hamyoningizdagi mablag' yetarli."
        if needed == 0
        else f"⚠️ Hamyoningizda yetarli mablag' yo'q (yana {needed:,} so'm kerak).".replace(",", " ")
    )
    await callback.message.answer(
        f"💳 <b>To‘lov · 🎓 {html.escape(plan.title)}</b>\n━━━━━━━━━━━━━━━━\n\n"
        f"💰 Summa: <b>{plan.price:,} so‘m</b>\n".replace(",", " ")
        + f"👛 Hamyoningizda: <b>{balance:,} so‘m</b>\n\n".replace(",", " ")
        + f"{warning}\n\n"
        "To‘g‘ridan-to‘g‘ri quyidagi kartaga o‘tkazing:\n\n"
        "💳 <b>BITTA TO‘LOV KARTASI</b>\n\n"
        f"Karta raqami:\n<code>{html.escape(card_number)}</code>\n"
        f"👤 Karta egasi: <b>{html.escape(card_owner)}</b>\n\n"
        "2️⃣ To‘lov chekini (rasm yoki PDF) shu yerga yuboring.",
        reply_markup=plan_payment_menu(plan.id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("card:"))
async def copy_card(callback: CallbackQuery):
    card = await get_card()
    number = card.card_number if card else "Hozircha karta sozlanmagan"
    await callback.answer(text=number, show_alert=True)


@router.callback_query(F.data.startswith("wallet_topup:"))
async def wallet_topup(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(WalletTopupState.waiting_amount)
    await callback.message.answer(
        "💰 Hamyonni to‘ldirish summasini raqam bilan yuboring:"
    )
    await callback.answer()


@router.message(WalletTopupState.waiting_amount)
async def wallet_topup_amount(message: Message, state: FSMContext):
    cleaned = (message.text or "").replace(" ", "").replace(",", "")
    try:
        amount = int(cleaned)
    except ValueError:
        await message.answer("Iltimos, summani faqat raqam bilan kiriting.")
        return
    if amount <= 0:
        await message.answer("To‘ldirish summasi 0 dan katta bo‘lishi kerak.")
        return
    await state.update_data(amount=amount)
    await state.set_state(WalletTopupState.waiting_receipt)
    await message.answer(
        f"To‘ldirish summasi: <b>{amount:,} so‘m</b>\n\n"
        "Endi to‘lov chekini rasm yoki PDF sifatida yuboring.",
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("wallet_buy:"))
async def buy_with_wallet(callback: CallbackQuery):
    plan_id = int(callback.data.split(":", 1)[1])
    success, text = await wallet_buy(callback.from_user.id, plan_id)
    await callback.message.answer(text)
    await callback.answer(text= "Sotib olindi!" if success else "Mablag‘ yetarli emas.", show_alert=not success)


@router.callback_query(F.data.startswith("buy:"))
async def submit_payment_receipt(callback: CallbackQuery, state: FSMContext):
    plan_id = int(callback.data.split(":", 1)[1])
    await state.clear()
    await state.set_state(ReceiptState.waiting_receipt)
    await state.update_data(mode="plan", plan_id=plan_id)
    await callback.message.answer("2️⃣ To‘lov chekini rasm yoki PDF sifatida yuboring.")
    await callback.answer()


@router.message(ReceiptState.waiting_receipt, F.photo)
async def receipt_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    file_id = message.photo[-1].file_id
    await save_receipt(message, state, data, file_id, "photo")


@router.message(ReceiptState.waiting_receipt, F.document)
async def receipt_document(message: Message, state: FSMContext):
    data = await state.get_data()
    file_id = message.document.file_id
    await save_receipt(message, state, data, file_id, "document")


@router.message(WalletTopupState.waiting_receipt, F.photo)
async def wallet_receipt_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    await save_wallet_receipt(message, state, data, message.photo[-1].file_id, "photo")


@router.message(WalletTopupState.waiting_receipt, F.document)
async def wallet_receipt_document(message: Message, state: FSMContext):
    data = await state.get_data()
    await save_wallet_receipt(message, state, data, message.document.file_id, "document")


async def save_wallet_receipt(message: Message, state: FSMContext, data: dict, file_id: str, receipt_type: str):
    # Ensure the customer row exists before creating the wallet transaction.
    await save_user(message.from_user)
    amount = int(data.get("amount", 0))
    transaction_record = await create_wallet_deposit(message.from_user.id, amount, file_id)
    if not transaction_record:
        await message.answer("Hamyon yozuvi yaratilmadi.")
        await state.clear()
        return
    username = f"@{html.escape(message.from_user.username)}" if message.from_user.username else "ko‘rsatilmagan"
    admin_text = (
        "💰 <b>Hamyon to‘ldirish cheki</b>\n\n"
        f"Ariza ID: <code>{transaction_record.id}</code>\n"
        f"Summa: <b>{amount:,} so‘m</b>\n".replace(",", " ")
        + f"Foydalanuvchi: {html.escape(message.from_user.full_name or 'Ko‘rsatilmagan')}\n"
        + f"Username: {username}\n"
        + f"Telegram ID: <code>{message.from_user.id}</code>"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"walletapprove:{transaction_record.id}")],
        [InlineKeyboardButton(text="❌ Rad etish", callback_data=f"walletreject:{transaction_record.id}")],
    ])
    for admin_id in configured_admin_ids():
        try:
            if receipt_type == "photo":
                await message.bot.send_photo(
                    admin_id,
                    file_id,
                    caption=admin_text,
                    parse_mode="HTML",
                    reply_markup=keyboard,
                )
            else:
                await message.bot.send_document(
                    admin_id,
                    file_id,
                    caption=admin_text,
                    parse_mode="HTML",
                    reply_markup=keyboard,
                )
        except TelegramAPIError:
            logger.warning("Hamyon cheki adminga yuborilmadi.", exc_info=True)
    await message.answer("✅ Hamyonni to‘ldirish cheki adminga yuborildi. Tasdiqlash kutilmoqda.")
    await state.clear()


async def save_receipt(message: Message, state: FSMContext, data: dict, file_id: str, receipt_type: str):
    # Ensure every receipt sender is registered, including direct checkout users.
    await save_user(message.from_user)
    mode = data.get("mode")
    if mode == "wallet":
        transaction_record = await create_wallet_deposit(
            message.from_user.id,
            int(data.get("amount", 0)),
            file_id,
        )
        if not transaction_record:
            await message.answer("Hamyon yozuvi yaratilmadi.")
        else:
            await message.answer("✅ Hamyonni to‘ldirish cheki adminlarga yuborildi. Tasdiqlash kutilmoqda.")
            admin_text = (
                "💰 <b>Hamyon to‘ldirish cheki</b>\n\n"
                f"👤 Foydalanuvchi: {html.escape(message.from_user.full_name or 'Ko‘rsatilmagan')}\n"
                f"🔗 Username: @{html.escape(message.from_user.username)}\n"
                if message.from_user.username else
                "💰 <b>Hamyon to‘ldirish cheki</b>\n\n"
                f"👤 Foydalanuvchi: {html.escape(message.from_user.full_name or 'Ko‘rsatilmagan')}\n"
                "🔗 Username: ko‘rsatilmagan\n"
            )
            admin_text += f"🆔 Telegram ID: <code>{message.from_user.id}</code>"
            for admin_id in configured_admin_ids():
                try:
                    if receipt_type == "photo":
                        await message.bot.send_photo(admin_id, file_id, caption=admin_text, parse_mode="HTML")
                    else:
                        await message.bot.send_document(admin_id, file_id, caption=admin_text, parse_mode="HTML")
                except TelegramAPIError:
                    logger.warning("Hamyon cheki adminga yuborilmadi.", exc_info=True)
    else:
        payment = await create_payment(
            message.from_user.id,
            int(data.get("plan_id", 0)),
            file_id,
            receipt_type,
        )
        if not payment:
            await message.answer("Tarif yoki foydalanuvchi topilmadi.")
        else:
            await message.answer("✅ To‘lov cheki adminga yuborildi. To‘lov tasdiqlanishini kuting.")
            admin_text = (
                "🧾 <b>Yangi to‘lov cheki</b>\n\n"
                f"💳 To‘lov ID: <code>{payment.id}</code>\n"
                f"🎓 Tarif: <b>{html.escape(payment.plan.title)}</b>\n"
                f"💰 Summa: <b>{payment.amount:,} so‘m</b>\n".replace(",", " ")
                + f"👤 Foydalanuvchi: {html.escape(message.from_user.full_name or 'Ko‘rsatilmagan')}\n"
                + f"🆔 Telegram ID: <code>{message.from_user.id}</code>"
            )
            for admin_id in configured_admin_ids():
                try:
                    if receipt_type == "photo":
                        await message.bot.send_photo(
                            admin_id,
                            file_id,
                            caption=admin_text,
                            parse_mode="HTML",
                            reply_markup=admin_payment_menu(payment.id),
                        )
                    else:
                        await message.bot.send_document(
                            admin_id,
                            file_id,
                            caption=admin_text,
                            parse_mode="HTML",
                            reply_markup=admin_payment_menu(payment.id),
                        )
                except TelegramAPIError:
                    logger.warning("To‘lov cheki adminga yuborilmadi.", exc_info=True)
    await state.clear()


@router.message(F.text == "📚 Mening darslarim")
async def my_lessons(message: Message):
    lessons, active_plan = await get_lessons(message.from_user.id)
    if not active_plan:
        await message.answer("📚 Faol kurs yo‘q. Avval kurs tarifini sotib oling.")
        return

    # Prefer the channel invite URL configured for this tariff.
    configured_url = course_invite_url(active_plan.title)
    if configured_url:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🎬 Kurs kanaliga kirish", url=configured_url)
        ]])
        await message.answer(
            f"📚 <b>{html.escape(active_plan.title)} darslari</b>\n"
            "━━━━━━━━━━━━━━━━\n\n"
            "Barcha darslar va video materiallar yopiq kurs kanalida jamlangan.\n"
            "Quyidagi tugmani bosib, kanalingizga qo‘shiling.\n\n"
            "📌 Kanalga kirgach, darslarni ketma-ket ko‘rishingiz mumkin.",
            parse_mode="HTML",
            reply_markup=keyboard,
        )
        return

    # Fallback to a Telegram-generated invite link when a channel is configured in the database.
    try:
        channels = await get_channels()
        course_channel = next(
            (channel for channel in channels if channel.plan_id == active_plan.id),
            None,
        )
        if course_channel:
            invite = await message.bot.create_chat_invite_link(
                chat_id=int(course_channel.chat_id),
                expire_date=timezone.now() + timedelta(
                    seconds=course_channel.invite_expire_seconds
                ),
                member_limit=course_channel.invite_member_limit,
                creates_join_request=False,
            )
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[[
                    InlineKeyboardButton(
                        text="🎬 Kurs kanaliga kirish",
                        url=invite.invite_link,
                    )
                ]]
            )
            await message.answer(
                f"📚 <b>{html.escape(active_plan.title)} darslari</b>\n"
                "━━━━━━━━━━━━━━━━\n\n"
                "Barcha darslar va video materiallar kurs kanalida jamlangan.\n"
                "Quyidagi tugma orqali yopiq kanalga kiring.\n\n"
                "🔐 Havola siz uchun maxsus va cheklangan muddatga amal qiladi.",
                parse_mode="HTML",
                reply_markup=keyboard,
            )
            return
    except (TelegramAPIError, ValueError):
        logger.warning(
            "Kurs kanali uchun taklif havolasi yaratilmadi.",
            exc_info=True,
        )

    if not lessons:
        await message.answer(
            f"📚 <b>{html.escape(active_plan.title)} darslari</b>\n"
            "━━━━━━━━━━━━━━━━\n\n"
            "Darslar va video materiallar hozir tayyorlanmoqda.",
            parse_mode="HTML",
        )
        return

    lines = [
        f"📚 <b>{html.escape(active_plan.title)} darslari</b>",
        "━━━━━━━━━━━━━━━━",
        "",
    ]
    for lesson in lessons:
        lines.append(f"📘 <b>{html.escape(lesson.title)}</b>")
        if lesson.description:
            lines.append(html.escape(lesson.description))
        lines.append("")

    lesson_text = "\n".join(lines).strip()
    if len(lesson_text) > 4000:
        lesson_text = lesson_text[:3950].rsplit("\n", 1)[0]
        lesson_text += "\n\n⚠️ Qolgan darslar kurs kanalida beriladi."
    await message.answer(lesson_text, parse_mode="HTML")


@router.callback_query(F.data == "how_course")
async def how_course(callback: CallbackQuery):
    await callback.message.edit_text(
        "📖 <b>KURS QANDAY O'TILADI?</b>\n━━━━━━━━━━━━━━━━\n\n"
        "🎓 Kurs AI video yaratishni noldan o'rganish uchun bosqichma-bosqich tashkil qilingan.\n\n"
        "<b>📚 Ta'lim jarayoni:</b>\n"
        "1️⃣ Avval o'zingiz tanlagan tarifni sotib olasiz.\n"
        "2️⃣ To'lov tasdiqlangandan keyin kurs darslariga kirish huquqi ochiladi.\n"
        "3️⃣ Darslarni modullar bo'yicha ketma-ket o'rganasiz.\n"
        "4️⃣ Video darslarda ko'rsatilgan amaliy jarayonlarni takrorlaysiz.\n"
        "5️⃣ O'rgangan bilimlaringiz asosida o'z AI videolaringizni yaratasiz.\n"
        "6️⃣ PREMIUM tarifida qo'shimcha individual yordam va jonli savol-javob imkoniyatlaridan foydalanasiz.\n\n"
        "<b>🎬 Kurs dasturi:</b>\n"
        "• AI bilan tanishish\n"
        "• G'oya va ssenariy\n"
        "• Professional prompt\n"
        "• Rasm generatsiyasi\n"
        "• Video generatsiyasi\n"
        "• Montaj\n"
        "• Videoni joylash\n"
        "• Amaliy loyiha",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="plans"),
            InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home"),
        ]]),
    )
    await callback.answer()


@router.callback_query(F.data == "previews")
async def previews(callback: CallbackQuery):
    previews = await get_previews()
    if not previews:
        await callback.message.edit_text(
            "🎬 <b>KURS NAMUNALARI</b>\n━━━━━━━━━━━━━━━━\n\n"
            "Hozircha kurs lavhalari joylashtirilmoqda.\n\n"
            "Yangi videolar qo'shilganda ushbu bo'lim avtomatik yangilanadi.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="🔙 Orqaga", callback_data="plans"),
                InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home"),
            ]]),
            parse_mode="HTML",
        )
    else:
        for preview in previews:
            try:
                await callback.message.answer_video(
                    preview.telegram_file_id,
                    caption=html.escape(preview.title),
                    parse_mode="HTML",
                )
            except TelegramAPIError:
                await callback.message.answer(html.escape(preview.title), parse_mode="HTML")
        await callback.message.answer("🎬 Kurs lavhalari tugadi.", reply_markup=course_menu())
    await callback.answer()


@router.message(F.text == "👤 Shaxsiy kabinet")
async def cabinet(message: Message):
    user = await get_user(message.from_user.id)
    plan_title = user.active_plan.title if user and user.active_plan else "Hozircha yo‘q"
    balance = user.balance if user else 0
    course_status = (
        "Faol"
        if user and user.active_plan and (not user.active_until or timezone.now() <= user.active_until)
        else "Faol emas"
    )
    joined = timezone.localtime(user.joined_at).strftime("%d.%m.%Y %H:%M") if user else "Noma'lum"
    await message.answer(
        "👤 <b>SHAXSIY KABINET</b>\n━━━━━━━━━━━━━━━━\n\n"
        f"🪪 Ism: {html.escape(message.from_user.full_name or 'Ko‘rsatilmagan')}\n"
        f"🆔 Telegram ID: <code>{message.from_user.id}</code>\n"
        f"🎓 Faol tarif: <b>{html.escape(plan_title)}</b>\n"
        f"💰 Hamyon: <b>{balance:,} so‘m</b>\n"
        f"📅 Ro‘yxatdan o‘tgan sana: {joined}\n"
        f"📚 Kurs holati: <b>{course_status}</b>",
        parse_mode="HTML",
    )


@router.message(F.text == "💰 Hamyonim")
async def wallet(message: Message):
    user = await get_user(message.from_user.id)
    balance = user.balance if user else 0
    await message.answer(
        "💰 <b>HAMYONINGIZ</b>\n━━━━━━━━━━━━━━━━\n\n"
        f"👛 Joriy balans: <b>{balance:,} so‘m</b>\n\n"
        "Hamyon orqali tarif sotib olish yoki mavjud balansni ko'rishingiz mumkin.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📜 Tranzaksiyalar tarixi", callback_data="wallet_history_user")],
            [InlineKeyboardButton(text="➕ Hamyonni to‘ldirish", callback_data="wallet_topup_direct")],
            [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")],
        ]),
    )


@router.callback_query(F.data == "wallet_history_user")
async def wallet_history_user(callback: CallbackQuery):
    user = await get_user(callback.from_user.id)
    if not user:
        await callback.answer("Foydalanuvchi topilmadi.", show_alert=True)
        return
    items = await database_sync_to_async(list)(
        WalletTransaction.objects.filter(user=user).order_by("-created_at")[:20]
    )
    if not items:
        text = "📜 <b>Tranzaksiyalar tarixi</b>\n━━━━━━━━━━━━━━━━\n\nHozircha tranzaksiyalar yo'q."
    else:
        lines = ["📜 <b>Tranzaksiyalar tarixi</b>\n━━━━━━━━━━━━━━━━"]
        for item in items:
            sign = "+" if item.kind in ("deposit", "completed") and item.status == "completed" else "-"
            if item.kind == "purchase":
                sign = "-"
            lines.append(
                f"• {sign}{item.amount:,} so'm — {item.get_kind_display()} — "
                f"{item.get_status_display()}".replace(",", " ")
            )
        text = "\n".join(lines)
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="wallet_back"),
            InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home"),
        ]]),
    )
    await callback.answer()


@router.callback_query(F.data == "wallet_topup_direct")
async def wallet_topup_direct(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(WalletTopupState.waiting_amount)
    await callback.message.edit_text(
        "💰 Hamyonni to‘ldirish summasini raqam bilan yuboring:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="home"),
        ]]),
    )
    await callback.answer()


@router.callback_query(F.data == "wallet_back")
async def wallet_back(callback: CallbackQuery):
    user = await get_user(callback.from_user.id)
    balance = user.balance if user else 0
    await callback.message.edit_text(
        "💰 <b>HAMYONINGIZ</b>\n━━━━━━━━━━━━━━━━\n\n"
        f"👛 Joriy balans: <b>{balance:,} so‘m</b>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📜 Tranzaksiyalar tarixi", callback_data="wallet_history_user")],
            [InlineKeyboardButton(text="➕ Hamyonni to‘ldirish", callback_data="wallet_topup_direct")],
            [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")],
        ]),
    )
    await callback.answer()


@router.message(F.text == "🎁 Referal")
async def referral_menu(message: Message):
    info = await get_referral_info(message.from_user.id)
    if not info:
        await message.answer("Referal tizimi uchun foydalanuvchi topilmadi.")
        return
    bot_info = await message.bot.get_me()
    link = f"https://t.me/{bot_info.username}?start={info['code']}"
    await message.answer(
        "🎁 <b>REFERAL TIZIMI</b>\n━━━━━━━━━━━━━━━━\n\n"
        "Taklif havolangizni do‘stlaringizga yuboring.\n"
        "Referal faqat kurs xaridlari bo‘yicha daromad beradi.\n\n"
        f"👥 Taklif qilinganlar: <b>{info['referrals']}</b>\n"
        f"🛒 Kurs xaridlari: <b>{info['purchases']}</b>\n"
        f"💰 Jami referal daromadi: <b>{info['earnings']:,} so‘m</b>\n\n"
        f"🔗 Havola:\n<code>{html.escape(link)}</code>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="📋 Havolani nusxalash", callback_data="refcopy"),
            InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home"),
        ]]),
    )


@router.callback_query(F.data == "refcopy")
async def referral_copy(callback: CallbackQuery):
    info = await get_referral_info(callback.from_user.id)
    bot_info = await callback.bot.get_me()
    link = f"https://t.me/{bot_info.username}?start={info['code']}" if info else ""
    await callback.answer(text=link or "Havola topilmadi.", show_alert=True)


@router.message(F.text == "💎 Premium xizmatlar")
async def premium_menu(message: Message, state: FSMContext):
    user = await get_user(message.from_user.id)
    if not user or not user.active_plan or user.active_plan.title.upper() != "PREMIUM":
        await message.answer(
            "🔒 <b>PREMIUM XIZMATLAR</b>\n━━━━━━━━━━━━━━━━\n\n"
            "Ushbu bo'lim faqat PREMIUM tarif egalariga ochiq.\n\n"
            "Individual ta'lim, shaxsiy yordam, professional promptlar va "
            "Instagram profil tahlili xizmatlaridan foydalanish uchun "
            "PREMIUM tarifini tanlang.",
            parse_mode="HTML",
        )
        return
    await state.clear()
    await message.answer(
        "💎 <b>PREMIUM XIZMATLAR</b>\n━━━━━━━━━━━━━━━━\n\n"
        "<b>1. Individual yordam</b>\nDars mavzularini shaxsiy Telegram orqali individual tushuntirish.\n\n"
        "<b>2. Individual onlayn dars</b>\nBelgilangan tartibda shaxsiy mashg'ulot.\n\n"
        "<b>3. Guruhli jonli savol-javob</b>\nOldindan e'lon qilingan guruhli muloqot.\n\n"
        "<b>4. Professional promptlar</b>\nAI video yaratish uchun tayyor promptlar to'plami.\n\n"
        "<b>5. Instagram profil tahlili</b>\nProfilni ko'rib chiqish va rivojlantirish tavsiyalari.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💬 Individual yordam", callback_data="premium:help")],
            [InlineKeyboardButton(text="🎥 Individual onlayn dars", callback_data="premium:lesson")],
            [InlineKeyboardButton(text="👥 Guruhli jonli dars", callback_data="premium:live")],
            [InlineKeyboardButton(text="📂 Professional promptlar", callback_data="premium:prompts")],
            [InlineKeyboardButton(text="📸 Instagram profil tahlili", callback_data="premium:instagram")],
        ]),
    )


@router.callback_query(F.data.startswith("premium:"))
async def premium_service_request(callback: CallbackQuery, state: FSMContext):
    user = await get_user(callback.from_user.id)
    if not user or not user.active_plan or user.active_plan.title.upper() != "PREMIUM":
        await callback.answer("Faqat PREMIUM tarif egalariga ochiq.", show_alert=True)
        return
    names = {
        "help": "Individual yordam",
        "lesson": "Individual onlayn dars",
        "live": "Guruhli jonli dars",
        "prompts": "Professional promptlar",
        "instagram": "Instagram profil tahlili",
    }
    service = names.get(callback.data.split(":", 1)[1], "Premium xizmat")
    await state.clear()
    await state.set_state(PremiumState.waiting_request)
    await state.update_data(service_type=service)
    await callback.message.edit_text(
        f"💎 <b>{service}</b>\n\nMurojaat matnini yoki faylni yuboring:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="premium_back"),
        ]]),
    )
    await callback.answer()


@router.message(PremiumState.waiting_request)
async def premium_request(message: Message, state: FSMContext):
    data = await state.get_data()
    request = await save_premium_request(
        message.from_user.id,
        data.get("service_type", "Premium individual xizmat"),
        message.text or "",
    )
    await state.clear()
    if not request:
        await message.answer("Murojaat saqlanmadi.")
        return
    await message.answer("✅ Premium murojaatingiz adminga yuborildi.")
    admin_text = (
        "💎 <b>Yangi premium murojaat</b>\n\n"
        f"👤 Foydalanuvchi: {html.escape(message.from_user.full_name or 'Ko‘rsatilmagan')}\n"
        f"🆔 <code>{message.from_user.id}</code>\n\n"
        f"{html.escape(message.text or '')}"
    )
    for admin_id in configured_admin_ids():
        try:
            await message.bot.send_message(admin_id, admin_text, parse_mode="HTML")
        except TelegramAPIError:
            logger.warning("Premium murojaat adminga yuborilmadi.", exc_info=True)


@router.message(F.text.in_({"📞 Yordam va aloqa", "✍️ Adminga yozish"}))
async def help_message(message: Message, state: FSMContext):
    setting = await get_bot_setting()
    help_text = setting.help_text if setting and setting.help_text else (
        "Savolingizni yuboring. Admin tez orada siz bilan bog‘lanadi."
    )
    await message.answer(
        f"📞 <b>Yordam va aloqa</b>\n━━━━━━━━━━━━━━━━\n\n{html.escape(help_text)}",
        parse_mode="HTML",
    )
    await state.clear()
    await state.set_state(HelpState.waiting_message)


@router.message(HelpState.waiting_message, F.text)
async def forward_help_text(message: Message, state: FSMContext):
    await save_support_message(
        message.from_user.id,
        "user",
        "text",
        text=message.text or "",
    )
    admin_text = (
        "📞 <b>Yordam va aloqa murojaati</b>\n\n"
        f"👤 {html.escape(message.from_user.full_name or 'Noma’lum')}\n"
        f"🆔 <code>{message.from_user.id}</code>\n"
        f"Username: @{html.escape(message.from_user.username or 'yo‘q')}\n\n"
        f"{html.escape(message.text or '')}"
    )
    for admin_id in configured_admin_ids():
        try:
            await message.bot.send_message(admin_id, admin_text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),)
        except TelegramAPIError:
            logger.warning("Yordam xabari adminga yuborilmadi.", exc_info=True)
    await state.clear()
    await message.answer("✅ Xabaringiz administratorga yetkazildi.")


@router.message(HelpState.waiting_message, F.photo)
async def forward_help_photo(message: Message, state: FSMContext):
    await save_support_message(
        message.from_user.id,
        "user",
        "photo",
        text=message.caption or "",
        file_id=message.photo[-1].file_id,
    )
    admin_text = (
        "📞 <b>Yordam va aloqa murojaati</b>\n\n"
        f"👤 {html.escape(message.from_user.full_name or 'Noma’lum')}\n"
        f"🆔 <code>{message.from_user.id}</code>\n"
        f"Username: @{html.escape(message.from_user.username or 'yo‘q')}"
    )
    for admin_id in configured_admin_ids():
        try:
            await message.bot.send_photo(
                admin_id,
                message.photo[-1].file_id,
                caption=admin_text,
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),
            )
        except TelegramAPIError:
            logger.warning("Yordam rasmi adminga yuborilmadi.", exc_info=True)
    await state.clear()
    await message.answer("✅ Xabaringiz administratorga yetkazildi.")


@router.message(HelpState.waiting_message, F.document)
async def forward_help_document(message: Message, state: FSMContext):
    await save_support_message(
        message.from_user.id,
        "user",
        "document",
        text=message.caption or "",
        file_id=message.document.file_id,
    )
    admin_text = (
        "📞 <b>Yordam va aloqa murojaati</b>\n\n"
        f"👤 {html.escape(message.from_user.full_name or 'Noma’lum')}\n"
        f"🆔 <code>{message.from_user.id}</code>\n"
        f"Username: @{html.escape(message.from_user.username or 'yo‘q')}"
    )
    for admin_id in configured_admin_ids():
        try:
            await message.bot.send_document(
                admin_id,
                message.document.file_id,
                caption=admin_text,
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),
            )
        except TelegramAPIError:
            logger.warning("Yordam fayli adminga yuborilmadi.", exc_info=True)
    await state.clear()
    await message.answer("✅ Xabaringiz administratorga yetkazildi.")


@router.message(HelpState.waiting_message, F.video)
async def forward_help_video(message: Message, state: FSMContext):
    await save_support_message(
        message.from_user.id,
        "user",
        "video",
        text=message.caption or "",
        file_id=message.video.file_id,
    )
    admin_text = (
        "📞 <b>Yordam va aloqa murojaati</b>\n\n"
        f"👤 {html.escape(message.from_user.full_name or 'Noma’lum')}\n"
        f"🆔 <code>{message.from_user.id}</code>\n"
        f"Username: @{html.escape(message.from_user.username or 'yo‘q')}"
    )
    for admin_id in configured_admin_ids():
        try:
            await message.bot.send_video(
                admin_id,
                message.video.file_id,
                caption=admin_text,
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),
            )
        except TelegramAPIError:
            logger.warning("Yordam videosi adminga yuborilmadi.", exc_info=True)
    await state.clear()
    await message.answer("✅ Xabaringiz administratorga yetkazildi.")


@router.message(HelpState.waiting_message, F.voice)
async def forward_help_voice(message: Message, state: FSMContext):
    await save_support_message(
        message.from_user.id,
        "user",
        "voice",
        file_id=message.voice.file_id,
    )
    admin_text = (
        "📞 <b>Yordam va aloqa ovozli murojaati</b>\n\n"
        f"👤 {html.escape(message.from_user.full_name or 'Noma’lum')}\n"
        f"🆔 <code>{message.from_user.id}</code>\n"
        f"Username: @{html.escape(message.from_user.username or 'yo‘q')}"
    )
    for admin_id in configured_admin_ids():
        try:
            await message.bot.send_voice(
                admin_id,
                message.voice.file_id,
                caption=admin_text,
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),
            )
        except TelegramAPIError:
            logger.warning("Yordam ovozi adminga yuborilmadi.", exc_info=True)
    await state.clear()
    await message.answer("✅ Xabaringiz administratorga yetkazildi.")



@router.callback_query(F.data.startswith("support_reply:"))
async def start_support_reply(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    try:
        user_id = int(callback.data.split(":", 1)[1])
    except (ValueError, IndexError):
        await callback.answer("Foydalanuvchi aniqlanmadi.", show_alert=True)
        return
    await state.clear()
    await state.set_state(SupportReplyState.waiting_message)
    await state.update_data(reply_user_id=user_id)
    await callback.message.answer(
        f"✍️ <b>{user_id}</b> foydalanuvchiga yuboriladigan javobni kiriting:",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(SupportReplyState.waiting_message, F.text)
async def send_support_reply(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    user_id = data.get("reply_user_id")
    if not user_id:
        await state.clear()
        await message.answer("Foydalanuvchi topilmadi. Qaytadan murojaat tugmasini bosing.")
        return
    try:
        await message.bot.send_message(
            int(user_id),
            f"✉️ <b>Administrator javobi</b>\\n\\n{html.escape(message.text or '')}",
            parse_mode="HTML",
        )
        await save_support_message(int(user_id), "admin", "text", text=message.text or "")
        await message.answer("✅ Javob faqat shu murojaat egasiga yuborildi.")
    except TelegramAPIError:
        await message.answer("❌ Javob yuborilmadi. Foydalanuvchi botni bloklagan bo‘lishi mumkin.")
    await state.clear()


@router.message(F.reply_to_message)
async def admin_reply_to_support(message: Message):
    if not is_admin(message.from_user.id):
        return
    source = message.reply_to_message.caption or message.reply_to_message.text or ""
    match = re.search(r"(\d{7,})", source)
    if not match:
        return
    user_id = int(match.group(1))
    await save_support_message(
        user_id,
        "admin",
        "text",
        text=message.text or "",
    )
    try:
        if message.text:
            await message.bot.send_message(
                user_id,
                f"✍️ <b>Adminga javob</b>\n\n{html.escape(message.text)}",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),
            )
        elif message.photo:
            await message.bot.send_photo(
                user_id,
                message.photo[-1].file_id,
                caption="✍️ <b>Adminga javob</b>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),
            )
        elif message.document:
            await message.bot.send_document(
                user_id,
                message.document.file_id,
                caption="✍️ <b>Adminga javob</b>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),
            )
        elif message.video:
            await message.bot.send_video(
                user_id,
                message.video.file_id,
                caption="✍️ <b>Adminga javob</b>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),
            )
        elif message.voice:
            await message.bot.send_voice(
                user_id,
                message.voice.file_id,
                caption="✍️ <b>Adminga javob</b>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✉️ Foydalanuvchiga javob berish", callback_data=f"support_reply:{message.from_user.id}")
                ]]),
            )
        await message.answer("✅ Javob foydalanuvchiga yuborildi.")
    except TelegramAPIError:
        await message.answer("Javobni foydalanuvchiga yuborib bo‘lmadi.")


@router.callback_query(F.data == "home")
async def home(callback: CallbackQuery):
    if is_admin(callback.from_user.id):
        await callback.message.answer("👑 Admin panel:", reply_markup=admin_menu())
    else:
        await callback.message.answer("🏠 Bosh menyu:", reply_markup=main_menu())
    await callback.answer()


@router.callback_query(F.data == "admin_home")
async def admin_home(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    await callback.message.answer("👑 <b>Admin panel</b>", reply_markup=admin_menu(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "admin_payments")
async def admin_payments(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    payments = await get_pending_payments()
    if not payments:
        await callback.message.answer("✅ Kutilayotgan to‘lovlar yo‘q.")
        await callback.answer()
        return
    await callback.message.answer(
        f"💳 <b>Kutilayotgan to‘lovlar:</b> {len(payments)}",
        parse_mode="HTML",
    )
    for payment in payments:
        text = (
            f"🧾 <b>To‘lov #{payment.id}</b>\n"
            f"👤 {html.escape(payment.user.full_name or 'Ko‘rsatilmagan')}\n"
            f"🔗 @{html.escape(payment.user.username or 'ko‘rsatilmagan')}\n"
            f"🆔 <code>{payment.user.telegram_id}</code>\n"
            f"🎓 Tarif: <b>{html.escape(payment.plan.title)}</b>\n"
            f"💰 Summa: <b>{payment.amount:,} so‘m</b>".replace(",", " ")
        )
        try:
            if payment.receipt_type == "document":
                await callback.message.answer_document(
                    payment.receipt_file_id,
                    caption=text,
                    parse_mode="HTML",
                    reply_markup=admin_payment_menu(payment.id),
                )
            else:
                await callback.message.answer_photo(
                    payment.receipt_file_id,
                    caption=text,
                    parse_mode="HTML",
                    reply_markup=admin_payment_menu(payment.id),
                )
        except TelegramAPIError:
            await callback.message.answer(
                text,
                parse_mode="HTML",
                reply_markup=admin_payment_menu(payment.id),
            )
    await callback.answer()


@router.callback_query(F.data.startswith("payapprove:"))
async def admin_approve_payment(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    payment_id = int(callback.data.split(":", 1)[1])
    approved = await approve_payment(payment_id)
    if not approved:
        await callback.answer("To‘lov topilmadi yoki allaqachon ko‘rilgan.", show_alert=True)
        return
    invite_text = ""
    configured_url = course_invite_url(approved["plan_title"])
    if configured_url:
        invite_text = f"\n\n🔐 Yopiq kanal havolasi:\n{configured_url}"
    try:
        channels = await get_channels() if not configured_url else []
        for channel in channels:
            if channel.plan.title.upper() == approved["plan_title"].upper():
                link = await callback.bot.create_chat_invite_link(
                    chat_id=int(channel.chat_id),
                    expire_date=timezone.now() + timedelta(seconds=channel.invite_expire_seconds),
                    member_limit=channel.invite_member_limit,
                    creates_join_request=False,
                )
                invite_text = f"\n\n🔐 Yopiq kanal havolasi:\n{link.invite_link}"
                break
    except (TelegramAPIError, ValueError):
        logger.warning("Yopiq kanal havolasi yaratilmadi.", exc_info=True)
        invite_text = "\n\n⚠️ Yopiq kanal havolasini hozir yaratib bo‘lmadi."
    try:
        await callback.bot.send_message(
            approved["user_id"],
            f"✅ To‘lovingiz tasdiqlandi!\n\n"
            f"🎓 {html.escape(approved['plan_title'])} tarifi faollashtirildi."
            f"{invite_text}",
            parse_mode="HTML",
        )
    except TelegramAPIError:
        logger.warning("To‘lov tasdiqlangani foydalanuvchiga yuborilmadi.", exc_info=True)
    await callback.message.answer(
        f"✅ To‘lov #{approved['payment_id']} tasdiqlandi va tarif faollashtirildi."
    )
    await callback.answer()


@router.callback_query(F.data.startswith("payreject:"))
async def admin_reject_payment(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    payment_id = int(callback.data.split(":", 1)[1])
    rejected = await reject_payment(payment_id)
    if not rejected:
        await callback.answer("To‘lov topilmadi yoki allaqachon ko‘rilgan.", show_alert=True)
        return
    try:
        await callback.bot.send_message(
            rejected["user_id"],
            f"❌ To‘lovingiz rad etildi.\n\n"
            f"🎓 Tarif: {html.escape(rejected['plan_title'])}",
            parse_mode="HTML",
        )
    except TelegramAPIError:
        logger.warning("Rad etish xabari yuborilmadi.", exc_info=True)
    await callback.message.answer(f"❌ To‘lov #{rejected['payment_id']} rad etildi.")
    await callback.answer()


@router.callback_query(F.data.startswith("videoapprove:"))
async def admin_approve_video(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    order_id = int(callback.data.split(":", 1)[1])
    result = await approve_video_order(order_id)
    if not result:
        await callback.answer("Buyurtma topilmadi yoki ko‘rilgan.", show_alert=True)
        return
    try:
        await callback.bot.send_message(
            result["user_id"],
            f"✅ AI video buyurtma #{result['order_id']} to‘lovi tasdiqlandi!\n"
            "Davomiylik: " + html.escape(result["duration"]) + "\n"
            "Endi ssenariy va materiallaringizni yuborishingiz mumkin.",
            parse_mode="HTML",
        )
    except TelegramAPIError:
        logger.warning("Video buyurtma tasdiqlanishi yuborilmadi.", exc_info=True)
    await callback.message.answer(f"✅ AI video buyurtma #{result['order_id']} tasdiqlandi.")
    await callback.answer()


@router.callback_query(F.data.startswith("adapprove:"))
async def admin_approve_ad(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    order_id = int(callback.data.split(":", 1)[1])
    result = await approve_ad_order(order_id)
    if not result:
        await callback.answer("Buyurtma topilmadi yoki ko‘rilgan.", show_alert=True)
        return
    try:
        await callback.bot.send_message(
            result["user_id"],
            f"✅ Reklama buyurtma #{result['order_id']} to‘lovi tasdiqlandi!\n"
            f"Paket: {html.escape(result['package'])}\n"
            "Reklama tafsilotlarini adminga yuborishingiz mumkin.",
            parse_mode="HTML",
        )
    except TelegramAPIError:
        logger.warning("Reklama buyurtma tasdiqlanishi yuborilmadi.", exc_info=True)
    await callback.message.answer(f"✅ Reklama buyurtma #{result['order_id']} tasdiqlandi.")
    await callback.answer()


@router.callback_query(F.data.startswith("videoreject:"))
async def admin_reject_video(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    order_id = int(callback.data.split(":", 1)[1])
    result = await reject_service_order("video", order_id)
    if not result:
        await callback.answer("Buyurtma topilmadi yoki ko‘rilgan.", show_alert=True)
        return
    await callback.bot.send_message(
        result["user_id"],
        f"❌ AI video buyurtma #{result['order_id']} rad etildi.",
    )
    await callback.message.answer(f"❌ AI video buyurtma #{result['order_id']} rad etildi.")
    await callback.answer()


@router.callback_query(F.data.startswith("adreject:"))
async def admin_reject_ad(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    order_id = int(callback.data.split(":", 1)[1])
    result = await reject_service_order("ad", order_id)
    if not result:
        await callback.answer("Buyurtma topilmadi yoki ko‘rilgan.", show_alert=True)
        return
    await callback.bot.send_message(
        result["user_id"],
        f"❌ Reklama buyurtma #{result['order_id']} rad etildi.",
    )
    await callback.message.answer(f"❌ Reklama buyurtma #{result['order_id']} rad etildi.")
    await callback.answer()


@router.callback_query(F.data.startswith("videodeliver:"))
async def admin_video_delivery_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    order_id = int(callback.data.split(":", 1)[1])
    await state.clear()
    await state.set_state(VideoDeliveryState.waiting_video)
    await state.update_data(order_id=order_id)
    await callback.message.answer(
        f"📤 <b>Video #{order_id} tayyor videoni</b>\n"
        "Yakuniy videoni shu chatga yuboring:",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(VideoDeliveryState.waiting_video, F.video)
async def admin_video_delivery(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    result = await deliver_video_order(int(data["order_id"]), message.video.file_id)
    await state.clear()
    if not result:
        await message.answer("Buyurtma topilmadi.")
        return
    try:
        await message.bot.send_video(
            result["user_id"],
            message.video.file_id,
            caption=f"🎬 <b>AI video buyurtma #{result['order_id']} tayyor!</b>",
            parse_mode="HTML",
        )
    except TelegramAPIError:
        await message.answer("Video topildi, lekin mijozga yuborilmadi.")
        return
    await message.answer("✅ Tayyor video mijozga yuborildi.")


@router.callback_query(F.data.startswith("walletapprove:"))
async def admin_approve_wallet(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    transaction_id = int(callback.data.split(":", 1)[1])
    result = await approve_wallet_transaction(transaction_id)
    if not result:
        await callback.answer("Ariza topilmadi yoki allaqachon ko‘rilgan.", show_alert=True)
        return
    try:
        await callback.bot.send_message(
            result["user_id"],
            f"✅ Hamyoningizga {result['amount']:,} so‘m qo‘shildi.".replace(",", " "),
        )
    except TelegramAPIError:
        logger.warning("Hamyon tasdiqlanishi foydalanuvchiga yuborilmadi.", exc_info=True)
    await callback.message.answer(f"✅ Hamyon arizasi #{result['transaction_id']} tasdiqlandi.")
    await callback.answer()


@router.callback_query(F.data.startswith("walletreject:"))
async def admin_reject_wallet(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    transaction_id = int(callback.data.split(":", 1)[1])
    result = await reject_wallet_transaction(transaction_id)
    if not result:
        await callback.answer("Ariza topilmadi yoki allaqachon ko‘rilgan.", show_alert=True)
        return
    try:
        await callback.bot.send_message(
            result["user_id"],
            f"❌ {result['amount']:,} so‘mli hamyon to‘ldirish cheki rad etildi.".replace(",", " "),
        )
    except TelegramAPIError:
        logger.warning("Hamyon rad etilishi foydalanuvchiga yuborilmadi.", exc_info=True)
    await callback.message.answer(f"❌ Hamyon arizasi #{result['transaction_id']} rad etildi.")
    await callback.answer()


@router.callback_query(F.data == "admin_users")
async def admin_users(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    users = await get_users()
    if not users:
        await callback.message.answer("Foydalanuvchilar hali yo‘q.")
    else:
        lines = ["👥 <b>Foydalanuvchilar</b>\n"]
        for user in users:
            plan = user.active_plan.title if user.active_plan else "Yo‘q"
            username = f"@{user.username}" if user.username else "yo‘q"
            lines.append(
                f"• {html.escape(user.full_name or 'Nomsiz')} | {username}\n"
                f"  ID: <code>{user.telegram_id}</code> | {html.escape(plan)} | "
                f"💰 {user.balance:,} so‘m".replace(",", " ")
            )
        await callback.message.answer("\n".join(lines), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    users_count, by_plan, pending, approved, total, today_total = await get_platform_stats()
    await callback.message.answer(
        "📊 <b>STATISTIKA</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{users_count}</b>\n"
        f"🥉 START: <b>{by_plan['START']}</b>\n"
        f"🥈 PLUS: <b>{by_plan['PLUS']}</b>\n"
        f"👑 PREMIUM: <b>{by_plan['PREMIUM']}</b>\n"
        f"⏳ Kutilayotgan: <b>{pending}</b>\n"
        f"✅ Tasdiqlangan: <b>{approved}</b>\n"
        f"💰 Umumiy tushum: <b>{total:,} so‘m</b>\n".replace(",", " ")
        + f"📅 Bugungi tushum: <b>{today_total:,} so‘m</b>".replace(",", " "),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin_plans")
async def admin_plans(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    plans = await get_all_plans()
    if not plans:
        await callback.message.answer("Tariflar topilmadi.")
    else:
        lines = ["🎓 <b>Tariflar</b>\n"]
        keyboard = []
        for plan in plans:
            status = "Faol" if plan.is_active else "Nofaol"
            lines.append(
                f"• {html.escape(plan.title)} — {plan.price:,} so‘m — {status}".replace(",", " ")
            )
            keyboard.append([
                InlineKeyboardButton(
                    text=f"{'Faolsizlantirish' if plan.is_active else 'Faollashtirish'} · {plan.title}",
                    callback_data=f"plantoggle:{plan.id}",
                )
            ])
        keyboard.append([InlineKeyboardButton(text="🔙 Admin panel", callback_data="admin_home")])
        await callback.message.answer(
            "\n".join(lines),
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("plantoggle:"))
async def admin_toggle_plan(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    plan_id = int(callback.data.split(":", 1)[1])
    plan = await toggle_plan(plan_id)
    if not plan:
        await callback.answer("Tarif topilmadi.", show_alert=True)
        return
    await callback.answer(
        f"{plan.title} {'faollashtirildi' if plan.is_active else 'faolsizlantirildi'}.",
        show_alert=True,
    )


@router.callback_query(F.data == "admin_card")
async def admin_card(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    card = await get_card()
    current = "Hozircha sozlanmagan"
    owner = "Hozircha sozlanmagan"
    if card:
        current = card.card_number
        owner = card.card_owner
    await state.clear()
    await state.set_state(CardState.waiting_number)
    await callback.message.answer(
        "💳 <b>Karta sozlamalari</b>\n\n"
        f"Hozirgi karta: <code>{html.escape(current)}</code>\n"
        f"Karta egasi: <b>{html.escape(owner)}</b>\n\n"
        "Yangi karta raqamini yuboring:",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(CardState.waiting_number)
async def card_number(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    number = (message.text or "").strip()
    if not number:
        await message.answer("Karta raqami bo‘sh bo‘lishi mumkin emas.")
        return
    await state.update_data(card_number=number)
    await state.set_state(CardState.waiting_owner)
    await message.answer("Karta egasining ismini yuboring:")


@router.message(CardState.waiting_owner)
async def card_owner(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    owner = (message.text or "").strip()
    if not owner:
        await message.answer("Karta egasi bo‘sh bo‘lishi mumkin emas.")
        return
    await update_card(data["card_number"], owner)
    await state.clear()
    await message.answer("✅ Karta sozlamalari saqlandi.", reply_markup=admin_menu())


@router.callback_query(F.data == "admin_broadcast")
async def admin_broadcast_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    await state.clear()
    await state.set_state(BroadcastState.waiting_content)
    await callback.message.answer(
        "📢 Barcha foydalanuvchilarga yuboriladigan matn, rasm yoki videoni yuboring:"
    )
    await callback.answer()


@router.message(BroadcastState.waiting_content, F.text)
async def broadcast_text(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    await state.update_data(kind="text", text=message.text or "")
    await state.set_state(BroadcastState.waiting_confirm)
    await message.answer(
        "📢 Xabar yuborishni tasdiqlaysizmi?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="broadcast_send")],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="broadcast_cancel")],
        ]),
    )


@router.message(BroadcastState.waiting_content, F.photo)
async def broadcast_photo(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    await state.update_data(
        kind="photo",
        file_id=message.photo[-1].file_id,
        text=message.caption or "",
    )
    await state.set_state(BroadcastState.waiting_confirm)
    await message.answer(
        "📢 Rasmli xabarni yuborishni tasdiqlaysizmi?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="broadcast_send")],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="broadcast_cancel")],
        ]),
    )


@router.message(BroadcastState.waiting_content, F.video)
async def broadcast_video(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    await state.update_data(
        kind="video",
        file_id=message.video.file_id,
        text=message.caption or "",
    )
    await state.set_state(BroadcastState.waiting_confirm)
    await message.answer(
        "📢 Video xabarni yuborishni tasdiqlaysizmi?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="broadcast_send")],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="broadcast_cancel")],
        ]),
    )


@router.callback_query(F.data == "broadcast_cancel")
async def broadcast_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("❌ Xabar yuborish bekor qilindi.", reply_markup=admin_menu())
    await callback.answer()


@router.callback_query(F.data == "broadcast_send")
async def broadcast_send(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    data = await state.get_data()
    users = await get_users(limit=10000)
    sent = 0
    failed = 0
    for user in users:
        try:
            if data.get("kind") == "photo":
                await callback.bot.send_photo(
                    user.telegram_id,
                    data["file_id"],
                    caption=data.get("text", ""),
                )
            elif data.get("kind") == "video":
                await callback.bot.send_video(
                    user.telegram_id,
                    data["file_id"],
                    caption=data.get("text", ""),
                )
            else:
                await callback.bot.send_message(user.telegram_id, data.get("text", ""))
        except TelegramAPIError:
            failed += 1
        else:
            sent += 1
    await state.clear()
    await callback.message.answer(
        f"📢 Xabar yuborildi.\n✅ Muvaffaqiyatli: {sent}\n❌ Yuborilmagan: {failed}",
        reply_markup=admin_menu(),
    )
    await callback.answer()


@router.callback_query(F.data == "admin_video_orders")
async def admin_video_orders(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    orders = await database_sync_to_async(list)(
        VideoOrder.objects.filter(status="pending").select_related("user").order_by("-created_at")
    )
    if not orders:
        await callback.message.answer("🎬 Kutilayotgan AI video buyurtmalar yo‘q.")
        await callback.answer()
        return
    for order in orders:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"videoapprove:{order.id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"videoreject:{order.id}"),
        ], [
            InlineKeyboardButton(text="📤 Tayyor videoni yuborish", callback_data=f"videodeliver:{order.id}"),
        ]])
        text = (
            f"🎬 <b>AI video buyurtma #{order.id}</b>\n"
            f"Davomiylik: {html.escape(order.duration_label)}\n"
            f"Summa: {order.price:,} so‘m\n"
            f"Foydalanuvchi: {html.escape(order.user.full_name or 'Noma’lum')}\n"
            f"Telegram ID: <code>{order.user.telegram_id}</code>"
        )
        if order.brief:
            text += f"\n\nTafsilot:\n{html.escape(order.brief[:800])}"
        if order.receipt_file_id:
            try:
                if order.receipt_type == "document":
                    await callback.message.answer_document(order.receipt_file_id, caption=text, parse_mode="HTML", reply_markup=keyboard)
                else:
                    await callback.message.answer_photo(order.receipt_file_id, caption=text, parse_mode="HTML", reply_markup=keyboard)
            except TelegramAPIError:
                await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
        else:
            await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "admin_ad_orders")
async def admin_ad_orders(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    orders = await database_sync_to_async(list)(
        AdOrder.objects.filter(status="pending").select_related("user").order_by("-created_at")
    )
    if not orders:
        await callback.message.answer("📣 Kutilayotgan reklama buyurtmalar yo‘q.")
        await callback.answer()
        return
    for order in orders:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"adapprove:{order.id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"adreject:{order.id}"),
        ]])
        text = (
            f"📣 <b>Reklama buyurtma #{order.id}</b>\n"
            f"Paket: {html.escape(order.package_name)}\n"
            f"Summa: {order.price:,} so‘m\n"
            f"Foydalanuvchi: {html.escape(order.user.full_name or 'Noma’lum')}\n"
            f"Telegram ID: <code>{order.user.telegram_id}</code>"
        )
        if order.details:
            text += f"\n\nTafsilot:\n{html.escape(order.details[:800])}"
        if order.receipt_file_id:
            try:
                if order.receipt_type == "document":
                    await callback.message.answer_document(order.receipt_file_id, caption=text, parse_mode="HTML", reply_markup=keyboard)
                else:
                    await callback.message.answer_photo(order.receipt_file_id, caption=text, parse_mode="HTML", reply_markup=keyboard)
            except TelegramAPIError:
                await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
        else:
            await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "admin_channels")
async def admin_channels(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    channels = await get_channels()
    lines = ["🔐 <b>Kurs kanallari</b>\n"]
    if channels:
        for channel in channels:
            lines.append(
                f"• {html.escape(channel.plan.title)} — {html.escape(channel.name)} "
                f"(ID: <code>{html.escape(channel.chat_id)}</code>)"
            )
    else:
        lines.append("Hozircha kanal ulanmagan.")
    lines.extend([
        "",
        "<b>➕ Yangi kanal ulash:</b>",
        "1. Yopiq kanalingizga botni administrator qiling.",
        "2. Botga <code>/setchannel PREMIUM</code> yuboring.",
        "3. Kanal ichidagi bitta postni botga forward qiling.",
        "Shundan keyin bot kanalni tarifga avtomatik bog‘laydi.",
    ])
    await callback.message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=admin_menu(),
    )
    await callback.answer()


@router.message(Command("setchannel"))
async def start_course_channel_setup(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("Ruxsat yo‘q.")
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer(
            "Tarif nomini ko‘rsating. Masalan: <code>/setchannel PREMIUM</code>",
            parse_mode="HTML",
        )
        return
    plan_title = parts[1].strip()
    plans = await get_all_plans()
    plan = next(
        (item for item in plans if item.title.casefold() == plan_title.casefold()),
        None,
    )
    if not plan:
        await message.answer("Bunday tarif topilmadi. START, PLUS yoki PREMIUM deb yozing.")
        return
    await state.update_data(channel_plan_title=plan.title)
    await state.set_state(ChannelSetupState.waiting_channel_post)
    await message.answer(
        f"✅ <b>{html.escape(plan.title)}</b> tarifi tanlandi.\n\n"
        "Endi yopiq kanalingiz ichidagi bitta postni shu botga forward qiling.\n"
        "Bot kanalni aniqlaydi va tarifga ulaydi. Bot kanalda administrator "
        "bo‘lishi hamda yangi taklif havolalari yaratish huquqiga ega bo‘lishi kerak.",
        parse_mode="HTML",
    )


@router.message(ChannelSetupState.waiting_channel_post)
async def finish_course_channel_setup(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        await message.answer("Ruxsat yo‘q.")
        return
    origin = getattr(message, "forward_origin", None)
    origin_type = getattr(origin, "type", None)
    channel_chat = getattr(origin, "chat", None)
    if origin_type != "channel" or channel_chat is None:
        await message.answer(
            "Kanal ichidagi postni forward qiling. Oddiy matn yoki kanal havolasi yetarli emas."
        )
        return

    try:
        bot_user = await message.bot.get_me()
        bot_member = await message.bot.get_chat_member(
            chat_id=channel_chat.id,
            user_id=bot_user.id,
        )
        status = getattr(bot_member.status, "value", bot_member.status)
        can_invite = (
            status == "creator"
            or (
                status == "administrator"
                and bool(getattr(bot_member, "can_invite_users", False))
            )
        )
        if not can_invite:
            await message.answer(
                "⚠️ Bot kanalda administrator emas yoki taklif havolasi yaratish "
                "huquqi yo‘q. Botga administrator huquqini va “Invite users” "
                "ruxsatini bering, keyin postni qayta forward qiling."
            )
            return
    except TelegramAPIError:
        logger.warning("Kurs kanalidagi bot huquqlari tekshirilmadi.", exc_info=True)
        await message.answer(
            "⚠️ Kanalni tekshira olmadim. Bot kanalga qo‘shilganini va "
            "administrator ekanini tekshiring."
        )
        return

    data = await state.get_data()
    plan_title = data.get("channel_plan_title")
    saved = await save_course_channel(
        plan_title,
        channel_chat.id,
        getattr(channel_chat, "title", "") or "",
    )
    if not saved:
        await state.clear()
        await message.answer("Tarif topilmadi. /setchannel PREMIUM buyrug‘ini qayta yuboring.")
        return
    await state.clear()
    await message.answer(
        f"✅ <b>Kanal muvaffaqiyatli ulandi!</b>\n\n"
        f"🎓 Tarif: <b>{html.escape(saved['plan_title'])}</b>\n"
        f"🔐 Kanal: <b>{html.escape(saved['channel_name'])}</b>\n\n"
        "Endi foydalanuvchi “📚 Mening darslarim” tugmasini bosganda, "
        "bot unga shaxsiy kanal havolasini yuboradi.",
        parse_mode="HTML",
    )


@router.callback_query(F.data == "admin_lessons")
async def admin_lessons(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    await callback.message.answer(
        "📚 Darslarni qo‘shish, tahrirlash va tariflarga ochiq qilish "
        "Django Admin → Lessons bo‘limida bajariladi.",
        reply_markup=admin_menu(),
    )
    await callback.answer()


@router.callback_query(F.data == "admin_premium")
async def admin_premium(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    requests = await get_premium_requests()
    if not requests:
        await callback.message.answer("💎 Premium murojaatlar yo‘q.")
    else:
        lines = ["💎 <b>Premium murojaatlar</b>\n"]
        for request in requests:
            lines.append(
                f"• #{request.id} — {html.escape(request.service_type)} — "
                f"{html.escape(request.user.full_name or str(request.user.telegram_id))} "
                f"(<code>{request.user.telegram_id}</code>) — {request.status}"
            )
        await callback.message.answer("\n".join(lines), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "admin_settings")
async def admin_settings(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return
    ids = configured_admin_ids()
    text = "⚙️ <b>Bot sozlamalari</b>\n\n"
    text += "Admin ID: " + (", ".join(str(item) for item in ids) if ids else "Sozlanmagan")
    text += "\n\nBoshqa sozlamalar Django Admin va .env orqali boshqariladi."
    await callback.message.answer(text, parse_mode="HTML", reply_markup=admin_menu())
    await callback.answer()


@router.message()
async def fallback(message: Message):
    await message.answer(
        "🤖 Menyudagi tugmalardan foydalaning yoki /start buyrug‘ini yuboring.",
        reply_markup=admin_menu() if is_admin(message.from_user.id) else main_menu(),
    )
