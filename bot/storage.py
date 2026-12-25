"""PostgreSQL-backed FSM storage for the long-running Telegram bot."""

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, StorageKey, StateType
from django.db import transaction

from academy.models import BotFSMState
from bot.db import database_sync_to_async


def _make_storage_key(key: StorageKey) -> str:
    identity = [
        key.bot_id,
        key.chat_id,
        key.user_id,
        key.thread_id,
        key.business_connection_id,
        key.destiny,
    ]
    payload = json.dumps(identity, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@database_sync_to_async
def _get_state(storage_key: str) -> str | None:
    row = BotFSMState.objects.filter(pk=storage_key).only("state").first()
    return row.state if row else None


@database_sync_to_async
def _set_state(storage_key: str, state_value: str | None) -> None:
    with transaction.atomic():
        row = BotFSMState.objects.select_for_update().filter(pk=storage_key).first()
        if row is None:
            if state_value is not None:
                BotFSMState.objects.create(key=storage_key, state=state_value, data={})
            return

        row.state = state_value
        if row.state is None and not row.data:
            row.delete()
        else:
            row.save(update_fields=["state", "updated_at"])


@database_sync_to_async
def _get_data(storage_key: str) -> dict[str, Any]:
    row = BotFSMState.objects.filter(pk=storage_key).only("data").first()
    return dict(row.data or {}) if row else {}


@database_sync_to_async
def _set_data(storage_key: str, data: dict[str, Any]) -> None:
    with transaction.atomic():
        row = BotFSMState.objects.select_for_update().filter(pk=storage_key).first()
        if row is None:
            if data:
                BotFSMState.objects.create(key=storage_key, state=None, data=data)
            return

        row.data = data
        if row.state is None and not row.data:
            row.delete()
        else:
            row.save(update_fields=["data", "updated_at"])


@database_sync_to_async
def _update_data(storage_key: str, data: dict[str, Any]) -> dict[str, Any]:
    with transaction.atomic():
        row, _ = BotFSMState.objects.select_for_update().get_or_create(
            key=storage_key,
            defaults={"state": None, "data": {}},
        )
        merged = dict(row.data or {})
        merged.update(data)
        row.data = merged
        row.save(update_fields=["data", "updated_at"])
        return dict(merged)


class PersistentDjangoStorage(BaseStorage):
    """Stores aiogram states and conversation data in the existing Neon DB."""

    async def set_state(self, key: StorageKey, state: StateType = None) -> None:
        value = state.state if isinstance(state, State) else state
        await _set_state(_make_storage_key(key), value)

    async def get_state(self, key: StorageKey) -> str | None:
        return await _get_state(_make_storage_key(key))

    async def set_data(self, key: StorageKey, data: Mapping[str, Any]) -> None:
        if not isinstance(data, Mapping):
            raise TypeError(f"FSM data must be mapping, got {type(data).__name__}")
        await _set_data(_make_storage_key(key), dict(data))

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        return await _get_data(_make_storage_key(key))

    async def update_data(
        self,
        key: StorageKey,
        data: Mapping[str, Any],
    ) -> dict[str, Any]:
        if not isinstance(data, Mapping):
            raise TypeError(f"FSM data must be mapping, got {type(data).__name__}")
        return await _update_data(_make_storage_key(key), dict(data))

    async def close(self) -> None:
        return None
