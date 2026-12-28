"""Turnstile and hCaptcha: what their siteverify answers mean to a visitor."""

from urllib.parse import parse_qs

import httpx2
import pytest
from captcha.providers import siteverify
from captcha.providers.siteverify import HCaptcha, Turnstile
from grunt.captcha.base import Verdict

KEYS = {"site_key": "pub", "secret_key": "s3cr3t"}


@pytest.fixture
def service(monkeypatch):
    """Their server: set ``reply`` to a dict, a Response or an exception."""

    class Service:
        reply: object = {"success": True}
        requests: list[httpx2.Request] = []

        def answer(self, request: httpx2.Request) -> httpx2.Response:
            self.requests.append(request)
            if isinstance(self.reply, Exception):
                raise self.reply
            if isinstance(self.reply, httpx2.Response):
                return self.reply
            return httpx2.Response(200, json=self.reply)

    fake = Service()
    fake.requests = []
    monkeypatch.setattr(siteverify, "_transport", httpx2.MockTransport(fake.answer))
    return fake


def _form(request: httpx2.Request) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(request.content.decode()).items()}


async def test_turnstile_request(service):
    assert await Turnstile(KEYS).verify("tok", "1.2.3.4", "login") is Verdict.PASSED
    (request,) = service.requests
    assert str(request.url) == "https://challenges.cloudflare.com/turnstile/v0/siteverify"
    assert _form(request) == {"secret": "s3cr3t", "response": "tok", "remoteip": "1.2.3.4"}


async def test_hcaptcha_request(service):
    assert await HCaptcha(KEYS).verify("tok", None, "login") is Verdict.PASSED
    (request,) = service.requests
    assert str(request.url) == "https://api.hcaptcha.com/siteverify"
    assert _form(request) == {"secret": "s3cr3t", "response": "tok", "sitekey": "pub"}


@pytest.mark.parametrize("provider", [Turnstile, HCaptcha])
@pytest.mark.parametrize(
    ("reply", "verdict"),
    [
        ({"success": False, "error-codes": ["invalid-input-response"]}, Verdict.REFUSED),
        ({"success": False, "error-codes": ["timeout-or-duplicate"]}, Verdict.REFUSED),
        ({"success": False, "error-codes": ["already-seen-response"]}, Verdict.REFUSED),
        ({"success": False, "error-codes": ["expired-input-response"]}, Verdict.REFUSED),
        ({"success": False, "error-codes": []}, Verdict.REFUSED),
        ({"success": False}, Verdict.REFUSED),
        ({"success": "false"}, Verdict.REFUSED),
        # Ours or theirs to fix - not the visitor's fault.
        ({"success": False, "error-codes": ["invalid-input-secret"]}, Verdict.UNAVAILABLE),
        ({"success": False, "error-codes": ["sitekey-secret-mismatch"]}, Verdict.UNAVAILABLE),
        ({"success": False, "error-codes": ["internal-error"]}, Verdict.UNAVAILABLE),
        (
            {"success": False, "error-codes": ["invalid-input-response", "invalid-input-secret"]},
            Verdict.UNAVAILABLE,
        ),
        (httpx2.Response(503), Verdict.UNAVAILABLE),
        (httpx2.Response(200, text="<html>"), Verdict.UNAVAILABLE),
        (httpx2.Response(200, json=[]), Verdict.UNAVAILABLE),
        (httpx2.ConnectTimeout("s3cr3t"), Verdict.UNAVAILABLE),
    ],
)
async def test_answers(service, provider, reply, verdict, capsys):
    service.reply = reply
    assert await provider(KEYS).verify("tok", None, "login") is verdict
    assert "s3cr3t" not in capsys.readouterr().out


async def test_error_status_with_codes_is_read(service):
    """Turnstile sends 4xx along with the codes for a bad secret."""
    service.reply = httpx2.Response(
        400, json={"success": False, "error-codes": ["invalid-input-response"]}
    )
    assert await Turnstile(KEYS).verify("tok", None, "login") is Verdict.REFUSED


async def test_turnstile_token_of_another_place(service):
    service.reply = {"success": True, "action": "login"}
    assert await Turnstile(KEYS).verify("tok", None, "login") is Verdict.PASSED
    assert await Turnstile(KEYS).verify("tok", None, "registration") is Verdict.REFUSED


async def test_long_token_is_refused_without_asking(service):
    assert await Turnstile(KEYS).verify("x" * 2049, None, "login") is Verdict.REFUSED
    assert await HCaptcha(KEYS).verify("x" * 8193, None, "login") is Verdict.REFUSED
    assert service.requests == []


async def test_options_hold_no_secret():
    assert await Turnstile(KEYS).options("login") == {"sitekey": "pub", "action": "login"}
    assert await HCaptcha(KEYS).options("login") == {"sitekey": "pub"}
