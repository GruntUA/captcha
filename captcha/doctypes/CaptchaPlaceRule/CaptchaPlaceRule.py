"""CaptchaPlaceRule - when one place asks for a CAPTCHA (a row of CaptchaSettings)."""

from grunt.document.base import Document


class CaptchaPlaceRule(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    place: str | None = None  # Place
    label: str | None = None  # Where
    mode: str  # When to ask

    # end: auto-generated types
