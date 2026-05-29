from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field

import aiohttp

import config


@dataclass
class GiphyService:
    api_key: str = config.GIPHY_API_KEY
    max_per_user_hour: int = config.GIPHY_MAX_PER_USER_HOUR
    max_global_hour: int = config.GIPHY_MAX_GLOBAL_HOUR
    _user_timestamps: dict[int, list[float]] = field(default_factory=lambda: defaultdict(list))
    _global_timestamps: list[float] = field(default_factory=list)
    _correct_counters: dict[int, int] = field(default_factory=lambda: defaultdict(int))

    def _prune(self, timestamps: list[float], now: float) -> list[float]:
        return [ts for ts in timestamps if now - ts < 3600]

    def can_send(self, chat_id: int) -> bool:
        if not self.api_key:
            return False
        now = time.time()
        self._global_timestamps[:] = self._prune(self._global_timestamps, now)
        user_ts = self._prune(self._user_timestamps[chat_id], now)
        self._user_timestamps[chat_id] = user_ts
        if len(user_ts) >= self.max_per_user_hour:
            return False
        if len(self._global_timestamps) >= self.max_global_hour:
            return False
        return True

    def record_send(self, chat_id: int) -> None:
        now = time.time()
        self._user_timestamps[chat_id].append(now)
        self._global_timestamps.append(now)

    def should_send_on_correct(self, chat_id: int) -> bool:
        if "sometimes" not in config.GIPHY_SEND_ON:
            return False
        self._correct_counters[chat_id] += 1
        return self._correct_counters[chat_id] % 5 == 0

    def reset_correct_counter(self, chat_id: int) -> None:
        self._correct_counters[chat_id] = 0

    async def fetch_gif_url(self, query: str) -> str | None:
        if not self.api_key:
            return None
        url = "https://api.giphy.com/v1/gifs/search"
        params = {"api_key": self.api_key, "q": query, "limit": 1, "rating": "g"}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status != 200:
                        return None
                    data = await resp.json()
                    items = data.get("data", [])
                    if not items:
                        return None
                    images = items[0].get("images", {})
                    return images.get("downsized", {}).get("url") or images.get("original", {}).get("url")
        except (aiohttp.ClientError, TimeoutError):
            return None

    async def maybe_send(
        self,
        bot,
        chat_id: int,
        event: str,
        score_percent: float | None = None,
    ) -> None:
        if "finish" in config.GIPHY_SEND_ON and event == "finish":
            query = "celebration" if (score_percent or 0) >= 80 else "study motivation"
        elif event == "correct":
            if not self.should_send_on_correct(chat_id):
                return
            query = "thumbs up"
        else:
            return

        if not self.can_send(chat_id):
            return

        gif_url = await self.fetch_gif_url(query)
        if not gif_url:
            return

        try:
            await bot.send_animation(chat_id, gif_url)
            self.record_send(chat_id)
        except Exception:
            return
