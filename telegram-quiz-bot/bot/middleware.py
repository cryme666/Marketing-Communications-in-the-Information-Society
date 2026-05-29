from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from bot.bot_manager import BotManager
from bot.services.auth import AuthService
from bot.services.giphy import GiphyService


class BotManagerMiddleware(BaseMiddleware):
    def __init__(
        self,
        bot_manager: BotManager,
        auth: AuthService,
        giphy: GiphyService,
    ) -> None:
        self.bot_manager = bot_manager
        self.auth = auth
        self.giphy = giphy

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        data["bot_manager"] = self.bot_manager
        data["auth"] = self.auth
        data["giphy"] = self.giphy
        return await handler(event, data)
