from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)


def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎓 AI kursga yozilish"), KeyboardButton(text="📚 Mening darslarim")],
            [KeyboardButton(text="🎬 AI video buyurtma"), KeyboardButton(text="📣 Reklama berish")],
            [KeyboardButton(text="👤 Shaxsiy kabinet"), KeyboardButton(text="💰 Hamyonim")],
            [KeyboardButton(text="💎 Premium xizmatlar"), KeyboardButton(text="🎁 Referal")],
            [KeyboardButton(text="✍️ Adminga yozish")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Kerakli bo'limni tanlang…",
    )


def course_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎓 Tariflarni ko'rish", callback_data="plans")],
        [InlineKeyboardButton(text="📖 Kurs qanday o'tiladi?", callback_data="how_course")],
        [InlineKeyboardButton(text="🎬 Kurs darslaridan lavhalar", callback_data="previews")],
        [InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")],
    ])


def plans_menu(plans):
    icons = {"START": "🥉", "PLUS": "🥈", "PREMIUM": "👑"}
    buttons = []
    for plan in plans:
        title = plan.title.strip()
        icon = icons.get(title.upper(), "🎓")
        price = f"{plan.price:,}".replace(",", " ")
        buttons.append([
            InlineKeyboardButton(
                text=f"{icon} {title} — {price} so'm",
                callback_data=f"plan:{plan.id}",
            )
        ])
    buttons.append([
        InlineKeyboardButton(text="📖 Kurs qanday o'tiladi?", callback_data="how_course"),
        InlineKeyboardButton(text="🎬 Kurs darslaridan lavhalar", callback_data="previews"),
    ])
    buttons.append([InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="home")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def plan_detail_menu(plan_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Tarifni sotib olish", callback_data=f"purchase:{plan_id}")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="plans")],
    ])


def plan_payment_menu(plan_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Karta raqamini nusxalash", callback_data=f"card:{plan_id}")],
        [InlineKeyboardButton(text="🧾 To‘lov chekini yuborish", callback_data=f"buy:{plan_id}")],
        [InlineKeyboardButton(text="💰 Hamyonni to'ldirish", callback_data=f"wallet_topup:{plan_id}")],
        [InlineKeyboardButton(text="✅ Hamyon orqali sotib olish", callback_data=f"wallet_buy:{plan_id}")],
        [InlineKeyboardButton(text="🔙 Orqaga", callback_data="plans")],
    ])


def admin_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 To‘lovlar", callback_data="admin_payments"),
         InlineKeyboardButton(text="👥 O‘quvchilar", callback_data="admin_students")],
        [InlineKeyboardButton(text="🎓 Tariflar", callback_data="admin_courses"),
         InlineKeyboardButton(text="📚 Darslar", callback_data="admin_lessons")],
        [InlineKeyboardButton(text="💰 Hamyon", callback_data="admin_wallet"),
         InlineKeyboardButton(text="📊 Statistika", callback_data="admin_stats")],
        [InlineKeyboardButton(text="📢 Xabarlar", callback_data="admin_broadcast"),
         InlineKeyboardButton(text="🔐 Kanallar", callback_data="admin_channels")],
        [InlineKeyboardButton(text="💎 Premium", callback_data="admin_premium"),
         InlineKeyboardButton(text="⚙️ Sozlamalar", callback_data="admin_settings")],
        [InlineKeyboardButton(text="🎬 AI video buyurtmalar", callback_data="admin_video_orders"),
         InlineKeyboardButton(text="📣 Reklama buyurtmalar", callback_data="admin_ad_orders")],
    ])


def admin_payment_menu(payment_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"payapprove:{payment_id}")],
        [InlineKeyboardButton(text="❌ Rad etish", callback_data=f"payreject:{payment_id}")],
        [InlineKeyboardButton(text="🔙 Admin panel", callback_data="admin_home")],
    ])
