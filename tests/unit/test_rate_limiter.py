import pytest

from app.core.exceptions import RateLimitExceededError
from app.core.security import SlidingWindowRateLimiter


def test_rate_limiter_allows_up_to_limit():
    limiter = SlidingWindowRateLimiter(limit_per_minute=3)
    for _ in range(3):
        limiter.check("client-a")  # should not raise


def test_rate_limiter_blocks_over_limit():
    limiter = SlidingWindowRateLimiter(limit_per_minute=2)
    limiter.check("client-b")
    limiter.check("client-b")
    with pytest.raises(RateLimitExceededError):
        limiter.check("client-b")


def test_rate_limiter_tracks_keys_independently():
    limiter = SlidingWindowRateLimiter(limit_per_minute=1)
    limiter.check("client-c")
    limiter.check("client-d")  # different key, should not raise
