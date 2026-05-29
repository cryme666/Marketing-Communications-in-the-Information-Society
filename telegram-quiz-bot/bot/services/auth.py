from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message, TelegramObject

import config
from database.db import Database


class AuthService:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def get_role(self, chat_id: int | str) -> str:
        return await self.db.get_user_role(str(chat_id), config.SUPERADMIN_CHAT_IDS)

    async def is_admin(self, chat_id: int | str) -> bool:
        return await self.db.is_admin(str(chat_id), config.SUPERADMIN_CHAT_IDS)

    async def is_superadmin(self, chat_id: int | str) -> bool:
        return await self.db.is_superadmin(str(chat_id), config.SUPERADMIN_CHAT_IDS)


class AdminFilter(BaseFilter):
    def __init__(self, auth: AuthService) -> None:
        self.auth = auth

    async def __call__(self, event: TelegramObject) -> bool:
        user = getattr(event, "from_user", None)
        if user is None:
            return False
        return await self.auth.is_admin(user.id)


class SuperAdminFilter(BaseFilter):
    def __init__(self, auth: AuthService) -> None:
        self.auth = auth

    async def __call__(self, event: TelegramObject) -> bool:
        user = getattr(event, "from_user", None)
        if user is None:
            return False
        return await self.auth.is_superadmin(user.id)


async def require_admin_message(message: Message, auth: AuthService) -> bool:
    if message.from_user is None:
        return False
    if await auth.is_admin(message.from_user.id):
        return True
    await message.answer("Ця команда доступна лише адміністраторам.")
    return False
