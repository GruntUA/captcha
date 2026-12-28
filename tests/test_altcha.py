"""ALTCHA: challenges signed for one site and place, each accepted once."""

import base64
import json
import time

import altcha
import pytest
from captcha import used
from captcha.providers import altcha as provider
from captcha.providers.altcha import Altcha
from grunt.captcha.base import Verdict

URL = "/api/v1/app/captcha/altcha/challenge"


@pytest.fixture(autouse=True)
def easy(monkeypatch):
    """A challenge a test solves at once; no used ones left from another test."""
    monkeypatch.setattr(provider, "COST", 10)
    monkeypatch.setattr(provider, "COUNTER", (1, 5))
    used._memory.clear()


def _solve(challenge: dict) -> str:
    parsed = altcha.Challenge.from_dict(challenge)
    solution = altcha.solve_challenge(parsed)
    assert solution
    return altcha.Payload(parsed, solution).to_base64()


async def _token(client, place: str = "login") -> str:
    response = await client.get(URL, params={"place": place})
    assert response.status_code == 200, response.text
    return _solve(response.json())


async def _verify(token: str, place: str = "login") -> Verdict:
    return await Altcha().verify(token, "1.2.3.4", place)


async def test_options_point_at_the_challenge(site, client):
    options = await Altcha().options("login")
    response = await client.get(options["challenge"])
    assert response.json()["parameters"]["data"]["place"] == "login"
    assert response.headers["cache-control"] == "no-store"


async def test_solved_challenge_passes_once(site, client):
    token = await _token(client)
    assert await _verify(token) is Verdict.PASSED
    assert await _verify(token) is Verdict.REFUSED


async def test_reencoded_token_is_still_the_same_one(site, client):
    """The replay check must not look at bytes the visitor can change."""
    token = await _token(client)
    assert await _verify(token) is Verdict.PASSED
    payload = json.loads(base64.b64decode(token))
    payload["solution"]["time"] = 12345
    again = base64.b64encode(json.dumps(payload, indent=1).encode()).decode()
    assert await _verify(again) is Verdict.REFUSED


async def test_another_place_is_refused(site, client):
    assert await _verify(await _token(client, "login"), "registration") is Verdict.REFUSED


async def test_another_site_is_refused(site, client, monkeypatch):
    """Sites may share a SECRET_KEY (the process-wide one)."""
    token = await _token(client)
    monkeypatch.setattr(provider, "site_name", lambda: "other.site")
    assert await _verify(token) is Verdict.REFUSED


async def test_another_secret_is_refused(site, client, monkeypatch):
    token = await _token(client)
    monkeypatch.setattr(provider, "secret_key", lambda: "another secret")
    assert await _verify(token) is Verdict.REFUSED


async def test_expired_is_refused(site, client, monkeypatch):
    monkeypatch.setattr(provider, "TTL", -5)
    assert await _verify(await _token(client)) is Verdict.REFUSED


async def test_easier_challenge_is_refused(site, client):
    payload = json.loads(base64.b64decode(await _token(client)))
    payload["challenge"]["parameters"]["cost"] = 1
    token = base64.b64encode(json.dumps(payload).encode()).decode()
    assert await _verify(token) is Verdict.REFUSED


async def test_wrong_solution_does_not_spend_the_challenge(site, client):
    token = await _token(client)
    payload = json.loads(base64.b64decode(token))
    payload["solution"]["derivedKey"] = "00" * 32
    wrong = base64.b64encode(json.dumps(payload).encode()).decode()
    assert await _verify(wrong) is Verdict.REFUSED
    assert await _verify(token) is Verdict.PASSED


@pytest.mark.parametrize(
    "token",
    ["", "x", "unavailable", "e30=", "bnVsbA==", "W10=", "A" * 20_000, "é"]
    + [
        base64.b64encode(json.dumps(p).encode()).decode()
        for p in (
            {"challenge": 1, "solution": 2},
            {"challenge": {"parameters": {}, "signature": None}, "solution": {}},
            {"challenge": None, "solution": None, "test": True},
        )
    ],
)
async def test_garbage_is_refused(site, token):
    assert await _verify(token) is Verdict.REFUSED


async def test_challenge_only_for_a_place_of_the_site(site, client):
    assert (await client.get(URL, params={"place": "nope"})).status_code == 404


async def test_used_forgets_after_its_time(monkeypatch):
    now = time.monotonic()
    assert await used.first_use("k", 60)
    assert not await used.first_use("k", 60)
    monkeypatch.setattr(used.time, "monotonic", lambda: now + 120)
    assert await used.first_use("k", 60)
    assert len(used._memory) == 1


class _Redis:
    def __init__(self):
        self.keys = {}

    async def set(self, key, value, *, nx, ex):
        assert nx and ex > 0
        return None if key in self.keys else self.keys.setdefault(key, True)


async def test_used_is_shared_through_redis(monkeypatch):
    redis = _Redis()
    monkeypatch.setattr(used.shared, "get", lambda: redis)
    assert await used.first_use("k", 60)
    assert not await used.first_use("k", 60)
    assert used._memory == {}


async def test_used_falls_back_when_redis_fails(monkeypatch):
    class Broken:
        async def set(self, *a, **k):
            raise ConnectionError

    monkeypatch.setattr(used.shared, "get", lambda: Broken())
    monkeypatch.setattr(used.shared, "failed", lambda *a: None)
    assert await used.first_use("k", 60)
    assert not await used.first_use("k", 60)
