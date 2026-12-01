"""الإعدادات المركزية للخادم — تُقرأ من متغيرات البيئة فقط (لا أسرار داخل الشيفرة)."""
from __future__ import annotations
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    # Load the project-local .env regardless of the current working directory.
    load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)
except ImportError:
    pass
from dataclasses import dataclass, field

_ROOT_DIR = Path(__file__).resolve().parents[2]


def _b(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    env: str = field(default_factory=lambda: os.getenv("APP_ENV", "production"))
    # مصدر البيانات: file (ملف نموذج البيانات المعتمد) أو hana (SAP HANA للقراءة فقط)
    data_source: str = field(default_factory=lambda: os.getenv("DATA_SOURCE", "file"))
    data_file: str = field(default_factory=lambda: os.getenv("DATA_FILE", str(_ROOT_DIR / "site/data/oga-2026-10.js")))
    semantic_file: str = field(default_factory=lambda: os.getenv("SEMANTIC_FILE", str(_ROOT_DIR / "backend/semantic/semantic_layer.json")))
    hana_host: str = field(default_factory=lambda: os.getenv("HANA_HOST", ""))
    hana_port: int = field(default_factory=lambda: int(os.getenv("HANA_PORT", "30015")))
    hana_user: str = field(default_factory=lambda: os.getenv("HANA_USER", ""))
    hana_password: str = field(default_factory=lambda: os.getenv("HANA_PASSWORD", ""))
    hana_schema: str = field(default_factory=lambda: os.getenv("HANA_SCHEMA", "GDC_ANALYTICS"))
    hana_encrypt: bool = field(default_factory=lambda: _b("HANA_ENCRYPT", True))
    # المصادقة: oidc (JWT من مزوّد الدخول الموحّد) أو header (وكيل عكسي موثوق) أو dev (تطوير فقط)
    auth_mode: str = field(default_factory=lambda: os.getenv("AUTH_MODE", "oidc"))
    oidc_issuer: str = field(default_factory=lambda: os.getenv("OIDC_ISSUER", ""))
    oidc_audience: str = field(default_factory=lambda: os.getenv("OIDC_AUDIENCE", ""))
    oidc_jwks_url: str = field(default_factory=lambda: os.getenv("OIDC_JWKS_URL", ""))
    oidc_role_claim: str = field(default_factory=lambda: os.getenv("OIDC_ROLE_CLAIM", "roles"))
    oidc_entity_claim: str = field(default_factory=lambda: os.getenv("OIDC_ENTITY_CLAIM", "oga_entities"))
    exec_role: str = field(default_factory=lambda: os.getenv("EXEC_ROLE", "OGA_EXECUTIVE"))
    approver_role: str = field(default_factory=lambda: os.getenv("APPROVER_ROLE", "OGA_APPROVER"))
    entity_role: str = field(default_factory=lambda: os.getenv("ENTITY_ROLE", "OGA_ENTITY_USER"))
    trusted_proxies: tuple = field(default_factory=lambda: tuple(x.strip() for x in os.getenv("TRUSTED_PROXIES", "127.0.0.1").split(",") if x.strip()))
    # الذكاء الاصطناعي: none | claude | openai_compatible
    claude_api_key: str = field(default_factory=lambda: os.getenv("CLAUDE_API_KEY", ""))
    claude_model: str = field(default_factory=lambda: os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5"))
    ai_provider: str = field(default_factory=lambda: os.getenv("AI_PROVIDER", "none"))
    ai_base_url: str = field(default_factory=lambda: os.getenv("AI_BASE_URL", ""))
    ai_api_key: str = field(default_factory=lambda: os.getenv("AI_API_KEY", ""))
    ai_model: str = field(default_factory=lambda: os.getenv("AI_MODEL", ""))
    ai_timeout: float = field(default_factory=lambda: float(os.getenv("AI_TIMEOUT_SECONDS", "20")))
    ai_max_question_chars: int = field(default_factory=lambda: int(os.getenv("AI_MAX_QUESTION_CHARS", "600")))
    # التخزين والتدقيق والاحتفاظ
    db_path: str = field(default_factory=lambda: os.getenv("APP_DB_PATH", str(_ROOT_DIR / "backend/data/app.sqlite3")))
    audit_retention_days: int = field(default_factory=lambda: int(os.getenv("AUDIT_RETENTION_DAYS", "365")))
    ai_log_retention_days: int = field(default_factory=lambda: int(os.getenv("AI_LOG_RETENTION_DAYS", "90")))
    store_ai_question_text: bool = field(default_factory=lambda: _b("AI_STORE_QUESTION_TEXT", False))

    gemini_api_key: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY", "")
    )

    gemini_model: str = field(
        default_factory=lambda: os.getenv(
            "GEMINI_MODEL", "gemini-2.5-flash"
        )
    )


def get_settings() -> Settings:
    return Settings()
