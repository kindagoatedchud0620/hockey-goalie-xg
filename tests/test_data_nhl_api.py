"""The shared NHL API helper against a fake server that fails in every way a real one does. No network, no real waiting."""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import nhl_api  # noqa: E402

URL = "https://api-web.nhle.com/v1/x"


class Reply:
    def __init__(self, status=200, body=None, bad_json=False):
        self.status_code, self._body, self._bad = status, body, bad_json

    def json(self):
        if self._bad:
            raise ValueError("not json")
        return self._body


def server(*script):
    """A fake requests.get that plays `script` in order (a Reply, or an exception to raise); returns (get, calls)."""
    calls = []

    def get(url, headers=None, timeout=None):
        calls.append(url)
        step = script[min(len(calls) - 1, len(script) - 1)]
        if isinstance(step, Exception):
            raise step
        return step
    return get, calls


def run(*script, **kw):
    get, calls = server(*script)
    waits = []
    out = nhl_api.get_json(URL, get=get, sleep=waits.append, **kw)
    return out, calls, waits


def test_a_good_first_answer_needs_no_wait():
    out, calls, waits = run(Reply(body={"ok": 1}))
    assert out == {"ok": 1} and len(calls) == 1 and waits == []


def test_it_survives_a_busy_server_a_dropped_connection_and_bad_json_with_growing_waits():
    out, calls, waits = run(Reply(503), requests.ConnectionError("reset"), Reply(bad_json=True), Reply(body={"ok": 2}))
    assert out == {"ok": 2} and len(calls) == 4 and waits == [1, 2, 4]


def test_429_and_timeouts_are_retried_too():
    out, _, waits = run(Reply(429), requests.Timeout("slow"), Reply(body=[1]))
    assert out == [1] and waits == [1, 2]


def test_when_it_never_recovers_the_error_names_the_url_the_tries_and_the_last_problem():
    get, calls = server(Reply(503))
    waits = []
    with pytest.raises(nhl_api.NhlApiError) as e:
        nhl_api.get_json(URL, get=get, sleep=waits.append)
    msg = str(e.value)
    assert URL in msg and "gave up after 5 tries" in msg and "HTTP 503" in msg and "15 s of waiting" in msg
    assert len(calls) == 5 and waits == [1, 2, 4, 8]  # no pointless wait after the last try


def test_a_404_is_none_only_when_the_caller_allows_it_and_is_never_retried():
    out, calls, waits = run(Reply(404), allow_404=True)
    assert out is None and len(calls) == 1 and waits == []
    get, calls = server(Reply(404))
    with pytest.raises(nhl_api.NhlApiError, match="HTTP 404, not retried"):
        nhl_api.get_json(URL, get=get, sleep=lambda s: None)
    assert len(calls) == 1


def test_other_client_errors_stop_at_once():
    get, calls = server(Reply(400))
    with pytest.raises(nhl_api.NhlApiError, match="HTTP 400"):
        nhl_api.get_json(URL, get=get, sleep=lambda s: None)
    assert len(calls) == 1


def test_the_old_download_function_uses_the_helper(monkeypatch):
    import download_games
    monkeypatch.setattr(nhl_api, "get_json", lambda url, allow_404=False: (url, allow_404))
    assert download_games.fetch_json("2026020001") == ("https://api-web.nhle.com/v1/gamecenter/2026020001/play-by-play", True)
