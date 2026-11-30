"""core/prompts.py — rules that have broken before. Free: no model calls."""
import json
from pathlib import Path

import pytest

import core.prompts as P

ROOT = Path(__file__).resolve().parent.parent
CLASSES = sorted(p.parent.name for p in (ROOT / 'curricula').glob('*/manifest.json'))


def _flavour(cid):
    return json.loads((ROOT / 'curricula' / cid / 'manifest.json').read_text(encoding='utf-8'))['prompt_flavour']


@pytest.mark.parametrize('cid', CLASSES)
def test_class_prompt_really_gets_the_class_name(cid):
    # build_tutor_prompt is a .replace() on the first line of TUTOR_SYSTEM_PROMPT.
    # If someone edits that line, the replace silently does nothing (session 40).
    built = P.build_tutor_prompt(flavour=_flavour(cid))
    assert built != P.TUTOR_SYSTEM_PROMPT
    assert _flavour(cid) in built


ALL_PROMPTS = [
    ('TUTOR_SYSTEM_PROMPT', P.TUTOR_SYSTEM_PROMPT),
    ('CLI_TUTOR_SYSTEM_PROMPT', P.CLI_TUTOR_SYSTEM_PROMPT),
    ('build_tutor_prompt(cli=True)', P.build_tutor_prompt(cli=True)),
] + [(cid, P.build_tutor_prompt(flavour=_flavour(cid))) for cid in CLASSES]


# ids= gives each case a short name in the output, instead of the whole prompt.
@pytest.mark.parametrize('name, prompt', ALL_PROMPTS, ids=[name for name, _ in ALL_PROMPTS])
def test_every_tutor_prompt_says_who_sophie_is_named_after(name, prompt):
    # The prompts have drifted apart three times; asked "why Sophie?" without
    # this line the model invents a reason.
    assert 'Sophie Germain' in prompt, name


def test_a_verdict_counts_only_as_the_very_last_thing():
    assert P.strip_signal('Well done, that is right.\n[CORRECT]') == ('Well done, that is right.', True)
    assert P.strip_signal('Not quite.\n[WRONG]') == ('Not quite.', False)
    text, correct = P.strip_signal('[CORRECT] Now try the next one: what is 3 x 4?')
    assert correct is None and '[CORRECT]' not in text


def test_open_question_marker_gives_no_verdict():
    assert P.strip_signal('Both are fair choices.\n[OPEN]') == ('Both are fair choices.', None)


def test_a_reply_that_is_only_a_marker_gets_words_not_a_blank_bubble():
    text, correct = P.tutor_reply('[CORRECT]')
    assert text and correct is True
    text, correct = P.tutor_reply('')
    assert text and correct is None


def test_hint_ladder_climbs_one_rung_per_wrong_answer_and_stops_at_the_top():
    assert P.hint_note(0) == ''
    rungs = [P.hint_note(n) for n in (1, 2, 3)]
    assert len(set(rungs)) == 3 and all(rungs)
    assert P.hint_note(99) == P.hint_note(3)
