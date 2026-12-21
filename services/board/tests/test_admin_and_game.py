"""Admin login and controls (D-056, D-057) and the game layer: ranks, feed, awards (D-058)."""

import asyncio
import json
import logging
import time

import admin_auth
import pytest
from admin_test_data import ADMIN_HASH, ADMIN_PASSWORD
from fastapi.testclient import TestClient
from load_profile import event

KEY = "test-host-key"
HOST = {"X-Host-Key": KEY}


def run(coro):
    return asyncio.run(coro)


def client_for(mod, board):
    # The peer is Traefik inside the cluster, as on AWS, so X-Forwarded-For counts (D-073).
    return TestClient(
        mod.create_app(board), raise_server_exceptions=False, client=("10.42.0.9", 50000)
    )


def login(c, password=ADMIN_PASSWORD, **headers):
    return c.post("/admin/login", json={"password": password}, headers=headers)


def admin(c):
    """Log in; return the headers an admin page sends with every change."""
    resp = login(c)
    assert resp.status_code == 200, resp.text
    return {"X-CSRF-Token": resp.json()["csrf"]}


def add_player(b, pid, name, bot=False, score=None, color="#4dabff"):
    async def go():
        await b.r.hset("storm:players", pid, json.dumps({"name": name, "color": color, "bot": bot}))
        if score is not None:
            await b.r.zadd("storm:score", {pid: score})

    run(go())


# ---- password hash, sessions, limiter (unit) --------------------------------------------------


def test_d_056_password_hash_round_trip():
    h = admin_auth.hash_password("s3cret-but-long", iterations=admin_auth.MIN_ITERATIONS)
    assert h.startswith("pbkdf2_sha256$100000$") and "s3cret" not in h
    assert admin_auth.verify_password("s3cret-but-long", h)
    assert not admin_auth.verify_password("s3cret-but-lonG", h)
    assert not admin_auth.verify_password("", h)
    assert not admin_auth.verify_password("x" * (admin_auth.MAX_PASSWORD + 1), h)
    again = admin_auth.hash_password("s3cret-but-long", iterations=admin_auth.MIN_ITERATIONS)
    assert again != h  # a fresh salt every time
    assert admin_auth.ITERATIONS >= 600_000  # the default the CLI writes


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "md5$1$x$y",
        "pbkdf2_sha256$abc$c2FsdA$aGFzaA",
        "pbkdf2_sha256$1000$c2FsdHNhbHRzYWx0c2FsdA$" + "A" * 43,  # too few iterations
        "pbkdf2_sha256$100000$c2FsdA$" + "A" * 43,  # salt too short
        "pbkdf2_sha256$100000$c2FsdHNhbHRzYWx0c2FsdA$aGFzaA",  # hash too short
    ],
)
def test_d_056_malformed_hash_is_refused(bad):
    with pytest.raises(ValueError):
        admin_auth.parse_hash(bad)


class Clock:
    def __init__(self, now=1_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


def test_d_056_session_tokens_are_signed_and_expire():
    clock = Clock()
    s = admin_auth.Sessions("host-key", ADMIN_HASH, clock=clock)
    token, expires = s.issue()
    session = s.verify(token)
    assert session and session["expires"] == expires == clock.now + admin_auth.SESSION_SECONDS
    v, exp, nonce, sig = token.split(".")
    assert s.verify(f"{v}.{int(exp) + 3600}.{nonce}.{sig}") is None  # longer expiry: bad signature
    assert s.verify(f"{v}.{exp}.{nonce}x.{sig}") is None
    assert s.verify(token[:-2] + ("AA" if token[-2:] != "AA" else "BB")) is None
    for junk in (None, "", "v1.1.2", "v2." + token[3:], "x" * 300):
        assert s.verify(junk) is None
    assert admin_auth.Sessions("other-key", ADMIN_HASH, clock=clock).verify(token) is None
    rotated = admin_auth.hash_password("another password", iterations=admin_auth.MIN_ITERATIONS)
    assert admin_auth.Sessions("host-key", rotated, clock=clock).verify(token) is None
    restarted = admin_auth.Sessions("host-key", ADMIN_HASH, clock=clock)
    assert restarted.verify(token) is not None  # a board restart keeps the projector logged in
    clock.now = expires
    assert s.verify(token) is None


def test_d_056_csrf_and_logout():
    s = admin_auth.Sessions("host-key", ADMIN_HASH)
    token, _ = s.issue()
    nonce = s.verify(token)["nonce"]
    assert s.check_csrf(nonce, s.csrf(nonce))
    assert not s.check_csrf(nonce, "") and not s.check_csrf(nonce, None)
    other, _ = s.issue()
    assert not s.check_csrf(nonce, s.csrf(s.verify(other)["nonce"]))
    s.revoke(token)
    assert s.verify(token) is None and s.verify(other) is not None


def test_d_056_login_limiter_per_client_and_global():
    lim, t = admin_auth.LoginLimiter(), 0.0
    for _ in range(4):
        lim.failure("1.1.1.1", t)
    assert lim.retry_after("1.1.1.1", t) == 0
    lim.failure("1.1.1.1", t)
    assert lim.retry_after("1.1.1.1", t) == 900 and lim.retry_after("2.2.2.2", t) == 0
    assert lim.retry_after("1.1.1.1", t + 899.5) == 1
    assert lim.retry_after("1.1.1.1", t + 900) == 0
    lim.failure("3.3.3.3", t)
    lim.success("3.3.3.3")  # a good login forgets earlier failures
    for _ in range(4):
        lim.failure("3.3.3.3", t)
    assert lim.retry_after("3.3.3.3", t) == 0
    spray = admin_auth.LoginLimiter()
    for i in range(25):  # one guess each from 25 forged addresses
        spray.failure(f"10.0.0.{i}", 50.0)
    assert spray.retry_after("8.8.8.8", 50.0) == 300  # everybody waits


def test_d_056_hash_cli(monkeypatch, capsys):
    answers = iter(["short", "long enough password", "long enough password"])
    monkeypatch.setattr("getpass.getpass", lambda prompt="": next(answers))
    assert admin_auth._cli(["admin_auth.py", "hash"]) == 1  # under 12 characters
    assert admin_auth._cli(["admin_auth.py", "hash"]) == 0
    printed = capsys.readouterr().out.strip()
    assert admin_auth.parse_hash(printed)[0] == admin_auth.ITERATIONS
    answers = iter(["long enough password", "a different one!!"])
    assert admin_auth._cli(["admin_auth.py", "hash"]) == 1
    assert admin_auth._cli(["admin_auth.py"]) == 2


# ---- login over HTTP --------------------------------------------------------------------------


def test_d_056_login_sets_a_strict_http_only_cookie(mod, make_board):
    with client_for(mod, make_board()) as c:
        assert c.get("/admin/session").status_code == 401
        assert c.get("/board", follow_redirects=False).status_code == 302
        resp = login(c)
        assert resp.status_code == 200 and resp.json()["admin"] is True
        cookie = resp.headers["set-cookie"].lower()
        assert "storm_admin=" in cookie and "httponly" in cookie and "samesite=strict" in cookie
        assert "max-age=28800" in cookie and "secure" not in cookie  # plain HTTP (D-017)
        session = c.get("/admin/session").json()
        assert session["csrf"] == resp.json()["csrf"] and session["expires"] > time.time()
        page = c.get("/board")
        assert page.status_code == 200 and page.headers["x-frame-options"] == "DENY"


def test_d_056_secure_cookie_behind_https(mod, make_board):
    with client_for(mod, make_board()) as c:
        resp = login(c, **{"X-Forwarded-Proto": "https"})
        assert "secure" in resp.headers["set-cookie"].lower()


def test_d_056_wrong_password_and_lockout(mod, make_board, caplog):
    caplog.set_level(logging.DEBUG)
    with client_for(mod, make_board()) as c:
        for _ in range(5):
            bad = login(c, "guess-guess-guess")
            assert (bad.status_code, bad.json()) == (401, {"detail": "Wrong password"})
        locked = login(c)  # even the right password waits out the lock
        assert locked.status_code == 429 and int(locked.headers["retry-after"]) > 800
        assert "storm_admin" not in c.cookies
        assert login(c, **{"X-Forwarded-For": "203.0.113.9"}).status_code == 200  # other client
    text = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("storm"))
    assert ADMIN_PASSWORD not in text and "guess-guess-guess" not in text and KEY not in text
    assert "admin login refused" in text and "admin login ok" in text


def test_d_056_login_input_checks(mod, make_board):
    with client_for(mod, make_board()) as c:
        assert c.post("/admin/login", content=b"not json").status_code == 400
        assert c.post("/admin/login", json=["x"]).status_code == 400
        assert c.post("/admin/login", json={}).status_code == 400
        assert c.post("/admin/login", json={"password": 5}).status_code == 400
        big = c.post("/admin/login", content=b'{"password": "' + b"x" * 4000 + b'"}')
        assert big.status_code == 413
        evil = login(c, Origin="http://evil.example")
        assert (evil.status_code, evil.json()["detail"]) == (403, "Cross-site request refused")
        assert login(c, Origin="http://testserver").status_code == 200


def test_d_056_host_actions_need_the_csrf_token(mod, make_board):
    b = make_board()
    with client_for(mod, b) as c:
        csrf = admin(c)
        no_token = c.post("/host/start")
        assert no_token.status_code == 403 and "CSRF" in no_token.json()["detail"]
        assert c.post("/host/start", headers={"X-CSRF-Token": "forged"}).status_code == 403
        cross = c.post("/host/start", headers={**csrf, "Origin": "http://evil.example"})
        assert cross.status_code == 403
        assert c.post("/host/start", headers=csrf).json()["round"] == 1
        same = {**csrf, "Origin": "http://testserver"}
        assert c.post("/host/reset", headers=same).status_code == 200


def test_d_056_key_in_the_url_is_refused_with_a_hint(mod, make_board):
    with client_for(mod, make_board()) as c:
        resp = c.post(f"/host/start?key={KEY}")
        assert resp.status_code == 403 and "/admin" in resp.json()["detail"]
        assert c.post("/host/start", headers=HOST).status_code == 200  # scripts use the header


def test_d_056_logout_ends_the_session(mod, make_board):
    with client_for(mod, make_board()) as c:
        csrf = admin(c)
        token = c.cookies["storm_admin"]
        assert c.post("/admin/logout").status_code == 403  # needs the CSRF token too
        out = c.post("/admin/logout", headers=csrf)
        assert out.status_code == 200 and "storm_admin" not in c.cookies
        c.cookies.set("storm_admin", token)  # a copied cookie no longer works
        assert c.get("/admin/session").status_code == 401
        assert c.post("/host/start", headers=csrf).status_code == 403


def test_d_056_projector_stream_needs_the_admin(mod, make_board):
    with client_for(mod, make_board()) as c:
        assert c.get("/events").status_code == 403
        assert c.get("/events", headers={"X-Host-Key": "nope"}).status_code == 403
        assert c.get("/host/players").status_code == 403 and c.get("/host/audit").status_code == 403
        assert c.get("/lite").status_code == 200 and c.get("/qr.svg").status_code == 200  # public


def test_d_056_non_ascii_input_fails_closed_not_500(mod, make_board):
    s = admin_auth.Sessions("k", ADMIN_HASH)
    assert s.verify("v1.9999999999.a.\u00e9") is None  # compare_digest raises on non-ASCII text
    assert s.check_csrf("nonce", "\u00e9") is False
    assert admin_auth.verify_password("\ud800 lone surrogate", ADMIN_HASH) is False
    odd = {"cookie": 'storm_admin="v1.9999999999.a.\\303\\251"'}  # unquotes to non-ASCII
    with client_for(mod, make_board()) as c:
        assert c.get("/board", headers=odd, follow_redirects=False).status_code == 302
        assert c.get("/host/players", headers=odd).status_code == 403
        assert c.get("/events", headers=odd).status_code == 403
        csrf = admin(c)
        bad = c.post("/host/start", headers={"X-CSRF-Token": "\u00e9".encode("latin-1")})
        assert bad.status_code == 403
        assert c.post("/host/start", headers=csrf).status_code == 200
    with client_for(mod, make_board()) as c:
        body = b'{"password": "\\ud800 lone surrogate"}'
        resp = c.post("/admin/login", content=body, headers={"content-type": "application/json"})
        assert resp.status_code == 401  # a wrong password, counted by the limiter


def test_d_056_wrong_host_keys_are_limited_like_passwords(mod, make_board):
    b = make_board()
    with client_for(mod, b) as c:
        csrf = admin(c)  # logged in before the guessing starts
        for _ in range(admin_auth.LoginLimiter.PER_CLIENT):
            assert c.get("/host/players", headers={"X-Host-Key": "guess"}).status_code == 403
        locked = c.get("/host/players", headers={"X-Host-Key": "guess"})
        assert locked.status_code == 429 and int(locked.headers["retry-after"]) > 0
        assert c.get("/host/players", headers=HOST).status_code == 429  # no more tries for now
        assert login(c).status_code == 429  # the same limit as the login form
        assert c.get("/host/players").status_code == 200  # the open session keeps working
        assert c.post("/host/start", headers=csrf).status_code == 200
        refused = [e for e in b.audit if e["action"] == "host key" and not e["ok"]]
        assert len(refused) == admin_auth.LoginLimiter.PER_CLIENT
        assert KEY not in json.dumps(list(b.audit)) and "guess" not in json.dumps(list(b.audit))


def test_d_056_local_only_hash_is_refused_in_the_cluster(mod):
    import pathlib

    compose = pathlib.Path(__file__).resolve().parents[3] / "docker-compose.yml"
    line = next(x for x in compose.read_text().splitlines() if "ADMIN_PASSWORD_HASH:" in x)
    assert f"$${admin_auth.LOCAL_ONLY_SALT}$$" in line  # the constant matches compose
    local = f"pbkdf2_sha256${admin_auth.ITERATIONS}${admin_auth.LOCAL_ONLY_SALT}$" + "A" * 43
    env = {"HOST_KEY": "k", "ADMIN_PASSWORD_HASH": local}
    with pytest.raises(ValueError, match="local-only"):
        mod.load_settings({**env, "K8S_MODE": "on"})
    assert mod.load_settings({**env, "K8S_MODE": "off"}).admin_password_hash == local


# ---- admin controls (D-057) ----------------------------------------------------------------


def test_d_057_lock_joining(mod, make_board):
    b = make_board()
    with client_for(mod, b) as c:
        csrf = admin(c)
        assert c.post("/host/lock", json={"locked": "yes"}, headers=csrf).status_code == 400
        assert c.post("/host/lock", json={"locked": True}, headers=csrf).json() == {"locked": True}
        assert c.portal.call(b.r.get, "storm:join_locked") == "1"
        assert c.get("/lite").json()["locked"] is True
        assert c.post("/host/lock", json={"locked": False}, headers=csrf).json()["locked"] is False
        assert c.portal.call(b.r.exists, "storm:join_locked") == 0


def test_d_057_kick_removes_the_player_and_blocks_their_taps(mod, make_board):
    b = make_board()
    add_player(b, "p1", "Rude", score=40)
    add_player(b, "p2", "Kind", score=30)
    run(b.refresh_players())
    with client_for(mod, b) as c:
        csrf = admin(c)
        assert c.post("/host/kick", json={"id": "nobody"}, headers=csrf).status_code == 404
        assert c.post("/host/kick", json={}, headers=csrf).status_code == 400
        assert c.post("/host/kick", json={"id": "p1"}, headers=csrf).json() == {"kicked": "Rude"}
        assert c.portal.call(b.r.hexists, "storm:players", "p1") == 0
        assert c.portal.call(b.r.zscore, "storm:score", "p1") is None
        assert 0 < c.portal.call(b.r.ttl, "storm:kicked:p1") <= 60
        assert [r["name"] for r in b.leaders] == ["Kind"] and b.ranks == {"p2": (1, 30)}
        listing = c.get("/host/players").json()
        assert [p["name"] for p in listing["players"]] == ["Kind"] and listing["count"] == 1
        audit = c.get("/host/audit").json()["entries"]
        assert audit[0]["action"] == "kick Rude (session)" and audit[0]["ok"] is True


def test_d_057_player_list_is_sorted_by_score(mod, make_board):
    b = make_board()
    add_player(b, "a", "Zed", score=5)
    add_player(b, "b", "amy", score=50)
    add_player(b, "c", "BOT-x-01", bot=True)
    with client_for(mod, b) as c:
        body = c.get("/host/players", headers=HOST).json()
    assert [(p["name"], p["score"]) for p in body["players"]] == [
        ("amy", 50),
        ("Zed", 5),
        ("BOT-x-01", 0),
    ]
    assert (body["count"], body["humans"]) == (3, 2)


def test_d_057_announcement_is_cleaned_shown_and_expires(mod, make_board):
    b = make_board()
    with client_for(mod, b) as c:
        csrf = admin(c)
        body = {"text": "  Final\n30 s!\x00 " + "x" * 200}
        sent = c.post("/host/announce", json=body, headers=csrf)
        text = sent.json()["announce"]
        assert text.startswith("Final 30 s! x") and len(text) == 80
        assert c.get("/lite").json()["msg"] == text
        assert c.post("/host/announce", json={"text": ""}, headers=csrf).json()["announce"] is None
        assert c.get("/lite").json()["msg"] is None
        assert c.post("/host/announce", json={"text": 5}, headers=csrf).status_code == 400
    b.set_announcement("<b>hi</b>", 100.0)
    assert b.announcement(100.0 + mod.ANNOUNCE_S - 1) == "<b>hi</b>"  # pages show it as text
    assert b.announcement(100.0 + mod.ANNOUNCE_S) is None


# ---- game layer (D-058) --------------------------------------------------------------------


def _round_with_players(make_board, **env):
    b = make_board(ROUND_SECONDS=30, GRACE_SECONDS=0, BREACH_SECONDS=5, **env)
    add_player(b, "pa", "Ana", color="#ff4d4d")
    add_player(b, "pb", "Ben", color="#4dabff")
    add_player(b, "pc", "BOT-t-01", bot=True, color="#ffd24d")
    run(b.refresh_players())
    run(b.start_round(1000.0))
    return b


def test_d_058_live_rank_and_gap_for_the_phone(mod, make_board):
    b = _round_with_players(make_board)
    run(b.r.zadd("storm:score", {"pa": 30, "pb": 12, "pc": 50}))
    run(b.refresh_players())
    b.build_snapshot(1001.0)
    assert b.lite("pb")["you"] == {"rank": 3, "of": 3, "score": 12, "gap": 19}
    assert b.lite("pc")["you"] == {"rank": 1, "of": 3, "score": 50, "gap": None}
    assert "you" not in b.lite("someone-else") and "you" not in b.lite(None)
    with client_for(mod, b) as c:
        assert c.get("/lite", headers={"X-Player": "pa"}).json()["you"]["rank"] == 2


def test_d_058_player_ids_never_leave_in_public_data(make_board):
    b = _round_with_players(make_board)
    run(b.r.zadd("storm:score", {"pa": 30, "pb": 12}))
    run(b.refresh_players())
    for i in range(20):
        b.add_event(event(700, player="pa" if i % 2 else "pb", heavy=i == 3), 1000.5)
    snaps = [json.dumps(b.build_snapshot(t)) for t in (1001.0, 1031.0)]  # battle, then over
    lites = [json.dumps(b.lite(p)) for p in ("pa", "pb", None)]
    for blob in snaps + lites:
        for pid in ("pa", "pb", "pc"):
            assert f'"{pid}"' not in blob  # ids are the players' credentials (X-Player)


def test_d_058_awards_go_to_humans_and_freeze_at_over(mod, make_board):
    b = _round_with_players(make_board)
    run(b.r.zadd("storm:score", {"pa": 40, "pb": 25, "pc": 99}))
    run(b.refresh_players())
    t = 1000.0
    for i in range(10):  # Ana: steady taps
        b.add_event(event(120, player="pa"), t + 0.1 * i)
    b.add_event(event(1450, player="pb"), t + 1)  # Ben: the slowest reply
    for _ in range(3):
        b.add_event(event(300, player="pb", heavy=True), t + 2)  # Ben: power-up taps
    b.add_event(event(2000, player="pc", heavy=True), t + 2)  # the bot beats both, but is a bot
    b.game.breach_since = t + 3  # the cloud is breaking: Ana keeps tapping
    for _ in range(4):
        b.add_event(event(600, player="pa"), t + 4)
    snap = b.build_snapshot(t + 31)  # the clock ran out
    assert snap["phase"] == "over" and snap["winner"] == "cloud"
    got = {a["id"]: (a["name"], a["value"]) for a in snap["awards"]}
    assert got == {
        "mvp": ("Ana", "40 pts"),
        "crusher": ("Ben", "1,450 ms"),
        "overdrive": ("Ben", "15 pts"),
        "clutch": ("Ana", "4 taps"),
    }
    whats = {a["id"]: a["what"] for a in snap["awards"]}
    assert whats["mvp"] == "Most points (people)"  # the bot scored more, so say whose best it is
    assert whats["crusher"] == "Slowest reply caused (people)"
    assert whats["clutch"] == "Most taps while the cloud was breaking"  # the bot did none
    lite = b.lite("pb")
    assert lite["you"]["awards"] == ["Cloud Crusher", "Overdrive"]
    assert lite["you"]["rank"] == 3  # frozen ranks include the bot, which scored most
    assert [p["name"] for p in lite["podium"]] == ["BOT-t-01", "Ana", "Ben"]
    assert lite["totals"]["taps"] == 19 and lite["totals"]["active"] == 3
    assert lite["tally"] == {"players": 0, "cloud": 1, "rounds": 1}
    run(b.r.zadd("storm:score", {"pb": 500}))  # taps after OVER still score (D-020)...
    run(b.refresh_players())
    assert b.lite("pb")["you"]["rank"] == 3  # ...but the result stays frozen


def test_d_058_unlisted_players_do_not_mark_an_award_as_people_only(make_board):
    b = _round_with_players(make_board)
    t = 1000.0
    b.add_event(event(900, player="pa"), t + 1)
    # A player no longer in the list (an API pod's 30 s cache still served them after Reset
    # players) caused the slowest reply: they cannot win, and they must not add "(people)".
    b.add_event(event(3000, player="gone"), t + 2)
    snap = b.build_snapshot(t + 31)
    crusher = next(a for a in snap["awards"] if a["id"] == "crusher")
    assert crusher["name"] == "Ana" and crusher["what"] == "Slowest reply caused"


def test_d_058_bots_win_awards_only_when_no_human_earned_one(make_board):
    b = make_board(ROUND_SECONDS=10, GRACE_SECONDS=0)
    add_player(b, "pc", "BOT-t-01", bot=True)
    add_player(b, "pa", "Ana")
    run(b.refresh_players())
    run(b.start_round(1000.0))
    run(b.r.zadd("storm:score", {"pc": 9}))
    run(b.refresh_players())
    b.add_event(event(800, player="pc"), 1001.0)
    snap = b.build_snapshot(1011.0)
    mvp = next(a for a in snap["awards"] if a["id"] == "mvp")
    assert (mvp["name"], mvp["bot"]) == ("BOT-t-01", True)  # labeled, so nobody is fooled


def test_d_058_feed_power_milestone_join_and_lead(mod, make_board):
    b = _round_with_players(make_board)
    b.add_event(event(100, player="pa", heavy=True), 1000.1)
    b.add_event(event(100, player="pa", heavy=True), 1000.2)  # only the first one is news
    for _ in range(mod.TAP_MILESTONES[0]):
        b.add_event(event(100, player="pb"), 1000.3)
    kinds = [(f["k"], f["t"]) for f in b.feed]
    assert kinds == [("power", "Ana hit OVERDRIVE"), ("milestone", "1,000 taps! Keep pushing")]
    add_player(b, "pd", "Dee")
    add_player(b, "pe", "Eve")
    run(b.refresh_players())
    assert b.feed[-1]["k"] == "join" and "more joined the fight" in b.feed[-1]["t"]
    run(b.r.zadd("storm:score", {"pa": 10, "pb": 5}))
    run(b.refresh_players())
    b.build_snapshot(1001.0)
    run(b.r.zadd("storm:score", {"pb": 50}))
    run(b.refresh_players())
    b.build_snapshot(1002.0)
    assert b.feed[-1]["k"] == "lead" and b.feed[-1]["t"] == "New leader: Ben"
    ids = [f["id"] for f in b.feed]
    assert ids == sorted(ids) and len(b.feed) <= mod.FEED_LEN


def test_d_058_scale_up_and_pending_reach_the_feed(mod, make_board):
    b = make_board(K8S_MODE="on", ROUND_SECONDS=60, GRACE_SECONDS=0)
    run(b.start_round(1000.0))

    def cluster(ready, pending, nodes):
        pods = [{"name": f"api-{i}", "node": "n0", "state": "ready", "reason": None}
                for i in range(ready)]  # fmt: skip
        pods += [{"name": f"api-p{i}", "node": None, "state": "pending", "reason": "x"}
                 for i in range(pending)]  # fmt: skip
        b.cluster = {"pods": pods, "nodes": [{"name": f"n{i}", "short": f"n{i}", "ready": True}
                                             for i in range(nodes)], "hpa": None}  # fmt: skip

    cluster(2, 0, 1)
    b.build_snapshot(1001.0)
    cluster(4, 0, 1)
    b.build_snapshot(1004.0)
    cluster(4, 2, 1)
    b.build_snapshot(1005.0)
    cluster(4, 0, 2)
    b.build_snapshot(1008.0)
    assert [f["k"] for f in b.feed] == ["scale", "pending", "node"]
    assert b.feed[0]["t"] == "The cloud scaled up: 4 pods ready"


def test_d_058_session_tally_survives_a_board_restart(mod, make_board):
    b = _round_with_players(make_board)
    b.build_snapshot(1031.0)  # the cloud wins round 1
    run(b.refresh_players())  # writes storm:history
    stored = run(b.r.lrange("storm:history", 0, -1))
    assert len(stored) == 1 and json.loads(stored[0])["winner"] == "cloud"
    fresh = mod.Board(b.s, redis_client=b.r)  # a restarted board, same Redis
    run(fresh.refresh_players())
    assert fresh.tally() == {"players": 0, "cloud": 1, "rounds": 1}
    assert fresh.build_snapshot(2000.0)["tally"]["rounds"] == 1
    run(fresh.reset_players())  # a new audience starts a new session
    assert fresh.tally()["rounds"] == 0 and run(b.r.exists("storm:history")) == 0


def test_d_058_lobby_wall_only_in_the_lobby(make_board):
    b = make_board()
    run(b.refresh_players())  # first read: nothing yet
    add_player(b, "pa", "Ana", color="#ff4d4d")
    run(b.refresh_players())
    snap = b.build_snapshot(1000.0)
    assert snap["joined"] == [{"n": "Ana", "c": "#ff4d4d", "b": False}]
    assert snap["feed"] == []  # joins in the lobby go to the wall, not the feed
    run(b.start_round(1000.0))
    assert b.build_snapshot(1001.0)["joined"] == []


def test_d_058_new_round_clears_the_round_state(make_board):
    b = _round_with_players(make_board)
    b.add_event(event(900, player="pa", heavy=True), 1001.0)
    b.build_snapshot(1031.0)
    assert b.awards and b.stats and b.feed
    run(b.start_round(1040.0))
    assert b.awards is None and not b.stats and not b.feed and b.round_taps == 0
    assert b.lite("pa").get("you") is None  # scores were cleared with the round


def test_d_058_stats_memory_is_bounded(mod, make_board):
    b = _round_with_players(make_board)
    for i in range(mod.STATS_MAX + 50):
        b.add_event(event(100, player=f"x{i}"), 1001.0)
    assert len(b.stats) == mod.STATS_MAX


def test_d_058_snapshot_stays_under_8_kb_with_the_game_layer(mod, make_board):
    b = make_board(K8S_MODE="on")
    b.cluster = {
        "pods": [{"name": f"storm-api-7d9c-xk{i:03d}", "node": f"agent-i-0a1b2c3d{i % 3}",
                  "state": "ready", "reason": None} for i in range(18)],
        "nodes": [{"name": f"agent-i-0a1b2c3d{i}", "short": f"i-0a1b2c3d{i}", "ready": True}
                  for i in range(3)],
        "hpa": {"current": 18, "desired": 18, "min": 2, "max": 10, "cpu": 88},
    }  # fmt: skip
    b.leaders = [{"name": "P" * 16, "color": "#4dabff", "bot": False, "score": 99999}] * 5
    for i in range(60):
        b.add_event(event(100, pod=f"storm-api-7d9c-xk{i % 18:03d}"), 1000.0)
    b.spark.extend([640] * 60)
    for i in range(mod.FEED_LEN):
        b.push_feed("lead", "New leader: " + "W" * 16, "#4dabff", now=1000.0 + 10 * i)
    b.awards = [{"id": "mvp", "title": "Cloud Crusher", "what": "x" * 40, "name": "N" * 16,
                 "color": "#4dabff", "bot": False, "value": "99,999 ms"}] * 4  # fmt: skip
    b.set_announcement("A" * 200, 1000.0)
    size = len(json.dumps(b.build_snapshot(1000.0)))
    assert size < 8192, size


# ---- D-061: accurate readings ------------------------------------------------------------------


def test_d_061_battle_p95_ignores_warm_up_taps(make_board):
    b = make_board(GRACE_SECONDS=45, THRESHOLD_MS=500, BREACH_SECONDS=20)
    t0 = 1000.0
    run(b.start_round(t0))
    for i in range(30):  # slow warm-up taps in the last 10 s of WARMUP
        b.add_event(event(2000), t0 + 36 + i * 0.3)
    assert b.build_snapshot(t0 + 44.9)["p95"] == 2000  # warm-up still shows its own window
    snap = b.build_snapshot(t0 + 45.5)  # BATTLE: only battle taps count, none yet
    assert snap["phase"] == "battle" and snap["p95"] is None and snap["breach_seconds"] == 0
    for i in range(10):
        b.add_event(event(100), t0 + 45.6 + i * 0.1)
    snap = b.build_snapshot(t0 + 46.8)
    assert snap["p95"] == 100 and snap["breach_seconds"] == 0


def test_d_061_cost_rate_follows_ready_nodes(make_board):
    b = make_board(COST_PER_HOUR="0.10", NODE_COST_PER_HOUR="0.026")
    two = [{"ready": True}, {"ready": True}]
    assert b.cost_rate(two) == pytest.approx(0.10)
    assert b.cost_rate(two + [{"ready": True}, {"ready": False}]) == pytest.approx(0.126)
    assert b.cost_rate([{"ready": True}]) == pytest.approx(0.10)  # never below the base
    snap = b.build_snapshot(time.time())
    assert snap["cost_rate"] == pytest.approx(0.10)


@pytest.mark.parametrize("bad", ["-1", "cheap"])
def test_d_061_cost_settings_are_checked(mod, bad):
    env = {"HOST_KEY": "k", "ADMIN_PASSWORD_HASH": ADMIN_HASH, "NODE_COST_PER_HOUR": bad}
    with pytest.raises(ValueError):
        mod.load_settings(env)


def test_d_061_kicked_player_leaves_the_lobby_wall(mod, make_board):
    b = make_board()
    add_player(b, "p1", "Rude")
    add_player(b, "p2", "Kind")
    run(b.refresh_players())
    assert {c["n"] for c in b.build_snapshot(time.time())["joined"]} == {"Rude", "Kind"}
    run(b.kick("p1"))
    wall = b.build_snapshot(time.time())["joined"]
    assert [c["n"] for c in wall] == ["Kind"] and "p1" not in json.dumps(wall)


def test_d_061_info_sends_power_up_values(mod, make_board):
    b = make_board(HEAVY_MULT=3, POWER_SECONDS=7)
    with client_for(mod, b) as c:
        info = c.get("/info").json()
    assert info["heavy_mult"] == 3 and info["power_seconds"] == 7


# D-073: the visitor's address behind ALB, node and Traefik, read from the right of the header.
INTERNAL = ("10.42.0.9", 50000)  # how Traefik reaches the board inside the cluster


def env(**extra):
    return {"HOST_KEY": "k", "ADMIN_PASSWORD_HASH": ADMIN_HASH, "K8S_MODE": "off", **extra}


def address(mod, xff=None, peer=INTERNAL, trusted=None):
    trusted = mod.parse_trusted_proxies(mod.DEFAULT_TRUSTED_PROXIES) if trusted is None else trusted
    scope = {"type": "http", "headers": [], "client": peer}
    if xff is not None:
        scope["headers"] = [(b"x-forwarded-for", xff.encode())]
    return mod.client_address(mod.Request(scope), trusted)


def test_d_073_visitor_address_skips_internal_hops(mod):
    # ALB appends the visitor; Traefik (trusting the VPC) appends the node or svclb address.
    assert address(mod, "203.0.113.9, 10.0.1.25") == "203.0.113.9"
    assert address(mod, "203.0.113.9, 10.0.1.25, 10.42.1.7") == "203.0.113.9"


def test_d_073_a_forged_entry_cannot_change_the_address(mod):
    # The client sends its own X-Forwarded-For; the ALB appends the real address after it.
    assert address(mod, "198.51.100.1, 203.0.113.9, 10.0.1.25") == "203.0.113.9"
    assert address(mod, "10.0.0.5, 203.0.113.9, 10.0.1.25") == "203.0.113.9"
    assert address(mod, "garbage, 203.0.113.9, 10.0.1.25") == "203.0.113.9"


def test_d_073_header_from_an_untrusted_peer_is_ignored(mod):
    assert address(mod, "198.51.100.1", peer=("203.0.113.50", 4000)) == "203.0.113.50"


def test_d_073_all_internal_uses_the_first_hop(mod):
    assert address(mod) == "10.42.0.9"  # no header: the peer itself
    # Docker Compose: nginx sends the gateway; a forged entry must not choose the key either.
    assert address(mod, "172.18.0.1") == "10.42.0.9"
    assert address(mod, "203.0.113.66, 172.18.0.1", peer=("172.18.0.5", 1)) == "203.0.113.66"
    assert address(mod, "10.9.9.9, 172.18.0.1", peer=("172.18.0.5", 1)) == "172.18.0.5"


def test_d_073_trusted_proxies_setting(mod):
    assert address(mod, "203.0.113.9", trusted=()) == "10.42.0.9"  # empty: trust nobody
    assert mod.load_settings(env(TRUSTED_PROXIES="10.0.0.0/16")).trusted_proxies == (
        mod.ipaddress.ip_network("10.0.0.0/16"),
    )
    with pytest.raises(ValueError, match="TRUSTED_PROXIES"):
        mod.load_settings(env(TRUSTED_PROXIES="10.0.0.0/33"))


def test_d_073_lockout_is_per_visitor_behind_the_proxies(mod, make_board):
    with TestClient(
        mod.create_app(make_board()), raise_server_exceptions=False, client=INTERNAL
    ) as c:
        hops = {"X-Forwarded-For": "203.0.113.9, 10.0.1.25"}
        other_node = {"X-Forwarded-For": "203.0.113.9, 10.0.2.40"}  # same visitor, other path
        for h in (hops, other_node, hops, other_node, hops):
            assert login(c, "guess-guess-guess", **h).status_code == 401
        assert login(c, **other_node).status_code == 429  # 5 failures, counted together
        forged = {"X-Forwarded-For": "198.51.100.1, 203.0.113.9, 10.0.1.25"}
        assert login(c, **forged).status_code == 429  # a forged first entry does not help
        assert login(c, **{"X-Forwarded-For": "203.0.113.77, 10.0.1.25"}).status_code == 200


@pytest.mark.parametrize(
    "xff, peer, want",
    [
        ("203.0.113.9, ::ffff:10.0.1.25", INTERNAL, "203.0.113.9"),  # mapped internal hop
        ("203.0.113.9", ("::ffff:10.42.0.9", 1), "203.0.113.9"),  # mapped peer
        ("203.0.113.9:4431, 10.0.1.25:80", INTERNAL, "203.0.113.9"),  # ports
        ("[2001:db8::7]:443, [fd00::1]:80", INTERNAL, "2001:db8::7"),  # brackets
        ("2001:db8::7, 10.0.1.25", INTERNAL, "2001:db8::7"),
        ("not-an-ip, 10.0.1.25", INTERNAL, "10.42.0.9"),  # garbage: the peer, never the text
        ("  ,  , ", INTERNAL, "10.42.0.9"),  # empty entries
        (", ".join(["198.51.100.1"] * 500 + ["203.0.113.9", "10.0.1.25"]), INTERNAL, "203.0.113.9"),
    ],
)
def test_d_073_hop_forms(mod, xff, peer, want):
    assert address(mod, xff, peer=peer) == want


def test_d_073_trusted_ranges_cover_the_vpc_and_pods(mod):
    import re
    from pathlib import Path

    root = Path(mod.__file__).resolve().parents[2]
    vpc = re.search(r'cidr_block\s*=\s*"([0-9./]+)"', (root / "infra/main.tf").read_text()).group(1)
    trusted = mod.parse_trusted_proxies(mod.DEFAULT_TRUSTED_PROXIES)
    for cidr in (vpc, "10.42.0.0/16", "10.43.0.0/16"):
        net = mod.ipaddress.ip_network(cidr)
        assert any(net.subnet_of(t) for t in trusted if t.version == 4), cidr
    traefik = (root / "k8s/system/traefik-config.yaml").read_text()
    assert vpc.startswith("10.") and "- 10.0.0.0/8" in traefik
