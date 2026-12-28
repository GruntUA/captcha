"""Challenges for the ALTCHA widget, which takes them as plain JSON:
``/api/v1/app/captcha/altcha/challenge?place=login``.
"""

from typing import Any

from fastapi import HTTPException, Response
from grunt.api.router import GruntRouter
from grunt.captcha.registry import captcha_registry

lazy from captcha.providers.altcha import new_challenge

router = GruntRouter(prefix="/altcha", tags=["CAPTCHA"], optional_auth=True)


@router.get("/challenge")
async def challenge(place: str, response: Response) -> dict[str, Any]:
    try:
        captcha_registry.place(place)
    except KeyError:
        raise HTTPException(404) from None
    response.headers["Cache-Control"] = "no-store"
    return new_challenge(place)
