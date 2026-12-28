"""Turnstile and hCaptcha: the widget is theirs, and so is the answer."""

from typing import Any, ClassVar

import httpx2
from grunt.captcha.base import CaptchaProvider, Verdict
from grunt.log import log

_TIMEOUT = 10  # seconds
_transport: httpx2.AsyncBaseTransport | None = None  # tests put their server here

# Codes about the visitor's token. Any other is about our keys or their service.
_REFUSED = {
    "missing-input-response",
    "invalid-input-response",
    "timeout-or-duplicate",
    "expired-input-response",
    "already-seen-response",
}


class SiteverifyProvider(CaptchaProvider):
    """A service that says over HTTP whether a token is good."""

    needs = ("site_key", "secret_key")
    url: ClassVar[str]
    max_token: ClassVar[int]

    async def options(self, place: str) -> dict[str, Any]:
        return {"sitekey": self.settings["site_key"]}

    def request(self, token: str, ip: str | None) -> dict[str, str]:
        form = {"secret": self.settings["secret_key"], "response": token}
        return {**form, "remoteip": ip} if ip else form

    def accepts(self, answer: dict[str, Any], place: str) -> bool:
        """A last look at a successful *answer*."""
        return True

    async def verify(self, token: str, ip: str | None, place: str) -> Verdict:
        if len(token) > self.max_token:
            return Verdict.REFUSED
        try:
            async with httpx2.AsyncClient(timeout=_TIMEOUT, transport=_transport) as client:
                response = await client.post(self.url, data=self.request(token, ip))
            answer = response.json()
            if response.status_code >= 500 or not isinstance(answer, dict):
                raise ValueError(f"HTTP {response.status_code}")
        except (httpx2.HTTPError, ValueError) as exc:
            # The type only: the text of an error may quote the request.
            log.error("captcha.siteverify_failed", provider=self.name, error=type(exc).__name__)
            return Verdict.UNAVAILABLE
        if answer.get("success") is True:
            return Verdict.PASSED if self.accepts(answer, place) else Verdict.REFUSED
        codes = [str(code) for code in answer.get("error-codes") or []]
        if set(codes) <= _REFUSED:
            return Verdict.REFUSED
        log.error("captcha.siteverify_error", provider=self.name, codes=codes)
        return Verdict.UNAVAILABLE


class Turnstile(SiteverifyProvider):
    name = "turnstile"
    label = "Cloudflare Turnstile"
    module = "/assets/captcha/turnstile.js"
    origins = ("https://challenges.cloudflare.com",)
    url = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
    max_token = 2_048  # their documented maximum

    async def options(self, place: str) -> dict[str, Any]:
        return {**await super().options(place), "action": place}

    def accepts(self, answer: dict[str, Any], place: str) -> bool:
        # The test keys answer without an action.
        return answer.get("action") in (None, "", place)


class HCaptcha(SiteverifyProvider):
    name = "hcaptcha"
    label = "hCaptcha"
    module = "/assets/captcha/hcaptcha.js"
    origins = ("https://hcaptcha.com", "https://*.hcaptcha.com")
    url = "https://api.hcaptcha.com/siteverify"
    max_token = 8_192  # no documented maximum; a token is 2-4 KB

    def request(self, token: str, ip: str | None) -> dict[str, str]:
        return {**super().request(token, ip), "sitekey": self.settings["site_key"]}
