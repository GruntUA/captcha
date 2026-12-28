"""Which solved challenges were already accepted."""

import time

from grunt.utils.redis import shared

_memory: dict[str, float] = {}  # key -> when it may be forgotten


async def first_use(key: str, seconds: int) -> bool:
    """Whether *key* is new; it is remembered for *seconds*.

    In Redis when configured. Otherwise, or while Redis is down, in this
    process: each web worker could then accept a solution once, the same limit
    the rate limiter has.
    """
    redis = shared.get()
    if redis is not None:
        try:
            return bool(await redis.set(f"captcha:used:{key}", 1, nx=True, ex=seconds))
        except Exception as exc:
            shared.failed("captcha.redis_failed", exc)
    now = time.monotonic()
    for old in [k for k, until in _memory.items() if until <= now]:
        del _memory[old]
    if key in _memory:
        return False
    _memory[key] = now + seconds
    return True
