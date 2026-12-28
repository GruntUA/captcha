"""Does the site's Content-Security-Policy let a provider's widget load?"""

from fnmatch import fnmatchcase
from urllib.parse import urlparse

from grunt.captcha.base import CaptchaProvider
from grunt.middleware import security

# What a widget loads, and the directives that decide - the first one present.
_DIRECTIVES = {
    "script-src": ("script-src-elem", "script-src", "default-src"),
    "frame-src": ("frame-src", "child-src", "default-src"),
}


async def blocked_origins(provider: type[CaptchaProvider]) -> dict[str, list[str]]:
    """``{directive: origins}`` the policy of System Settings would block."""
    policy, report_only = await security.site_policy()
    if report_only:
        return {}
    found = {}
    for directive, fallbacks in _DIRECTIVES.items():
        sources = next((policy[name].split() for name in fallbacks if name in policy), None)
        if sources is None:
            continue
        if blocked := [o for o in provider.origins if not _allowed(o, sources)]:
            found[directive] = blocked
    return found


def _allowed(origin: str, sources: list[str]) -> bool:
    host = urlparse(origin).netloc
    return any(
        source in ("*", "https:") or fnmatchcase(host, source.removeprefix("https://").rstrip("/"))
        for source in sources
    )
