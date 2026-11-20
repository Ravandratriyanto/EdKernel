"""Flask smoke tests: no network, no LLM, no real database.

Each check is a bug that has shipped before (see CLAUDE.md "Things that keep
biting"). They run against a throwaway DB_DIR, so the real users.db and
session log are never touched.

Run:  python ci/smoke_test.py
"""
import os
import sys
import tempfile
from pathlib import Path

# Must be set BEFORE importing users/app: both read env vars at import time.
_TMP = tempfile.mkdtemp(prefix='edk-smoke-')
os.environ.update(DB_DIR=_TMP, ADPASS='ci-admin-pass', TEACHER_PASS='ci-teacher-pass')
os.environ.pop('DEV_BYPASS_AUTH', None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as A          # noqa: E402
import quizbank          # noqa: E402
import sessionlog        # noqa: E402
import users             # noqa: E402

SETTINGS = {'auth_required': True, 'stub_testing': False, 'rate_limiting': False,
            'password_login': True, 'guest_login': True}
A._settings.load = lambda: dict(SETTINGS)
users.init()
CHECKS = []


def check(fn):
    CHECKS.append(fn)
    return fn


def client():
    return A.app.test_client()


def login(c, username, password):
    return c.post('/api/login', json={'username': username, 'password': password})


@check
def unknown_route_is_404_not_500():
    # errorhandler(Exception) used to swallow HTTPException -> every 404 was a 500.
    # Logged in, because a logged-out request is stopped at 401 first.
    c = client()
    login(c, '4dmin', 'ci-admin-pass')
    r = c.get('/api/no-such-route')
    assert r.status_code == 404, r.status_code


@check
def api_needs_login():
    r = client().get('/api/sessions')
    assert r.status_code == 401, r.status_code


@check
def env_accounts_pass_the_lab_login_gate():
    # With password login off, only the env accounts (admin, demo teacher) get in.
    users.create_user('ci-student', 'ci-student-pass')
    SETTINGS['password_login'] = False
    try:
        assert login(client(), '4dmin', 'ci-admin-pass').status_code == 200
        assert login(client(), 'demo-teacher', 'ci-teacher-pass').status_code == 200
        assert login(client(), 'ci-student', 'ci-student-pass').status_code == 403
    finally:
        SETTINGS['password_login'] = True


@check
def wrong_password_is_rejected():
    assert login(client(), '4dmin', 'nope').status_code == 401


@check
def quiz_key_never_reaches_browser_before_submit():
    cid = 'cambridge-as-p1'
    bank = quizbank.load_quiz(cid)
    assert bank, 'no quiz bank to test with'
    c = client()
    assert c.post('/api/guest', json={'name': 'ci guest'}).status_code == 200
    r = c.post('/api/quiz/start', json={'curriculum_id': cid})
    assert r.status_code == 200, r.get_json()
    data = r.get_json()
    for q in data['questions']:
        assert 'answer' not in q and 'working' not in q, f'key leaked in {q["id"]}'
    # Submitting the bank's own answers must score full marks: marking happens
    # on the server, against the stored attempt.
    answers = {q['id']: bank[i]['answer'] for i, q in enumerate(data['questions'])}
    r = c.post('/api/quiz/submit', json={'attempt_id': data['attempt_id'], 'answers': answers})
    res = r.get_json()
    assert res['score'] == res['total'] == len(bank), res


@check
def session_log_follows_db_dir():
    assert Path(sessionlog.LOG_DIR).resolve() == Path(_TMP).resolve(), sessionlog.LOG_DIR


@check
def users_py_ends_cleanly():
    # Stray SQL has been pasted at the bottom of users.py three times.
    tail = Path(users.__file__).read_text(encoding='utf-8').rstrip().splitlines()[-1]
    assert not tail.lstrip().upper().startswith(('SELECT', 'INSERT', 'UPDATE', 'CREATE', 'DELETE')), tail


def main():
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f'  ok    {fn.__name__}')
        except Exception as e:
            failed += 1
            print(f'  FAIL  {fn.__name__}: {type(e).__name__}: {e}')
    print(f'{len(CHECKS) - failed}/{len(CHECKS)} smoke checks passed')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
