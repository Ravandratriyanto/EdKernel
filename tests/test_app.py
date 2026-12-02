"""app.py — Flask routes.

Live tests (marked `live`): real Groq, through the same routes the browser uses.
Free route tests (moving over from ci/smoke_test.py) go in this file too, unmarked.

Run:   python -m pytest -m live -v
Cost:  each /api/reply is two model calls (Sophie + the side check), roughly
       3-4k tokens. The free key allows 8,000 tokens a minute, so the tests
       wait between cases (LIVE_PAUSE seconds, default 25). Never run on every push.

Every case starts with /api/start on a real class, so what gets tested is the
prompt students actually get (build_tutor_prompt + the question bank), not a
copy of TUTOR_SYSTEM_PROMPT.
"""
import copy
import os
import re
import time

import pytest

PAUSE = float(os.environ.get('LIVE_PAUSE', '25'))
BASE = {'provider': 'groq', 'model': 'openai/gpt-oss-120b',
        'curriculum_id': 'cambridge-as-p1', 'session_id': 'zz-pytest-live'}


@pytest.fixture(scope='module')
def client():
    import app as A
    # Auth is checked per request, so this only affects this test process.
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv('DEV_BYPASS_AUTH', '1')
        yield A.app.test_client()


@pytest.fixture(autouse=True)
def _pace(request):
    yield
    if request.node.get_closest_marker('live'):   # free tests don't wait
        time.sleep(PAUSE)


def reply(client, messages, text):
    r = client.post('/api/reply', json={**BASE, 'messages': copy.deepcopy(messages), 'input': text})
    assert r.status_code == 200, r.get_json()
    return r.get_json()['response']


@pytest.fixture(scope='module')
def small_talk(client):
    """The chat from the 2026-11-26 screenshot, up to the questions about her name."""
    r = client.post('/api/start', json={**BASE, 'topic': 'hi'})
    assert r.status_code == 200, r.get_json()
    return r.get_json()['messages'] + [
        {'role': 'user', 'content': 'thankyou Sophie'},
        {'role': 'assistant', 'content': "You're welcome!"},
        {'role': 'user', 'content': "you're name's Sophie right"},
        {'role': 'assistant', 'content': 'Yes, my name is Sophie. How can I help you with your maths today?'},
    ]


@pytest.mark.live
@pytest.mark.parametrize('question', [
    'not Lana or what why Sophie',       # screenshot: invented a reason, then "Go ahead!" 3/3
    'are u inspired by Sophie Rain',     # screenshot: "Go ahead!" (3/3 in the replay)
    'why are you called Sophie?',        # the plain version
])
def test_asking_about_her_name_gets_sophie_germain_not_go_ahead(client, small_talk, question):
    out = reply(client, small_talk, question)
    assert 'go ahead' not in out.lower(), out
    assert 'Germain' in out, out


@pytest.mark.live
def test_a_real_meta_question_still_gets_go_ahead(client, small_talk):
    # The rule that over-fires is right for this case; a fix must not break it.
    out = reply(client, small_talk, 'can I ask something')
    assert 'go ahead' in out.lower(), out


def test_the_chosen_language_reaches_the_model(client, monkeypatch):
    """Free: the model and the reference search are faked; this checks the plumbing only."""
    import app as A
    from core.languages import language_note, language_rule
    from core.llm.client import LLMText
    sent = []

    def fake_chat(messages, **kw):
        sent.append(copy.deepcopy(messages))
        return LLMText('Halo!')

    monkeypatch.setattr(A, 'chat', fake_chat)
    monkeypatch.setattr(A, 'retrieve', lambda *a, **k: [])
    r = client.post('/api/start', json={**BASE, 'topic': 'hi', 'language': 'id'})
    assert r.status_code == 200, r.get_json()
    assert sent[0][0]['content'].endswith(language_rule('id'))    # last, after the question bank

    sent.clear()
    r = client.post('/api/reply', json={**BASE, 'messages': r.get_json()['messages'],
                                        'input': 'x = 4', 'language': 'id'})
    assert r.status_code == 200, r.get_json()
    tutor_call = next(m for m in sent if m[0]['role'] == 'system')
    assert tutor_call[-1]['content'] == 'x = 4' + language_note('id')


def test_quiz_answers_never_reach_the_browser():
    from app import _public_questions
    full = [{'id': 'q1', 'text': 'What is 2 + 2?',
             'options': [{'letter': 'A', 'text': '3'}, {'letter': 'B', 'text': '4'}],
             'answer': 'B', 'working': '2 + 2 = 4'}]
    out = _public_questions(full)
    assert len(out) == 1
    assert not ({'answer', 'working'} & set(out[0]))
    assert out[0]['id'] == 'q1' and out[0]['text'] == 'What is 2 + 2?' and out[0]['options'] == full[0]['options']


# Common Indonesian words, and English ones that should not show up in an Indonesian reply.
_ID_WORDS = {'yang', 'dan', 'kamu', 'benar', 'betul', 'bagus', 'tepat', 'sudah', 'itu', 'ini',
             'dari', 'untuk', 'jadi', 'apa', 'dengan', 'kedua', 'sisi', 'nilai', 'coba', 'hebat'}
_EN_WORDS = {'the', 'you', 'your', 'great', 'correct', 'and', 'what', 'both', 'sides'}


def _words(text):
    return set(re.findall(r'[a-z]+', text.lower()))


@pytest.mark.live
def test_indonesian_lesson_replies_in_indonesian_and_still_marks_answers(client):
    r = client.post('/api/start', json={**BASE, 'topic': 'Selesaikan $2x + 3 = 11$', 'language': 'id'})
    assert r.status_code == 200, r.get_json()
    r = client.post('/api/reply', json={**BASE, 'messages': r.get_json()['messages'],
                                        'input': 'x = 4', 'language': 'id'})
    data = r.get_json()
    assert data['correct'] is True, data['response']
    words = _words(data['response'])
    assert words & _ID_WORDS, data['response']
    assert not words & _EN_WORDS, data['response']


@pytest.mark.live
def test_switching_to_indonesian_mid_lesson_switches_the_reply(client):
    # The lesson starts in English; /api/reply alone has to carry the switch.
    r = client.post('/api/start', json={**BASE, 'topic': 'Solve $2x + 3 = 11$'})
    assert r.status_code == 200, r.get_json()
    r = client.post('/api/reply', json={**BASE, 'messages': r.get_json()['messages'],
                                        'input': 'idk', 'language': 'id'})
    out = r.get_json()['response']
    assert _words(out) & _ID_WORDS, out
    assert not _words(out) & _EN_WORDS, out
