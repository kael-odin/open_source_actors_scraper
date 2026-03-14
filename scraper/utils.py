import logging
import time
from typing import Callable, TypeVar, Any

import requests

from .config import RETRY_TIMES, TIMEOUT, USER_AGENT


logger = logging.getLogger(__name__)

T = TypeVar("T")


def create_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept-Language": "en-US,en;q=0.9",
        }
    )
    return session


def with_retry(func: Callable[..., T]) -> Callable[..., T]:
    def wrapper(*args: Any, **kwargs: Any) -> T:
        delay = 1.0
        last_exc: Exception | None = None
        for attempt in range(1, RETRY_TIMES + 1):
            try:
                return func(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                logger.warning(
                    "Request failed on attempt %s/%s: %s",
                    attempt,
                    RETRY_TIMES,
                    exc,
                )
                if attempt == RETRY_TIMES:
                    break
                time.sleep(delay)
                delay *= 2
        assert last_exc is not None
        raise last_exc

    return wrapper


@with_retry
def fetch_html(session: requests.Session, url: str) -> str:
    response = session.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    return response.text

