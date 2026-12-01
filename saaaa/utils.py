"""Helpers for retries, IST timestamps, HTTP, and logging."""

from __future__ import annotations

import json
import random
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, TypeVar
from zoneinfo import ZoneInfo

import requests

from config import LOG_DIR, USER_AGENT

IST = ZoneInfo("Asia/Kolkata")
T = TypeVar("T")

LOG_PATH = LOG_DIR / "collection_log.md"


def now_ist() -> datetime:
    return datetime.now(IST)


def now_ist_str() -> str:
    return now_ist().strftime("%Y-%m-%d %H:%M:%S %Z")


def ensure_dirs(*paths: Path) -> None:
    for p in paths:
        p.mkdir(parents=True, exist_ok=True)


def append_log(message: str, level: str = "INFO") -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if not LOG_PATH.exists():
        LOG_PATH.write_text(
            f"# Collection log\n\nStarted: {now_ist_str()}\n\n",
            encoding="utf-8",
        )
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(f"- **{now_ist_str()}** [{level}] {message}\n")
    print(f"[{level}] {message}")


def with_retry(
    fn: Callable[[], T],
    *,
    retries: int = 5,
    base_delay: float = 2.0,
    label: str = "call",
) -> T:
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - we want to retry any transient failure
            last_exc = exc
            if attempt == retries:
                append_log(
                    f"{label} failed after {retries} attempts: {type(exc).__name__}: {exc}",
                    "ERROR",
                )
                raise
            delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0, 1.0)
            append_log(
                f"{label} attempt {attempt}/{retries} failed ({type(exc).__name__}: {exc}); "
                f"retrying in {delay:.1f}s",
                "WARN",
            )
            time.sleep(delay)
    assert last_exc is not None
    raise last_exc


def request_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Accept-Language": "en-CA,en;q=0.9",
        }
    )
    return session


def http_get(
    url: str,
    *,
    session: requests.Session | None = None,
    timeout: int = 90,
    retries: int = 5,
    **kwargs: Any,
) -> requests.Response:
    sess = session or request_session()

    def _get() -> requests.Response:
        resp = sess.get(url, timeout=timeout, **kwargs)
        if resp.status_code in {429, 500, 502, 503, 504}:
            raise RuntimeError(f"HTTP {resp.status_code} for {url}")
        resp.raise_for_status()
        return resp

    return with_retry(_get, retries=retries, label=f"GET {url}")


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def format_exc(exc: BaseException) -> str:
    return "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
