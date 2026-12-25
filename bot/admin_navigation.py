import os
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup

ADMIN_PANELS = {}
ADMIN_STATES = {}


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


def is_admin(user_id):
    return user_id in configured_admin_ids()


def remember_panel(user_id, state):
    ADMIN_STATES[user_id] = state


def get_panel_state(user_id):
    return ADMIN_STATES.get(user_id, "main_menu")


async def render_panel(callback, text, keyboard, state="main_menu", parse_mode="HTML"):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q.", show_alert=True)
        return False
    remember_panel(callback.from_user.id, state)
    try:
        await callback.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode=parse_mode,
        )
    except TelegramBadRequest as exc:
        message = str(exc).lower()
        if "message is not modified" in message:
            return True
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        await callback.message.answer(text, reply_markup=keyboard, parse_mode=parse_mode)
    return True


