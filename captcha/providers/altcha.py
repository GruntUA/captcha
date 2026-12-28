"""ALTCHA: the browser does a second of work instead of a person solving a puzzle.

Runs on this server alone: nothing is sent anywhere and nothing is configured.
A challenge is signed for one site and one place, lives 20 minutes and is
accepted once.
"""

import hashlib
import hmac
import secrets
import time
from typing import Any
from urllib.parse import urlencode

import altcha
from grunt.captcha.base import CaptchaProvider, Verdict
from grunt.captcha.registry import site_name
from grunt.site.env import secret_key

from captcha.used import first_use

CHALLENGE_URL = "/api/v1/app/captcha/altcha/challenge"

ALGORITHM = "PBKDF2/SHA-256"
# The work: a random number of keys, each of COST rounds.
COST = 5_000
COUNTER = (250, 750)
TTL = 20 * 60  # seconds
# A challenge with its solution is under 1 KB.
_MAX_TOKEN = 4_096


def _key(purpose: str) -> str:
    """A signing key of this site, made from its SECRET_KEY."""
    return hmac.digest(secret_key().encode(), f"captcha.altcha.{purpose}".encode(), "sha256").hex()


def new_challenge(place: str) -> dict[str, Any]:
    low, high = COUNTER
    return altcha.create_challenge(
        ALGORITHM,
        COST,
        counter=low + secrets.randbelow(high - low + 1),
        expires_at=int(time.time()) + TTL,
        data={"place": place, "site": site_name() or ""},
        hmac_secret=_key("challenge"),
        hmac_key_secret=_key("solution"),
    ).to_dict()


class Altcha(CaptchaProvider):
    name = "altcha"
    label = "ALTCHA"
    module = "/assets/captcha/altcha.js"

    async def options(self, place: str) -> dict[str, Any]:
        return {"challenge": f"{CHALLENGE_URL}?{urlencode({'place': place})}"}

    async def verify(self, token: str, ip: str | None, place: str) -> Verdict:
        if len(token) > _MAX_TOKEN:
            return Verdict.REFUSED
        try:
            payload = altcha.Payload.from_base64(token)
            solved = altcha.verify_solution(
                payload, _key("challenge"), hmac_key_secret=_key("solution")
            ).verified
        except Exception:  # whatever a visitor may send instead of a solution
            return Verdict.REFUSED
        # Signed: the visitor cannot have changed them.
        signed = payload.challenge.parameters
        if not solved or signed.data != {"place": place, "site": site_name() or ""}:
            return Verdict.REFUSED
        used = hashlib.sha256(f"{signed.nonce}{signed.salt}".encode()).hexdigest()
        return Verdict.PASSED if await first_use(used, TTL) else Verdict.REFUSED
