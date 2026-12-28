"""CaptchaSettings - the provider, its keys and when each place asks.

The secret never leaves the server: reads hand out ``MASK``
(:func:`captcha.places.on_read`), and saving it back means "unchanged".
"""

from grunt.api.messages import msgprint
from grunt.captcha.registry import captcha_registry
from grunt.document.base import Document
from grunt.errors import throw
from grunt.i18n import _

from captcha.doctypes.CaptchaPlaceRule.CaptchaPlaceRule import CaptchaPlaceRule
lazy from captcha.csp import blocked_origins
lazy from captcha.places import MASK, mode_labels, rows_for_places, rows_not_here
lazy from captcha.policy import missing_keys


class CaptchaSettings(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    provider: str | None = None  # Provider
    site_key: str | None = None  # Site key
    secret_key: str | None = None  # Secret key
    max_failures: int | None = None  # Failed attempts
    places: list[CaptchaPlaceRule] = []  # Places

    # end: auto-generated types

    async def validate(self) -> None:
        stored = await CaptchaSettings.get_cached()
        rows = rows_for_places(self.places or [])
        self.update({"places": rows + rows_not_here(stored.places or [])})
        self._check_modes()
        await self._keep_secret()
        if not self.provider:
            return
        provider = captcha_registry.providers().get(self.provider)
        if provider is None:
            throw(
                _("There is no CAPTCHA provider “%(name)s” on this site") % {"name": self.provider}
            )
        if missing := missing_keys(provider, self):
            labels = {"site_key": _("Site key"), "secret_key": _("Secret key")}
            throw(
                _("%(provider)s needs: %(keys)s")
                % {
                    "provider": provider.label,
                    "keys": ", ".join(labels.get(key, key) for key in missing),
                }
            )
        if blocked := await blocked_origins(provider):
            lines = "; ".join(f"{name} {' '.join(origins)}" for name, origins in blocked.items())
            msgprint(
                _(
                    "The site's Content-Security-Policy blocks %(provider)s. "
                    "Add to it in System Settings: %(lines)s"
                )
                % {"provider": provider.label, "lines": lines},
                msg_type="warning",
            )

    def _check_modes(self) -> None:
        labels = mode_labels()
        allowed = {place.name: place.modes for place in captcha_registry.places()}
        for row in self.places:
            modes = allowed.get(row.place or "")
            if modes is not None and row.mode not in modes:
                throw(
                    _("“%(place)s” can only be: %(modes)s")
                    % {"place": row.label, "modes": ", ".join(labels[mode] for mode in modes)}
                )

    async def _keep_secret(self) -> None:
        """An untouched secret stays - unless it belongs to the provider just left."""
        if self.secret_key not in (MASK, None, ""):
            return
        stored = await CaptchaSettings.get_cached()
        same = not stored.provider or not self.provider or stored.provider == self.provider
        self.secret_key = stored.secret_key if same else None
