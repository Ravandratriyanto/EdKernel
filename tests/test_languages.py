"""core/languages.py — which language Sophie replies in. Free: no model calls."""
import re

import pytest

from core import languages as L
from core.prompts import build_tutor_prompt


def test_english_adds_nothing():
    assert L.language_rule('en') == '' and L.language_note('en') == ''
    assert build_tutor_prompt() == build_tutor_prompt(language='en')


@pytest.mark.parametrize('bad', [None, '', 'klingon', '../../etc'])
def test_an_unknown_language_falls_back_to_english(bad):
    assert L.normalise(bad) == 'en'
    assert L.language_rule(bad) == ''


def test_codes_ignore_case_and_spaces():
    assert L.normalise(' ID ') == 'id'


@pytest.mark.parametrize('code', [c for c in L.LANGUAGES if c != 'en'])
def test_every_language_keeps_what_the_app_reads_in_english(code):
    # strip_signal looks for the markers, and the `done` flag looks for 'Topic complete.'.
    rule = L.language_rule(code)
    for must in ('[CORRECT]', '[WRONG]', '[OPEN]', 'Topic complete.'):
        assert must in rule, must
    assert 'replaces the instruction to write in English' in rule


@pytest.mark.parametrize('cli', [False, True], ids=['web', 'cli'])
def test_the_language_rule_comes_last_in_the_prompt(cli):
    # Last, so it overrides "write in the simplest English" instead of being overridden.
    built = build_tutor_prompt(cli=cli, language='id')
    assert built.startswith(build_tutor_prompt(cli=cli))
    assert built.endswith(L.language_rule('id'))


def test_the_reply_note_names_the_language():
    assert 'Bahasa Indonesia' in L.language_note('id')


def test_example_lines_go_into_the_rule(monkeypatch):
    monkeypatch.setitem(L.LANGUAGES['min'], 'examples', ['Batua!'])
    assert '- Batua!' in L.language_rule('min')


def test_the_picker_offers_exactly_the_ready_languages():
    # Minang stays out of the picker until it has native-speaker examples.
    html = open('static/index.html', encoding='utf-8').read()
    picker = re.search(r'<select id="lang-select".*?</select>', html, re.S).group(0)
    offered = set(re.findall(r'<option value="([^"]+)"', picker))
    assert offered == {code for code, lang in L.LANGUAGES.items() if lang['ready']}
