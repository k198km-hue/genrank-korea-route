"""GenRank.com API v2 client — build time only.

- The key is read from the GENRANK_API_KEY environment variable (or ~/.config/genrank.env
  when running locally) and is never logged, printed, written to a file or shipped.
- Every 200 response is cached under data/raw/<sha1>.json so a repeated build does not
  spend quota. Quota headers are recorded in data/raw/_state.json.
- Rate limit: the client reads X-RateLimit-Limit / -Remaining and waits between calls.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://www.genrank.com/api/v2"
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CACHE_DIR = ROOT / "data" / "raw"
USER_AGENT = "genrank-korea-route/1.0 (+https://github.com/k198km-hue/genrank-korea-route)"


class GenRankError(RuntimeError):
    pass


class AuthError(GenRankError):
    pass


class QuotaExceeded(GenRankError):
    pass


def _load_key() -> str:
    key = os.environ.get("GENRANK_API_KEY", "").strip()
    if key:
        return key
    env_file = Path.home() / ".config" / "genrank.env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("GENRANK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class GenRankClient:
    def __init__(self, cache_dir: Path | str | None = None, use_cache: bool = True, min_interval: float = 0.0):
        self.api_key = _load_key()
        if not self.api_key:
            raise SystemExit("GENRANK_API_KEY is not set (env or ~/.config/genrank.env)")
        self.cache_dir = Path(cache_dir or DEFAULT_CACHE_DIR)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.use_cache = use_cache
        self.min_interval = min_interval
        self.state_file = self.cache_dir / "_state.json"
        self.state = self._load_state()
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            }
        )
        self.calls_this_run = 0

    def _load_state(self) -> dict:
        try:
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_state(self) -> None:
        self.state_file.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")

    def _wait_for_slot(self) -> None:
        now = time.time()
        wait_until = float(self.state.get("next_allowed_at", 0))
        if wait_until > now:
            time.sleep(min(wait_until - now, 70))
        if self.min_interval:
            last = float(self.state.get("last_request_at", 0))
            gap = last + self.min_interval - time.time()
            if gap > 0:
                time.sleep(min(gap, 70))

    def _record_headers(self, headers) -> None:
        def _int(name):
            v = headers.get(name)
            try:
                return int(v) if v is not None else None
            except ValueError:
                return None

        limit = _int("x-ratelimit-limit")
        remaining = _int("x-ratelimit-remaining")
        reset = _int("x-ratelimit-reset")
        now = time.time()
        self.state["last_request_at"] = now
        if limit:
            self.state["limit_per_minute"] = limit
            interval = max(60.0 / limit + 0.5, 1.0)
            if remaining is not None and remaining <= 0 and reset:
                self.state["next_allowed_at"] = reset + 1.0
            else:
                self.state["next_allowed_at"] = now + interval
        for hk, sk in (
            ("x-quota-remaining", "quota_remaining"),
            ("x-quota-limit", "quota_day_limit"),
            ("x-quota-month-remaining", "quota_month_remaining"),
            ("x-quota-month-limit", "quota_month_limit"),
        ):
            v = _int(hk)
            if v is not None:
                self.state[sk] = v
        self._save_state()

    def _cache_files(self, path: str, params: dict | None = None):
        params = dict(params or {})
        params.setdefault("language", "ko")
        query = urllib.parse.urlencode(sorted(params.items()))
        key = hashlib.sha1(f"{path}?{query}".encode("utf-8")).hexdigest()
        return self.cache_dir / f"{key}.json", self.cache_dir / f"{key}.meta.json"

    def has_cache(self, path: str, params: dict | None = None) -> bool:
        return self._cache_files(path, params)[0].exists()

    def get(self, path: str, params: dict | None = None, use_cache: bool | None = None):
        params = dict(params or {})
        params.setdefault("language", "ko")
        cache_file, meta_file = self._cache_files(path, params)
        use_cache = self.use_cache if use_cache is None else use_cache
        if use_cache and cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))

        last_error = None
        for attempt in range(4):
            self._wait_for_slot()
            try:
                resp = self.session.get(BASE_URL + path, params=params, timeout=45)
            except requests.RequestException as exc:
                last_error = type(exc).__name__
                time.sleep(2.0 * (attempt + 1))
                continue
            self.calls_this_run += 1
            self._record_headers(resp.headers)
            if resp.status_code == 200:
                data = resp.json()
                cache_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                meta_file.write_text(
                    json.dumps(
                        {"path": path, "params": params, "fetched_at": _now_iso()},
                        ensure_ascii=False,
                    ),
                    encoding="utf-8",
                )
                return data
            body = {}
            try:
                body = resp.json()
            except Exception:
                pass
            code = body.get("code") if isinstance(body, dict) else None
            if resp.status_code in (401, 403):
                raise AuthError(f"GenRank API auth failed ({resp.status_code} {code or ''})")
            if resp.status_code == 429:
                retry_after = int(resp.headers.get("Retry-After") or 5)
                if code == "QUOTA_EXCEEDED":
                    raise QuotaExceeded(f"GenRank API quota exhausted (Retry-After {retry_after}s)")
                last_error = f"429 {code}"
                time.sleep(min(retry_after + 1, 65))
                continue
            if resp.status_code >= 500:
                last_error = f"{resp.status_code} {code}"
                time.sleep(2.0 * (attempt + 1))
                continue
            raise GenRankError(f"GenRank API error {resp.status_code} {code or ''} ({path})")
        raise GenRankError(f"GenRank API request failed: {last_error}")
