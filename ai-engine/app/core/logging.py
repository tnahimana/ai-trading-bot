import logging
import re
import structlog

_SECRET_PATTERN = re.compile(
    r"(api[_-]?key|api[_-]?secret|token|password|secret)[\"']?\s*[:=]\s*[\"']?([^\s,\"'}]+)",
    re.IGNORECASE,
)


def redact_secrets(_, __, event_dict: dict) -> dict:
    """Redact sensitive credentials from structured log events."""
    for key, value in list(event_dict.items()):
        lowered = key.lower()
        if any(s in lowered for s in ("secret", "password", "api_key", "token", "signature")):
            event_dict[key] = "***REDACTED***"
        elif isinstance(value, str):
            event_dict[key] = _SECRET_PATTERN.sub(r"\1=***REDACTED***", value)
    return event_dict


def configure_logging() -> None:
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.stdlib.add_log_level,
            redact_secrets,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        cache_logger_on_first_use=True,
    )


logger = structlog.get_logger("nexus.ai_engine")
