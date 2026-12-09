"""One shared helper for every call to the NHL web API (W2-A1). Retries with growing waits, then one clear error.

get_json(url) retries on: a connection problem or timeout, HTTP 429 and 5xx, and a reply that is not valid JSON.
It waits 1, 2, 4, 8 seconds between 5 tries (15 s at most), so a short outage heals and a long one fails fast.
It does not retry other 4xx answers (the request itself is wrong): that raises at once. A 404 returns None when the caller
says a missing page is normal (allow_404=True), as it is for a game that has no play-by-play yet.
The NHL web API is public: no key, so the URL is safe to print in an error.
"""
import time

import requests

HEADERS = {"User-Agent": "hockey-goalie-xg/0.1 (student project)"}
TIMEOUT = (5, 20)  # (connect, read) seconds; one tuple, so a slow server cannot stall us
TRIES = 5
BASE_WAIT = 1.0
RETRY_STATUS = {429, 500, 502, 503, 504}


class NhlApiError(RuntimeError):
    """The NHL API could not be read after the retries (or the request was refused outright)."""


def get_json(url: str, allow_404: bool = False, tries: int = TRIES, base_wait: float = BASE_WAIT, get=requests.get, sleep=time.sleep):
    last = "no answer"
    for attempt in range(tries):
        try:
            r = get(url, headers=HEADERS, timeout=TIMEOUT)
        except requests.RequestException as err:
            last = type(err).__name__
        else:
            if r.status_code == 404 and allow_404:
                return None
            if r.status_code == 200:
                try:
                    return r.json()
                except ValueError:
                    last = "reply was not valid JSON"
            elif r.status_code in RETRY_STATUS:
                last = f"HTTP {r.status_code}"
            else:
                raise NhlApiError(f"{url}: HTTP {r.status_code}, not retried")
        if attempt < tries - 1:
            sleep(base_wait * 2 ** attempt)
    waited = sum(base_wait * 2 ** a for a in range(tries - 1))
    raise NhlApiError(f"{url}: gave up after {tries} tries ({waited:g} s of waiting). Last problem: {last}")
