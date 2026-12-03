import sqlite3
import pytest 
import users 

@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(users, 'DB_PATH', tmp_path / 'users.db')
    users.init()

def _role(user_id):
    conn = sqlite3.connect(users.DB_PATH)
    try:
        return conn.execute('SELECT role FROM users WHERE id = ?', (user_id,)).fetchone()[0]
    finally:
        conn.close()

def test_the_first_account_becomes_admin_whatever_role_is_asked():
    uid = users.create_user('first', 'password123', role='student')
    assert _role(uid) == 'admin'

def test_later_accounts_keep_the_role_they_asked_for():
    users.create_user('first', 'password123')
    uid = users.create_user('second', 'password123', role='student')
    assert _role(uid) == 'student'

def test_a_short_password_is_refused():
    with pytest.raises(users.UserError):
        users.create_user('budl', 'short')

def test_usernames_ignore_case_so_a_twin_is_refused():
    users.create_user('Sophie', 'password123')
    with pytest.raises(users.UserError):
        users.create_user('sophie', 'password123')

def test_the_right_password_logs_in_and_a_wrong_one_does_not():
    uid = users.create_user('budl', 'password123')
    assert users.authenticate('budl', 'password123') == uid
    assert users.authenticate('budl', 'password1234') is None 
    assert users.authenticate('nobody', 'password1235') is None 

def test_passwords_are_stored_hashed_not_plain():
    uid = users.create_user('budi', 'password123')
    conn = sqlite3.connect(users.DB_PATH)
    stored = conn.execute('SELECT password_hash FROM users WHERE id = ?', (uid,)).fetchone()[0]
    conn.close()
    assert 'password123' not in stored
    assert stored.startswith('scrypt$')

def test_a_google_account_can_never_log_in_with_a_password():
    users.user_for_google('google-sub-123456', 'budi@example.com')
    assert users.authenticate('budi@example.com', '!oauth') is None 
    assert users.authenticate('budi@example.com', '') is None 

def test_the_same_google_user_gets_the_same_account_back():
    first = users.user_for_google('google-sub-123456', 'budi@example.com')
    again = users.user_for_google('google-sub-123456', 'budi@example.com')
    assert first == again 

def test_a_session_token_finds_its_user_until_logout():
    uid = users.create_user('budi', 'password123')
    token = users.create_session(uid)
    assert users.user_for_token(token)['id'] == uid 
    users.delete_session(token)
    assert users.user_for_token(token) is None 

def test_an_expired_session_is_refused(monkeypatch):
    uid = users.create_user('budi', 'password123')
    monkeypatch.setattr(users, 'SESSION_TTL_SECONDS', -1)   # born already expired
    token = users.create_session(uid)
    assert users.user_for_token(token) is None


def test_the_same_guest_name_resumes_the_same_account():
    first_id, _ = users.create_guest('Budi')
    again_id, _ = users.create_guest('  Budi ')   # extra spaces are tidied away
    assert first_id == again_id


def test_a_guest_never_takes_over_a_real_account_with_that_name():
    real_id = users.create_user('Budi', 'password123')
    guest_id, guest_name = users.create_guest('Budi')
    assert guest_id != real_id
    assert guest_name.startswith('Budi #')


def test_the_admin_login_is_shut_while_adpass_is_empty(monkeypatch):
    # An empty ADPASS must not mean "an empty password works".
    monkeypatch.setenv('ADPASS', '')
    assert users.authenticate('4dmin', '') is None
    monkeypatch.setenv('ADPASS', 'lab-secret-1')
    assert users.authenticate('4dmin', 'lab-secret-1') is not None
    assert users.authenticate('4dmin', 'wrong') is None
