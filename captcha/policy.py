"""CaptchaSettings as the framework asks for them, place by place."""

from typing import Any

import grunt
from grunt.captcha.base import CaptchaPolicy, CaptchaProvider, Mode, Place, Rule
from grunt.captcha.registry import captcha_registry

from captcha.doctypes.CaptchaSettings.CaptchaSettings import CaptchaSettings


def missing_keys(provider: type[CaptchaProvider], settings: Any) -> list[str]:
    """Settings *provider* needs that are empty."""
    return [key for key in provider.needs if not settings.get(key)]


class SitePolicy(CaptchaPolicy):
    async def rule(self, place: Place) -> Rule | None:
        settings = await CaptchaSettings.get_cached()
        if not settings.provider:
            return None
        mode = _mode(settings, place)
        if mode is Mode.NEVER:
            return None
        provider = captcha_registry.providers().get(settings.provider)
        if provider is None:
            raise RuntimeError(f"CAPTCHA provider {settings.provider} is not on this site")
        if missing := missing_keys(provider, settings):
            raise RuntimeError(f"CAPTCHA provider {provider.name} lacks {', '.join(missing)}")
        keys = {key: settings.get(key) for key in provider.needs}
        return Rule(mode, provider(keys), settings.max_failures or 3)

    async def disable(self) -> None:
        # Past the form's checks: it has to work when the settings are broken.
        settings = await CaptchaSettings.get_cached()
        if settings.name and settings.provider:
            await grunt.db.set_value("CaptchaSettings", settings.name, "provider", None)


def _mode(settings: CaptchaSettings, place: Place) -> Mode:
    """The mode of its row; the default without one, or if an update took it away."""
    chosen = next((row.mode for row in settings.places or [] if row.place == place.name), "")
    return next((mode for mode in place.modes if mode == chosen), place.default)
