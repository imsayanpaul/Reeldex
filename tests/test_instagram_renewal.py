"""Token rotation and first-contact tests, using fake credentials and no external calls."""
import datetime as dt
import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from backend import instagram_bot as bot, instagram_token as tokens, routes
from backend.models import InstagramCredential
from conftest import META_SECRET


@pytest.fixture
def clock(db, monkeypatch, request):
    t = [dt.datetime(2026, 12, 26, 10)]
    monkeypatch.setattr(tokens, "_now", lambda: t[0])
    monkeypatch.setattr(tokens, "_active", (None, None))
    monkeypatch.setattr(tokens.settings, "INSTAGRAM_PAGE_ACCESS_TOKEN", "seed-" + request.node.name)
    monkeypatch.setattr(bot, "_token_backoff", (None, 0.0))
    return t


def test_renewal_persists_and_is_used_for_sends_and_lookups(clock, db, client, monkeypatch, capsys):
    seed = tokens.current_token()
    calls = []
    renewed = "renewed-secret-" + "x" * 200

    def graph(token, refresh):
        calls.append((token, refresh))
        if refresh:
            # A second worker entering during the HTTP call must respect the lease.
            tokens.maintain_token()
            return {"access_token": renewed, "expires_in": 5183944}
        return {"id": "123"}

    monkeypatch.setattr(tokens, "_graph", graph)
    assert client.get("/health/instagram").status_code == 503
    tokens.maintain_token()
    assert client.get("/health/instagram").json() == {"ok": True}
    clock[0] += dt.timedelta(hours=24)
    tokens.maintain_token()
    assert calls == [(seed, False), (seed, False)]
    clock[0] += dt.timedelta(hours=1)
    tokens.maintain_token()
    tokens.maintain_token()
    assert calls[2:] == [(seed, True)]
    row = db.get(InstagramCredential, tokens._key(seed))
    assert renewed not in row.encrypted_token and seed not in row.encrypted_token
    assert row.expires_at == clock[0] + dt.timedelta(seconds=5183944)
    assert row.refresh_at == clock[0] + dt.timedelta(seconds=2591972)
    assert tokens.current_token() == renewed
    monkeypatch.setattr(tokens, "_active", (None, None))
    tokens.sync_token()
    assert tokens.current_token() == renewed

    seen = []
    def answer(request):
        seen.append(request.headers["Authorization"])
        return httpx.Response(200, json={"username": "demo"})
    original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(answer), **kw))
    assert bot.fetch_instagram_username("123") == "demo"
    assert bot.send_instagram_dm_sync("123", "hello")
    assert seen == ["Bearer " + renewed] * 2
    clock[0] = row.refresh_at
    tokens.maintain_token()
    assert calls[-1] == (renewed, True)
    log = capsys.readouterr().out
    assert seed not in log and renewed not in log
    monkeypatch.setattr(tokens.settings, "INSTAGRAM_PAGE_ACCESS_TOKEN", "new-seed")
    tokens.sync_token()
    assert tokens.current_token() == "new-seed"
    assert not tokens.healthy()


def test_failure_preserves_last_good_token_retries_and_redacts(clock, db, monkeypatch, capsys):
    responses = iter([{"id": "1"}, {"access_token": "working", "expires_in": 5184000},
                      RuntimeError("never-log-this-secret"), {"access_token": "", "expires_in": 0},
                      {"access_token": "fixed", "expires_in": 5184000}])

    def graph(token, refresh):
        response = next(responses)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(tokens, "_graph", graph)
    tokens.maintain_token()
    clock[0] += tokens.FIRST_REFRESH
    tokens.maintain_token()
    clock[0] += dt.timedelta(days=30)
    for _ in range(2):
        tokens.maintain_token()
        tokens.maintain_token()
        assert not tokens.healthy()
        tokens.sync_token()
        assert tokens.current_token() == "working"
        clock[0] += tokens.RETRY
    tokens.maintain_token()
    assert tokens.healthy() and tokens.current_token() == "fixed"
    assert "never-log-this-secret" not in capsys.readouterr().out


def test_graph_uses_official_refresh_endpoint_and_redacts_errors(monkeypatch, capsys):
    class Connection:
        def __init__(self, host, timeout):
            assert host == "graph.instagram.com" and timeout > 0

        def request(self, verb, path, headers):
            assert verb == "GET"
            assert urlsplit(path).path == "/refresh_access_token"
            assert parse_qs(urlsplit(path).query) == {
                "grant_type": ["ig_refresh_token"], "access_token": ["test+secret&token"]}
        def getresponse(self):
            return self

        status = 401
        def read(self, n):
            return b'{"error":{"code":190,"message":"test+secret&token"}}'

        def close(self):
            pass

    monkeypatch.setattr(tokens.http.client, "HTTPSConnection", Connection)
    with pytest.raises(ValueError):
        tokens._graph("test+secret&token", True)
    output = capsys.readouterr().out
    assert "190" in output and "secret" not in output


def _post(client, sender, message):
    import hmac
    body = json.dumps({"entry": [{"id": "12345", "messaging": [
        {"sender": {"id": sender}, "message": message}]}]}).encode()
    sig = hmac.digest(META_SECRET, body, "sha256").hex()
    assert client.post("/api/webhook/instagram", content=body,
                       headers={"x-hub-signature-256": "sha256=" + sig}).status_code == 200


@pytest.fixture
def inbox(clock, monkeypatch):
    events = []
    monkeypatch.setattr(routes, "send_missed_replies", lambda: 0)
    monkeypatch.setattr(routes, "fill_instagram_username", lambda *_: None)
    monkeypatch.setattr(routes, "process_reel_pipeline", lambda *a, **kw: events.append("save"))
    monkeypatch.setattr(routes, "send_instagram_dm_sync", lambda to, msg, buttons=None: events.append(msg) or True)
    return events


def test_first_reel_ack_precedes_save_once_and_ignores_echoes(client, inbox):
    first = {"mid": "first-contact", "text": "https://www.instagram.com/reel/FirstContact1/"}
    _post(client, "700100", first)
    _post(client, "700100", first)
    _post(client, "700100", {"mid": "second-contact", "text": "https://www.instagram.com/reel/FirstContact2/"})
    _post(client, "700101", {**first, "mid": "outgoing", "is_echo": True})
    _post(client, "700102", {"mid": "deleted", "is_deleted": True})
    _post(client, "700103", {"mid": "no-content"})
    _post(client, "12345", {**first, "mid": "self"})
    assert len(inbox) == 3 and "Got it!" in inbox[0] and inbox[1:] == ["save", "save"]


def test_unsupported_first_message_gets_one_prompt(client, inbox):
    _post(client, "700104", {"mid": "photo", "attachments": [{"type": "image"}]})
    _post(client, "700104", {"mid": "photo2", "attachments": [{"type": "image"}]})
    _post(client, "700105", {"mid": "other-link", "text": "https://example.com"})
    assert len(inbox) == 2 and all("post link" in msg for msg in inbox)


def test_ack_failure_cannot_cancel_processing(client, inbox, monkeypatch):
    def fail(*args):
        raise RuntimeError("offline")
    monkeypatch.setattr(routes, "send_instagram_dm_sync", fail)
    _post(client, "700106", {"mid": "ack-offline", "text": "https://www.instagram.com/reel/StillSaved1/"})
    assert inbox == ["save"]
