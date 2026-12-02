"""core/vision/step_checker.py — retries, repeated lines, and the step-by-step check. Free: model calls are faked."""
import numpy as np
import pytest

from core.vision import step_checker as sc


# --- Retries

def test_waits_as_long_as_groq_says_plus_one_second():
    err = Exception('Rate limit reached. Please try again in 15.557142857s.')
    assert sc._retry_delay(err, 0) == pytest.approx(16.557142857)


def test_a_huge_groq_wait_is_capped_at_65_seconds():
    assert sc._retry_delay(Exception('try again in 600s'), 0) == 65.0


def test_without_a_named_wait_it_backs_off_3_6_12():
    err = Exception('Service unavailable')
    assert [sc._retry_delay(err, a) for a in range(3)] == [3, 6, 12]


@pytest.fixture
def no_sleep(monkeypatch):
    waits = []
    monkeypatch.setattr(sc.time, 'sleep', waits.append)   # record the waits instead of waiting
    return waits


def test_connection_error_is_retried(no_sleep):
    # A throttled call can come back as just "Connection error." with no 429 in it.
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise Exception('Connection error.')
        return 'ok'

    assert sc._with_retry(flaky) == 'ok'
    assert len(calls) == 3 and len(no_sleep) == 2


def test_a_real_bug_is_not_retried(no_sleep):
    calls = []

    def broken():
        calls.append(1)
        raise KeyError('choices')

    with pytest.raises(KeyError):
        sc._with_retry(broken)
    assert len(calls) == 1 and no_sleep == []


def test_it_gives_up_after_the_last_try(no_sleep):
    calls = []

    def always_busy():
        calls.append(1)
        raise Exception('503 over capacity')

    with pytest.raises(Exception, match='over capacity'):
        sc._with_retry(always_busy, tries=4)
    assert len(calls) == 4


# --- Repeated lines and unreadable lines

@pytest.mark.parametrize('a, b', [
    ('$x=6$', '$x = 6$'),
    ('x^2 + 1', 'x^{2} + 1'),
    ('4) 2x = 8', '2x = 8'),          # question number only on the first copy
])
def test_a_copied_out_line_counts_as_the_same_line(a, b):
    assert sc._same_line(a, b)


def test_different_lines_are_not_the_same():
    assert not sc._same_line('2x = 8', 'x = 4')


def test_two_blank_lines_are_not_the_same_line():
    assert not sc._same_line('', '  ')


@pytest.mark.parametrize('text, unclear', [
    ('', True), ('[unreadable]', True), ('x', True), ('x = 4', False),
])
def test_unreadable_or_tiny_reads_count_as_unclear(text, unclear):
    assert sc._low_confidence(text) is unclear


# --- Upscaling crops for the vision model

def test_a_short_crop_is_upscaled_to_96px():
    out = sc._upscale(np.zeros((32, 200), np.uint8))
    assert out.shape == (96, 600)


def test_a_tall_enough_crop_is_left_alone():
    crop = np.zeros((120, 300), np.uint8)
    assert sc._upscale(crop) is crop


def test_upscaling_stops_at_6x():
    assert sc._upscale(np.zeros((8, 50), np.uint8)).shape == (48, 300)


# --- check_working end to end, with the photo and the model faked

def _fake_page(monkeypatch, lines, verdicts):
    """Pretend the photo has these lines, and the model gives these verdicts in order."""
    monkeypatch.setattr(sc, 'preprocess', lambda path: np.zeros((200, 400), np.uint8))
    monkeypatch.setattr(sc, 'segment', lambda binary: [(10, 10 + 40 * i, 300, 30) for i in range(len(lines))])
    monkeypatch.setattr(sc, '_read_box', lambda binary, box, i, **kw: lines[i])
    asked = []

    def fake_generate(prompt, **kw):
        asked.append(prompt)
        return verdicts[len(asked) - 1]

    monkeypatch.setattr(sc, 'generate', fake_generate)
    return asked


def _check():
    return sc.check_working('photo.jpg', provider='groq', model='m', host='', api_key='k', vision_model='v')


def test_the_first_wrong_line_is_flagged_with_its_category(monkeypatch):
    _fake_page(monkeypatch, ['3x + 2 = 14', '3x = 12', 'x = -4'],
               ['YES', 'NO [sign] Divide both sides by 3 to obtain x = 4.'])
    out = _check()
    assert out['error_index'] == 2
    assert out['category'] == 'sign'
    assert out['explanation'] == 'Divide both sides by 3 to obtain x = 4.'


def test_correct_working_flags_nothing(monkeypatch):
    _fake_page(monkeypatch, ['2x = 8', 'x = 4'], ['YES'])
    out = _check()
    assert out['error_index'] is None and out['category'] is None


def test_a_copied_out_line_is_skipped_not_sent_to_the_model(monkeypatch):
    asked = _fake_page(monkeypatch, ['2x = 8', '2x=8', 'x = 4'], ['YES'])
    out = _check()
    assert out['error_index'] is None
    assert len(asked) == 1            # only line 2 -> 3 went to the model


def test_an_unknown_category_becomes_other(monkeypatch):
    _fake_page(monkeypatch, ['2x = 8', 'x = 5'], ['NO [vibes] Divide by 2.'])
    assert _check()['category'] == 'other'
