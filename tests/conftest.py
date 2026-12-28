"""Test fixtures for captcha - built on grunt's shared app-test harness."""

from pathlib import Path

import pytest_asyncio
from grunt.captcha.registry import captcha_registry
from grunt.testkit import make_app_fixtures

globals().update(make_app_fixtures(Path(__file__).parent.parent, "captcha"))

_loaded = False


@pytest_asyncio.fixture
async def site(ctx, monkeypatch):
    """The app loaded the way production loads it and installed on the test site."""
    global _loaded
    if not _loaded:
        from grunt.apps.loader import load_app
        from grunt.main import app

        await load_app(app, Path(__file__).parent.parent)
        _loaded = True
    monkeypatch.setattr(captcha_registry, "_apps", lambda: {"grunt", "captcha"})
    return ctx


@pytest_asyncio.fixture
async def save(site):
    """Save CaptchaSettings the way the form does: read, change, save."""

    async def _save(**values):
        doc = await site.find_doc("CaptchaSettings")
        if doc is None:
            saved = await site.new_doc("CaptchaSettings", values)
        else:
            saved = await site.save_doc("CaptchaSettings", doc["name"], {**doc, **values})
        await site.db._session().commit()
        return saved

    return _save
