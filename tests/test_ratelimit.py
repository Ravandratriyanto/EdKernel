"""ratelimit.py — login lockout (RateLimiter) and per-user LLM limits (SlidingWindowLimiter). Free."""
import ratelimit
from ratelimit import RateLimiter, SlidingWindowLimiter


# --- RateLimiter: counts failed logins. `now=` lets the test pick the time.

def test_a_few_failures_do_not_lock_you_out():
    rl = RateLimiter(max_failures=3, window_seconds=60)
    rl.record_failure('bob', now=1000)
    rl.record_failure('bob', now=1001)
    assert rl.retry_after('bob', now=1002) == 0


def test_too_many_failures_lock_you_out_until_the_first_one_expires():
    rl = RateLimiter(max_failures=3, window_seconds=60)
    for t in (1000, 1001, 1002):
        rl.record_failure('bob', now=t)
    # The first failure (t=1000) leaves the window at 1060; at 1010 that is 50s away, +1 to round up.
    assert rl.retry_after('bob', now=1010) == 51


def test_old_failures_expire():
    rl = RateLimiter(max_failures=3, window_seconds=60)
    for t in (1000, 1001, 1002):
        rl.record_failure('bob', now=t)
    assert rl.retry_after('bob', now=1100) == 0


def test_a_good_login_clears_the_count():
    rl = RateLimiter(max_failures=3, window_seconds=60)
    for t in (1000, 1001, 1002):
        rl.record_failure('bob', now=t)
    rl.clear('bob')
    assert rl.retry_after('bob', now=1003) == 0


def test_one_locked_key_blocks_the_whole_check():
    # app.py checks the username and the IP together: either one being locked is enough.
    rl = RateLimiter(max_failures=3, window_seconds=60)
    for t in (1000, 1001, 1002):
        rl.record_failure('ip:1.2.3.4', now=t)
    assert rl.retry_after('alice', 'ip:1.2.3.4', now=1003) > 0
    assert rl.retry_after('alice', now=1003) == 0


# --- SlidingWindowLimiter: counts every call. It reads time.time() itself,
# so the test swaps in a fake clock.

def _clock(monkeypatch, start=1000.0):
    now = [start]                                    # a list, so the test can move time on
    monkeypatch.setattr(ratelimit.time, 'time', lambda: now[0])
    return now


def test_calls_under_the_limit_go_through(monkeypatch):
    _clock(monkeypatch)
    lim = SlidingWindowLimiter(max_calls=2, window_seconds=60)
    assert lim.check_and_record('bob') == 0
    assert lim.check_and_record('bob') == 0


def test_the_call_over_the_limit_is_refused_with_a_wait(monkeypatch):
    _clock(monkeypatch)
    lim = SlidingWindowLimiter(max_calls=2, window_seconds=60)
    lim.check_and_record('bob')
    lim.check_and_record('bob')
    assert lim.check_and_record('bob') == 61


def test_calls_are_allowed_again_after_the_window(monkeypatch):
    now = _clock(monkeypatch)
    lim = SlidingWindowLimiter(max_calls=2, window_seconds=60)
    lim.check_and_record('bob')
    lim.check_and_record('bob')
    now[0] += 61
    assert lim.check_and_record('bob') == 0


def test_a_refused_call_counts_against_no_key(monkeypatch):
    # bob is full, so a call for (alice, bob) is refused, and it must not use up one of alice's calls.
    _clock(monkeypatch)
    lim = SlidingWindowLimiter(max_calls=1, window_seconds=60)
    lim.check_and_record('bob')
    assert lim.check_and_record('alice', 'bob') > 0
    assert lim.check_and_record('alice') == 0
