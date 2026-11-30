"""quizbank.py — loading quiz banks from curricula/<id>/quizzes.json. Free: no model calls."""
import json

import quizbank


def _bank(tmp_path, monkeypatch, data):
    """Write `data` as a fake curricula/demo/quizzes.json and point quizbank at it."""
    (tmp_path / 'demo').mkdir()
    (tmp_path / 'demo' / 'quizzes.json').write_text(json.dumps(data), encoding='utf-8')
    monkeypatch.setattr(quizbank, 'BANK_DIR', tmp_path)


def test_missing_bank_gives_an_empty_list(tmp_path, monkeypatch):
    monkeypatch.setattr(quizbank, 'BANK_DIR', tmp_path)
    assert quizbank.load('nope') == []


def test_broken_json_gives_an_empty_list(tmp_path, monkeypatch):
    (tmp_path / 'demo').mkdir()
    (tmp_path / 'demo' / 'quizzes.json').write_text('{not json', encoding='utf-8')
    monkeypatch.setattr(quizbank, 'BANK_DIR', tmp_path)
    assert quizbank.load('demo') == []


def test_a_bank_that_is_not_a_list_gives_an_empty_list(tmp_path, monkeypatch):
    _bank(tmp_path, monkeypatch, {'q': 1})
    assert quizbank.load('demo') == []


def test_quiz_names_keep_file_order_without_duplicates(tmp_path, monkeypatch):
    _bank(tmp_path, monkeypatch, [{'quiz': 'B'}, {'quiz': 'A'}, {'quiz': 'B'}])
    assert quizbank.names('demo') == ['B', 'A']


def test_question_without_a_quiz_name_counts_as_quiz(tmp_path, monkeypatch):
    _bank(tmp_path, monkeypatch, [{'id': 'q1'}, {'quiz': 'Lines', 'id': 'q2'}])
    assert quizbank.names('demo') == ['Quiz', 'Lines']
    assert [q['id'] for q in quizbank.load_quiz('demo', 'Quiz')] == ['q1']


def test_unknown_quiz_name_falls_back_to_the_first_quiz(tmp_path, monkeypatch):
    _bank(tmp_path, monkeypatch, [{'quiz': 'Lines', 'id': 'q1'}, {'quiz': 'Circles', 'id': 'q2'}])
    assert [q['id'] for q in quizbank.load_quiz('demo', 'no such quiz')] == ['q1']


def test_pick_returns_the_first_n_questions(tmp_path, monkeypatch):
    _bank(tmp_path, monkeypatch, [{'id': f'q{i}'} for i in range(10)])
    assert [q['id'] for q in quizbank.pick('demo', 3)] == ['q0', 'q1', 'q2']
