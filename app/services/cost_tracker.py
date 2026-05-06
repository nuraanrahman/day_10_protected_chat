import logging
from datetime import date

logger = logging.getLogger(__name__)

# Each user can use this many tokens per day before being blocked.
# NOTE: In-memory works fine with one server process. In production with
# multiple servers you'd use Redis so all processes share one counter.
DAILY_LIMIT = 50_000


class CostTracker:
    def __init__(self):
        # Tracks token usage per user for today.
        # Example: {"alice": {"tokens": 1200, "date": date(2026, 5, 4)}}
        self.usage = {}

    def record_usage(self, user_id: str, tokens: int):
        """Add `tokens` to this user's running total for today."""
        today = date.today()

        # First time seeing this user, or it's a new day — start fresh.
        if user_id not in self.usage or self.usage[user_id]["date"] != today:
            self.usage[user_id] = {"tokens": 0, "date": today}

        self.usage[user_id]["tokens"] += tokens

        logger.info("cost_recorded", extra={
            "event": "cost_recorded",
            "user_id": user_id,
            "tokens_added": tokens,
            "tokens_today": self.usage[user_id]["tokens"],
        })

    def get_usage(self, user_id: str) -> int:
        """Return how many tokens this user has spent today."""
        today = date.today()
        if user_id not in self.usage or self.usage[user_id]["date"] != today:
            return 0
        return self.usage[user_id]["tokens"]

    def is_over_budget(self, user_id: str) -> bool:
        """Return True if the user has hit their daily limit."""
        return self.get_usage(user_id) >= DAILY_LIMIT
