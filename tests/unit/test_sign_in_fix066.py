"""FIX-066: sign-in on in production, the owner made only by a one-time token,
a sign-in limit, and a password change.

The invariants, each checked through the HTTP routes rather than the helpers:
- production (Railway's environment "production") refuses to start the app
  while AUTH_REQUIRED is off; elsewhere the app starts as before;
- an empty users.db makes no owner by signup: only a token minted by the
  operator does, once, before it expires, and never a second owner;
- after five wrong passwords for an account, or twenty from one address, the
  next try waits, the right password too, with a plain message; after the wait
  the right password signs in (nobody is locked out for good);
- a password change needs a session and the old password, and signs the
  account's other sessions out.
"""
import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

PW = "hunter2longer"


@pytest.fixture()
def store(tmp_path, monkeypatch):
    from services.data.stores import user_store
    monkeypatch.setattr(user_store, "_DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(user_store, "_conn_holder", {"conn": None})
    clock = {"now": 1_800_000_000.0}
    monkeypatch.setattr(user_store, "_now_epoch", lambda: clock["now"])
    user_store.clock = clock
    return user_store


@pytest.fixture()
def client(store, tmp_path, monkeypatch):
    from services.data.stores import atlas_store
    monkeypatch.setattr(atlas_store, "_DB_PATH", tmp_path / "atlas.db")
    monkeypatch.setattr(atlas_store, "_conn_holder", {"conn": None})
    atlas_store._reset_for_tests()
    from services.api.routes.auth_api import router
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _signup(client, email="me@x.com", code=None):
    return client.post("/auth/signup", json={
        "email": email, "password": PW, "display_name": "Me",
        "invite_code": code, "remember_me": True, "consent": True})


def _login(client, email="me@x.com", pw=PW, addr=None):
    headers = {"X-Forwarded-For": addr} if addr else {}
    return client.post("/auth/login", headers=headers, json={
        "email": email, "password": pw, "remember_me": False})


def _owner(client, store, email="me@x.com"):
    r = _signup(client, email, store.create_owner_token())
    assert r.status_code == 200, r.text
    return r.json()["token"]


# -- 1. Production refuses to start without sign-in ---------------------------

def test_production_refuses_to_start_while_sign_in_is_off(monkeypatch):
    from core.config import settings
    from services.api import server
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    monkeypatch.setattr(settings, "AUTH_REQUIRED", False, raising=False)
    started = []
    for step in ("_log_volume_check", "_log_api_usage_check", "_log_run_history_check",
                 "_log_lens_check", "_ensure_calendar_file"):
        monkeypatch.setattr(server, step, lambda step=step: started.append(step))
    monkeypatch.setattr(server, "_acquire_singleton_lock", lambda: started.append("lock") and False)
    with pytest.raises(RuntimeError, match="AUTH_REQUIRED"):
        with TestClient(server.app):
            pass
    assert started == [], "the refusal comes before any start-up step"


def test_the_sign_in_check_passes_with_sign_in_on_or_outside_production(monkeypatch):
    from core.config import settings
    from services.api.auth import assert_sign_in_posture
    monkeypatch.delenv("RAILWAY_ENVIRONMENT", raising=False)
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True, raising=False)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    assert_sign_in_posture()
    monkeypatch.setattr(settings, "AUTH_REQUIRED", False, raising=False)
    for name in ("staging", ""):
        monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", name)
        assert_sign_in_posture()
    monkeypatch.delenv("RAILWAY_ENVIRONMENT_NAME")
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "Production")      # Railway's older name
    with pytest.raises(RuntimeError):
        assert_sign_in_posture()


# -- 2. The owner account comes only from a one-time token --------------------

def test_an_empty_users_db_makes_no_owner_by_signup(client, store):
    for code in (None, "", "own_" + "A" * 32, "inv_made_up"):
        r = _signup(client, code=code)
        assert r.status_code == 403, (code, r.text)
    assert store.count_users() == 0
    assert store.owner_ids() == []


def test_the_owner_token_makes_the_owner_once(client, store):
    from core.config import settings
    code = store.create_owner_token()
    r = _signup(client, "boss@x.com", code)
    assert r.status_code == 200, r.text
    assert r.json()["user"]["role"] == "owner"
    assert r.json()["user"]["user_id"] == settings.PORTFOLIO_DEFAULT_USER_ID
    assert _signup(client, "other@x.com", code).status_code == 403
    assert store.owner_ids() == [settings.PORTFOLIO_DEFAULT_USER_ID]
    assert store.count_users() == 1


def test_the_owner_token_expires(client, store):
    code = store.create_owner_token()
    store.clock["now"] += 61 * 60
    assert _signup(client, code=code).status_code == 403
    assert store.owner_ids() == []


def test_no_second_owner_from_a_token(client, store):
    first, second = store.create_owner_token(), store.create_owner_token()
    assert _signup(client, "a@x.com", first).status_code == 200
    assert _signup(client, "b@x.com", second).status_code == 403
    with pytest.raises(ValueError):
        store.create_owner_token()
    assert len(store.owner_ids()) == 1


def test_a_taken_email_does_not_spend_the_owner_token(client, store):
    code = store.create_owner_token()
    store.create_user("taken@x.com", PW, "Member")      # e.g. left from an old owner
    assert _signup(client, "taken@x.com", code).status_code == 409
    assert _signup(client, "new@x.com", code).status_code == 200


def test_the_owner_token_is_stored_only_as_a_hash(client, store):
    code = store.create_owner_token()
    conn = sqlite3.connect(str(store.db_path()))
    dump = "\n".join(conn.iterdump())
    conn.close()
    assert code not in dump and code[4:] not in dump


def test_invites_still_work_after_the_owner(client, store):
    tok = _owner(client, store)
    inv = client.post("/auth/invites", headers={"Authorization": f"Bearer {tok}"}).json()["code"]
    r = _signup(client, "f@x.com", inv)
    assert r.status_code == 200 and r.json()["user"]["role"] == "member"


# -- 3. The sign-in limit -----------------------------------------------------

def test_five_wrong_tries_then_the_right_password_waits_then_signs_in(client, store):
    _owner(client, store)
    for _ in range(5):
        assert _login(client, pw="wrong-password").status_code == 401
    r = _login(client)                                  # the right one, too soon
    assert r.status_code == 429
    assert "Too many sign-in attempts" in r.json()["detail"]
    assert "15 minutes" in r.json()["detail"]
    assert int(r.headers["Retry-After"]) == 15 * 60
    store.clock["now"] += 15 * 60 + 1
    assert _login(client).status_code == 200


def test_the_wait_counts_from_the_oldest_wrong_try(client, store):
    _owner(client, store)
    for _ in range(5):
        assert _login(client, pw="wrong-password").status_code == 401
        store.clock["now"] += 60                         # one a minute
    r = _login(client)                                   # 5 min after the first
    assert r.status_code == 429
    assert 9 * 60 <= int(r.headers["Retry-After"]) <= 10 * 60
    assert "10 minutes" in r.json()["detail"]


def test_four_wrong_tries_do_not_wait_and_a_success_starts_again(client, store):
    _owner(client, store)
    for _ in range(4):
        assert _login(client, pw="wrong-password").status_code == 401
    assert _login(client).status_code == 200
    for _ in range(4):
        assert _login(client, pw="wrong-password").status_code == 401
    assert _login(client).status_code == 200


def test_the_account_limit_holds_across_addresses(client, store):
    _owner(client, store)
    for i in range(5):
        assert _login(client, pw="wrong-password", addr=f"203.0.113.{i + 1}").status_code == 401
    assert _login(client, addr="198.51.100.7").status_code == 429


def test_one_address_spraying_accounts_waits(client, store):
    _owner(client, store)
    for i in range(20):
        r = _login(client, email=f"nobody{i}@x.com", addr="203.0.113.9")
        assert r.status_code == 401
    assert _login(client, addr="203.0.113.9").status_code == 429
    assert _login(client, addr="198.51.100.7").status_code == 200


def test_the_address_is_the_rightmost_public_one(client, store):
    """A client can put anything at the left of X-Forwarded-For; the proxy adds
    the address it saw at the right. Rotating the left part changes nothing."""
    _owner(client, store)
    for i in range(20):
        _login(client, email=f"nobody{i}@x.com", addr=f"192.0.2.{i}, 203.0.113.9, 10.1.2.3")
    assert _login(client, addr="198.51.100.200, 203.0.113.9").status_code == 429


def test_without_a_public_address_only_the_account_limit_applies(client, store):
    """Behind a proxy that names no client, every request would share one
    address: an address limit would then stop everybody's sign-in."""
    _owner(client, store)
    for i in range(25):
        assert _login(client, email=f"nobody{i}@x.com", addr="10.0.0.5").status_code == 401
    assert _login(client, addr="10.0.0.5").status_code == 200


def test_the_failures_are_stored_without_the_email_or_address(client, store):
    _owner(client, store)
    _login(client, email="secret.person@x.com", pw="wrong-password", addr="203.0.113.77")
    conn = sqlite3.connect(str(store.db_path()))
    rows = conn.execute("SELECT * FROM login_failures").fetchall()
    conn.close()
    assert rows
    flat = repr(rows)
    assert "secret.person" not in flat and "203.0.113.77" not in flat


# -- 4. Changing the password -------------------------------------------------

def _change(client, tok, old, new):
    headers = {"Authorization": f"Bearer {tok}"} if tok else {}
    return client.post("/auth/password", headers=headers,
                       json={"old_password": old, "new_password": new})


def test_a_password_change_needs_a_session(client, store):
    _owner(client, store)
    assert _change(client, None, PW, "a-new-password-1").status_code == 401
    assert _login(client).status_code == 200


def test_a_password_change_needs_the_old_password(client, store):
    tok = _owner(client, store)
    r = _change(client, tok, "not-the-old-one", "a-new-password-1")
    assert r.status_code == 400                    # not 401 (signs out), not 403 (key prompt)
    assert "old password" in r.json()["detail"].lower()
    assert _login(client).status_code == 200
    assert _login(client, pw="a-new-password-1").status_code == 401


def test_a_password_change_takes_effect_and_signs_other_sessions_out(client, store):
    tok = _owner(client, store)
    other = _login(client).json()["token"]
    r = _change(client, tok, PW, "a-new-password-1")
    assert r.status_code == 200, r.text
    assert _login(client, pw=PW).status_code == 401
    assert _login(client, pw="a-new-password-1").status_code == 200
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 200
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {other}"}).status_code == 401


def test_a_new_password_must_be_long_enough_and_new(client, store):
    tok = _owner(client, store)
    assert _change(client, tok, PW, "short").status_code == 422
    assert _change(client, tok, PW, PW).status_code == 400
    assert _login(client).status_code == 200


def test_wrong_old_passwords_count_toward_the_limit(client, store):
    tok = _owner(client, store)
    for _ in range(5):
        assert _change(client, tok, "not-the-old-one", "a-new-password-1").status_code == 400
    assert _change(client, tok, PW, "a-new-password-1").status_code == 429
    assert _login(client).status_code == 429


# -- 5. The operator's script -------------------------------------------------

def test_the_script_mints_one_code_and_refuses_once_an_owner_exists(client, store, capsys):
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "owner_token.py"
    spec = importlib.util.spec_from_file_location("owner_token_fix066", path)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    assert script.main() == 0
    code = capsys.readouterr().out.split(": ", 1)[1].split()[0]
    assert code.startswith("own_")
    assert _signup(client, "boss@x.com", code).status_code == 200
    assert script.main() == 2
    assert "owner account exists" in capsys.readouterr().err


# -- 6. Which address is counted behind Railway (FIX-069) ----------------------
# Railway's edge names the visitor in X-Real-IP. Its X-Forwarded-For ends in an
# address that changes from one request to the next (FIX-066-W1: one visitor
# fell under 8 address keys), so the rightmost public forwarded entry is only
# the fallback for a run without X-Real-IP.

def _login_h(client, headers, email="me@x.com", pw=PW):
    """Sign in with headers given as (name, value) pairs: a name may repeat."""
    return client.post("/auth/login", headers=headers, json={
        "email": email, "password": pw, "remember_me": False})


def _spray(client, headers_for):
    """Twenty wrong sign-ins on twenty accounts that do not exist."""
    for i in range(20):
        assert _login_h(client, headers_for(i), email=f"nobody{i}@x.com").status_code == 401


def test_one_x_real_ip_is_one_address_whatever_the_forwarded_tail(client, store):
    _owner(client, store)
    _spray(client, lambda i: [("X-Real-IP", "203.0.113.9"),
                              ("X-Forwarded-For", f"203.0.113.9, 198.51.100.{i + 1}")])
    assert _login_h(client, [("X-Real-IP", "203.0.113.9"),
                             ("X-Forwarded-For", "203.0.113.9, 198.51.100.99")]).status_code == 429
    assert _login_h(client, [("X-Real-IP", "198.51.100.7"),
                             ("X-Forwarded-For", "198.51.100.7, 198.51.100.99")]).status_code == 200


def test_an_ipv6_x_real_ip_counts_its_whole_64(client, store):
    _owner(client, store)
    _spray(client, lambda i: [("X-Real-IP", f"2001:db8:1:2::{i + 1:x}")])
    assert _login_h(client, [("X-Real-IP", "2001:db8:1:2:ffff::1")]).status_code == 429
    assert _login_h(client, [("X-Real-IP", "2001:db8:1:3::1")]).status_code == 200


def test_only_the_last_x_real_ip_counts(client, store):
    """A client may send its own X-Real-IP; a proxy that adds one adds it last."""
    _owner(client, store)
    _spray(client, lambda i: [("X-Real-IP", f"192.0.2.{i}"), ("X-Real-IP", "203.0.113.9")])
    assert _login_h(client, [("X-Real-IP", "192.0.2.200, 203.0.113.9")]).status_code == 429


def test_an_x_real_ip_naming_no_visitor_falls_back_to_the_forwarded_address(client, store):
    """An earlier X-Real-IP a client wrote is not used when the last names no visitor."""
    _owner(client, store)
    _spray(client, lambda i: [("X-Real-IP", f"198.51.100.{i + 1}"), ("X-Real-IP", "10.0.0.5"),
                              ("X-Forwarded-For", "203.0.113.9")])
    assert _login_h(client, [("X-Real-IP", "not-an-address"),
                             ("X-Forwarded-For", "203.0.113.9")]).status_code == 429
    assert _login_h(client, [("X-Real-IP", ""),
                             ("X-Forwarded-For", "198.51.100.7")]).status_code == 200


def test_every_forwarded_header_line_is_read(client, store):
    """B-304 (b): a proxy that adds its own X-Forwarded-For line, rather than
    appending to the client's, still decides the address counted."""
    _owner(client, store)
    _spray(client, lambda i: [("X-Forwarded-For", f"192.0.2.{i}"),
                              ("X-Forwarded-For", "203.0.113.9")])
    assert _login_h(client, [("X-Forwarded-For", "192.0.2.200"),
                             ("X-Forwarded-For", "203.0.113.9")]).status_code == 429
