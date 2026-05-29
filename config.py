import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

DEFAULT_LOCAL_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)


def _parse_csv_values(raw: str) -> tuple[str, ...]:
    values = [
        item.strip().rstrip("/")
        for item in raw.split(",")
        if item.strip()
    ]
    return tuple(values)


def _dedupe_preserve_order(values: tuple[str, ...]) -> tuple[str, ...]:
    seen = set()
    unique = []
    for value in values:
        if value not in seen:
            seen.add(value)
            unique.append(value)
    return tuple(unique)


@dataclass(frozen=True)
class Settings:
    app_name: str
    environment: str
    log_level: str
    frontend_origins: tuple[str, ...]
    cors_allow_origin_regex: str | None
    websocket_price_interval_seconds: int
    required_env_vars: tuple[str, ...] = (
        "SUPABASE_URL",
        "SUPABASE_KEY",
        "JWT_SECRET",
    )
    optional_env_vars: tuple[str, ...] = (
        "OPENROUTER_API_KEY",
        "GMAIL_EMAIL",
        "GMAIL_APP_PASSWORD",
        "GROWW_API_KEY",
        "GROWW_API_SECRET",
    )

    @classmethod
    def from_env(cls) -> "Settings":
        environment = os.getenv("APP_ENV", "development").strip().lower()

        origins_raw = (
            os.getenv("FRONTEND_ORIGINS")
            or os.getenv("FRONTEND_ORIGIN")
            or ""
        ).strip()

        configured_origins = (
            _parse_csv_values(origins_raw)
            if origins_raw
            else tuple()
        )

        frontend_origins = _dedupe_preserve_order(
            DEFAULT_LOCAL_ORIGINS + configured_origins
        )

        interval_raw = os.getenv("WEBSOCKET_PRICE_INTERVAL_SECONDS", "5")
        try:
            websocket_interval = int(interval_raw)
        except ValueError:
            websocket_interval = 5

        if websocket_interval < 1:
            websocket_interval = 1

        origin_regex = os.getenv("CORS_ALLOW_ORIGIN_REGEX", "").strip() or None

        return cls(
            app_name=os.getenv("APP_NAME", "TradeCatchr API"),
            environment=environment,
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            frontend_origins=frontend_origins,
            cors_allow_origin_regex=origin_regex,
            websocket_price_interval_seconds=websocket_interval,
        )

    def missing_required_env(self) -> list[str]:
        return [
            key for key in self.required_env_vars
            if not os.getenv(key)
        ]

    def missing_optional_env(self) -> list[str]:
        return [
            key for key in self.optional_env_vars
            if not os.getenv(key)
        ]