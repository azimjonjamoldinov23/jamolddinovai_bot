"""Safe async bridge for Django ORM calls made by the Telegram bot.

The bot is a long-running asyncio process, not a Django request/response cycle.
Explicitly close stale connections before each ORM operation and release the
connection afterwards so a remote PostgreSQL idle timeout cannot poison the
next update.
"""
from functools import wraps

from asgiref.sync import sync_to_async
from django.db import close_old_connections


def database_sync_to_async(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        close_old_connections()
        try:
            return func(*args, **kwargs)
        finally:
            close_old_connections()

    return sync_to_async(wrapped)
