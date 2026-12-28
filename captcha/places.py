"""The rows of CaptchaSettings: one per place the site's apps declare."""

from typing import Any

from grunt.captcha.base import Mode
from grunt.captcha.registry import captcha_registry
from grunt.document.base import Document
from grunt.i18n import _

MASK = "••••••••"  # shown instead of a stored secret; saved back - unchanged


def provider_options() -> list[str | tuple[str, str]]:
    return [(name, cls.label) for name, cls in captcha_registry.providers().items()]


def mode_labels() -> dict[Mode, str]:
    return {
        Mode.NEVER: _("Never"),
        Mode.ALWAYS: _("Always"),
        Mode.AFTER_FAILURES: _("After failed attempts"),
        Mode.AS_ASKED: _("As the form asks"),
    }


def mode_options() -> list[str | tuple[str, str]]:
    return [(mode.value, label) for mode, label in mode_labels().items()]


def rows_for_places(rows: list[Any]) -> list[dict[str, Any]]:
    """*rows* in the order of the places: new ones added in their default mode,
    those of removed apps left out, labels in the reader's language."""
    plain = [row.data if isinstance(row, Document) else row for row in rows]
    kept = {row["place"]: row for row in plain if row.get("place")}
    return [
        {
            **(row := kept.get(place.name) or {}),
            "place": place.name,
            "label": _(place.label),
            "mode": row.get("mode") or place.default.value,
        }
        for place in captcha_registry.places()
    ]


async def on_read(**kwargs: Any) -> None:
    """``after_read`` of CaptchaSettings: every place has a row, the secret stays here."""
    doc = kwargs.get("doc")
    if isinstance(doc, dict) and "places" in doc:
        doc["places"] = rows_for_places(doc["places"] or [])
    data = kwargs.get("data")
    for row in [doc, *(data if isinstance(data, list) else [data])]:
        if isinstance(row, dict) and row.get("secret_key"):
            row["secret_key"] = MASK
