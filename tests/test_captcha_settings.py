"""CaptchaSettings and the policy the framework reads through them."""

import pytest
from grunt.captcha.base import CaptchaPolicy, CaptchaProvider, Mode, Place, Rule
from grunt.captcha.registry import captcha_registry
from grunt.errors import APIError
from grunt.middleware import security

KEYS = {"provider": "turnstile", "site_key": "pub", "secret_key": "s3cr3t"}
MASK = "••••••••"


def _policy() -> CaptchaPolicy:
    policy = captcha_registry.policy()
    assert policy
    return policy


async def _maybe_rule(place: str) -> Rule | None:
    return await _policy().rule(captcha_registry.place(place))


async def _rule(place: str) -> Rule:
    rule = await _maybe_rule(place)
    assert rule
    return rule


async def _stored(site, field: str):
    return await site.db.get_single_value("CaptchaSettings", field)


async def test_nothing_asks_until_a_provider_is_chosen(site, save):
    assert await _maybe_rule("login") is None  # not even a row in the table yet
    await save(max_failures=3)
    assert await _maybe_rule("login") is None


async def test_place_without_a_row_is_in_its_default_mode(save):
    await save(provider="altcha")
    rule = await _rule("login")
    assert (rule.mode, rule.max_failures, rule.provider.name) == (Mode.AFTER_FAILURES, 3, "altcha")
    assert (await _rule("registration")).mode is Mode.ALWAYS


async def test_mode_and_threshold_from_the_settings(save):
    await save(
        provider="altcha",
        max_failures=5,
        places=[{"place": "login", "mode": "always"}, {"place": "registration", "mode": "never"}],
    )
    assert (await _rule("login")).mode is Mode.ALWAYS
    assert (await _rule("login")).max_failures == 5
    assert await _maybe_rule("registration") is None


async def test_every_place_gets_a_row(site, save):
    """New places appear by themselves; rows of unknown ones do not show."""
    await save(provider="altcha", places=[{"place": "gone", "mode": "always"}])
    doc = await site.get_doc("CaptchaSettings")
    assert [r["place"] for r in doc["places"]] == [p.name for p in captcha_registry.places()]
    assert all(r["label"] for r in doc["places"])
    assert {r["place"]: r["mode"] for r in doc["places"]}["login"] == "after_failures"


async def test_new_place_shows_before_the_next_save(site, save, monkeypatch):
    await save(provider="altcha")
    extra = Place("appeal", "Appeals", (Mode.NEVER, Mode.ALWAYS), Mode.ALWAYS)
    places = [*captcha_registry.places(), extra]
    monkeypatch.setattr(captcha_registry, "places", lambda: places)
    doc = await site.get_doc("CaptchaSettings")
    assert doc["places"][-1]["place"] == "appeal"
    assert doc["places"][-1]["mode"] == "always"


async def test_a_place_not_loaded_here_keeps_its_mode(site, save, monkeypatch):
    """Saved where its app did not load, it must not fall back to the default."""
    await save(
        provider="altcha",
        places=[{"place": "login", "mode": "always"}, {"place": "registration", "mode": "never"}],
    )
    everything = captcha_registry.places()
    with monkeypatch.context() as here:
        here.setattr(
            captcha_registry, "places", lambda: [p for p in everything if p.name == "login"]
        )
        saved = await save(max_failures=5)
        assert [r["place"] for r in saved["places"]] == ["login"]  # hidden, not lost
        await save(max_failures=6)
    doc = await site.get_doc("CaptchaSettings")
    modes = {r["place"]: r["mode"] for r in doc["places"]}
    assert (modes["login"], modes["registration"]) == ("always", "never")
    assert len(doc["places"]) == len(everything)


async def test_mode_the_place_has_not_got_is_refused(save):
    with pytest.raises(APIError, match="422"):
        await save(provider="altcha", places=[{"place": "login", "mode": "as_asked"}])


async def test_keys_are_required(save):
    with pytest.raises(APIError, match="422"):
        await save(provider="turnstile", site_key="pub")
    await save(**KEYS)
    assert (await _rule("login")).provider.settings == {"site_key": "pub", "secret_key": "s3cr3t"}


async def test_unknown_provider_is_refused(save):
    with pytest.raises(APIError, match="422"):
        await save(provider="nope")


async def test_secret_stays_on_the_server(site, save):
    await save(**KEYS)
    doc = await site.get_doc("CaptchaSettings")
    assert doc["secret_key"] == MASK
    assert "s3cr3t" not in str(await site.get_list("CaptchaSettings", fields=["secret_key"]))
    # Saved back masked or empty: unchanged.
    await save(max_failures=4)
    await save(secret_key="")
    assert await _stored(site, "secret_key") == "s3cr3t"


async def test_secret_stays_out_of_the_history(site, save):
    await save(**KEYS)
    await save(secret_key="n3w", max_failures=9)
    versions = await site.db.get_all("DocVersion", filters={"ref_doctype": "CaptchaSettings"})
    assert versions
    assert "s3cr3t" not in str(versions)
    assert "n3w" not in str(versions)


async def test_another_provider_needs_its_own_secret(site, save):
    await save(**KEYS)
    with pytest.raises(APIError, match="422"):
        await save(provider="hcaptcha")
    await site.db._session().rollback()
    await save(provider="hcaptcha", secret_key="other")
    assert await _stored(site, "secret_key") == "other"


async def test_disable_keeps_the_keys(site, save):
    await save(**KEYS)
    await _policy().disable()
    await site.db._session().commit()
    assert await _maybe_rule("registration") is None
    assert await _stored(site, "secret_key") == "s3cr3t"
    await save(provider="turnstile")  # back on, nothing to enter again
    assert (await _rule("login")).provider.settings["secret_key"] == "s3cr3t"


async def test_disable_before_the_settings_were_ever_saved(site):
    await _policy().disable()


async def test_provider_that_is_gone_is_an_outage(site, save, monkeypatch):
    """Not a site without CAPTCHA: registration has to refuse."""
    await save(**KEYS)
    monkeypatch.setattr(captcha_registry, "providers", dict)
    with pytest.raises(RuntimeError):
        await _rule("registration")


async def test_missing_key_is_an_outage_only_where_it_is_asked(site, save):
    await save(**KEYS, places=[{"place": "registration", "mode": "never"}])
    name = await _stored(site, "name")
    await site.db.set_value("CaptchaSettings", name, "secret_key", None)
    await site.db._session().commit()
    with pytest.raises(RuntimeError):
        await _rule("login")
    assert await _maybe_rule("registration") is None


# Content-Security-Policy


class _Remote(CaptchaProvider):
    origins = ("https://js.example.com",)


@pytest.mark.parametrize(
    ("policy", "blocked"),
    [
        ({}, []),
        ({"script-src": "'self'"}, ["script-src"]),
        ({"default-src": "'self'"}, ["script-src", "frame-src"]),
        ({"default-src": "'self'", "script-src": "https:"}, ["frame-src"]),
        ({"script-src": "https://js.example.com", "frame-src": "https://*.example.com"}, []),
        ({"script-src": "js.example.com", "child-src": "*"}, []),
        ({"script-src": "https://*.other.com"}, ["script-src"]),
    ],
)
async def test_origins_the_site_policy_blocks(monkeypatch, policy, blocked):
    from captcha.csp import blocked_origins

    async def site_policy():
        return policy, False

    monkeypatch.setattr(security, "site_policy", site_policy)
    assert await blocked_origins(_Remote) == {d: ["https://js.example.com"] for d in blocked}


async def test_report_only_policy_blocks_nothing(monkeypatch):
    from captcha.csp import blocked_origins

    async def site_policy():
        return {"script-src": "'self'"}, True

    monkeypatch.setattr(security, "site_policy", site_policy)
    assert await blocked_origins(_Remote) == {}
