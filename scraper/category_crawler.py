from __future__ import annotations

import asyncio
import logging
import os
import re
from typing import List, Set, Optional, Dict, Any
from urllib.parse import urlparse, urlencode

import httpx
from bs4 import BeautifulSoup

from .config import OPEN_SOURCE_CATEGORY_URL, BASE_URL
from .models import ActorBasicInfo
from .utils import create_session, fetch_html


logger = logging.getLogger(__name__)


# -----------------------
# 基于 Algolia 的精确列表
# -----------------------


def _algolia_index_url() -> str:
    app_id = os.getenv("APIFY_STORE_ALGOLIA_APP_ID")
    if not app_id:
        raise RuntimeError("Missing env var: APIFY_STORE_ALGOLIA_APP_ID")
    return f"https://{app_id.lower()}-dsn.algolia.net/1/indexes/prod_PUBLIC_STORE/query"


def _algolia_headers() -> dict[str, str]:
    app_id = os.getenv("APIFY_STORE_ALGOLIA_APP_ID")
    api_key = os.getenv("APIFY_STORE_ALGOLIA_API_KEY")
    if not app_id or not api_key:
        raise RuntimeError(
            "Missing env vars: APIFY_STORE_ALGOLIA_APP_ID and/or APIFY_STORE_ALGOLIA_API_KEY",
        )
    return {
        "x-algolia-application-id": app_id,
        "x-algolia-api-key": api_key,
        "content-type": "application/json",
    }


async def _algolia_query(client: httpx.AsyncClient, params: Dict[str, Any]) -> Dict[str, Any]:
    encoded = urlencode(params, doseq=True)
    resp = await client.post(
        _algolia_index_url(),
        headers=_algolia_headers(),
        json={"params": encoded},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


async def _detect_open_source_facet_value(client: httpx.AsyncClient) -> Optional[str]:
    """
    自动从 facets.categories 中找出代表 Open source 分类的精确字符串。
    """
    data = await _algolia_query(
        client,
        {
            "query": "",
            "hitsPerPage": 0,
            "page": 0,
            "facets": ["categories"],
            "maxValuesPerFacet": 200,
        },
    )
    facets = (data.get("facets") or {}).get("categories") or {}
    if not isinstance(facets, dict):
        logger.warning("Algolia facets.categories is not a dict, got %r", type(facets))
        return None

    candidates: List[str] = []
    for name in facets.keys():
        lower = str(name).lower()
        if "open" in lower and "source" in lower:
            candidates.append(str(name))

    if not candidates:
        logger.warning("No categories facet matching *open*+*source* found in Algolia.")
        return None

    # 如果有多个，优先长度最短的
    chosen = sorted(candidates, key=len)[0]
    logger.info("Detected Open-source facet value in Algolia: %s", chosen)
    return chosen


async def _list_open_source_actors_via_algolia_async() -> List[ActorBasicInfo]:
    """
    使用 Apify Store 的 Algolia 索引，直接获取所有带 “Open source” 分类的 Actors。
    依赖环境变量 APIFY_STORE_ALGOLIA_APP_ID / APIFY_STORE_ALGOLIA_API_KEY。
    """
    async with httpx.AsyncClient(http2=False) as client:
        facet_value = await _detect_open_source_facet_value(client)
        if not facet_value:
            return []

        # 先用 hitsPerPage=1 获取总页数
        first = await _algolia_query(
            client,
            {
                "query": "",
                "hitsPerPage": 1,
                "page": 0,
                # 以 JSON 字符串形式传递，避免 urlencode 把嵌套列表序列化坏掉
                "facetFilters": f'[[\"categories:{facet_value}\"]]',
            },
        )
        nb_pages = int(first.get("nbPages", 0) or 0)

        logger.info(
            "Algolia reports %s pages for Open source category (facet=%s)",
            nb_pages,
            facet_value,
        )

        actors: List[ActorBasicInfo] = []
        seen_slugs: Set[str] = set()

        for page in range(nb_pages):
            params = {
                "query": "",
                "hitsPerPage": 100,
                "page": page,
                "facetFilters": f'[[\"categories:{facet_value}\"]]',
            }
            data = await _algolia_query(client, params)
            hits = data.get("hits", []) or []
            for h in hits:
                username = (h.get("username") or "").strip()
                name = (h.get("name") or "").strip()
                if not username or not name:
                    continue
                slug = f"{username}/{name}"
                if slug in seen_slugs:
                    continue
                seen_slugs.add(slug)

                url = f"{BASE_URL}/{slug}"
                title = (h.get("title") or "").strip() or slug
                stats = h.get("stats") or {}
                bookmark_count = stats.get("bookmarkCount") or h.get("bookmarkCount")
                total_users = stats.get("totalUsers") or h.get("totalUsers")
                monthly_active = stats.get("totalUsers30Days")
                modified_at = h.get("modifiedAt")
                categories = h.get("categories") or []

                actors.append(
                    ActorBasicInfo(
                        slug=slug,
                        name=title,
                        url=url,
                        title=title,
                        bookmark_count=int(bookmark_count) if bookmark_count is not None else None,
                        total_users=int(total_users) if total_users is not None else None,
                        monthly_active_users=int(monthly_active) if monthly_active is not None else None,
                        last_modified=int(modified_at) if modified_at is not None else None,
                        categories=list(categories) if isinstance(categories, list) else None,
                    ),
                )

        logger.info(
            "Algolia: fetched %s open-source actors (unique slugs)",
            len(actors),
        )
        return actors


def _list_open_source_actors_via_algolia() -> Optional[List[ActorBasicInfo]]:
    """
    同步包装：如果 Algolia 环境变量齐全，则优先使用 Algolia 返回 Actor 列表。
    若缺失环境变量，则返回 None，交给 HTML 解析兜底。
    """
    if not os.getenv("APIFY_STORE_ALGOLIA_APP_ID") or not os.getenv(
        "APIFY_STORE_ALGOLIA_API_KEY",
    ):
        logger.info(
            "Algolia env vars not set, falling back to HTML category crawling.",
        )
        return None

    logger.info("Using Algolia index to list open-source actors...")
    try:
        return asyncio.run(_list_open_source_actors_via_algolia_async())
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Algolia listing failed (%s), falling back to HTML parsing.",
            exc,
        )
        return None


# ----------------------
# HTML 分类页兜底抓取逻辑
# ----------------------


ACTOR_PATH_RE = re.compile(r"^/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

NON_ACTOR_PREFIXES = {
    "resources",
    "use-cases",
    "partners",
    "store",
    "docs",
    "blog",
    "pricing",
    "support",
    "product",
    "developers",
    "consulting",
    "company",
}


def _extract_actors_from_html(html: str) -> List[ActorBasicInfo]:
    soup = BeautifulSoup(html, "lxml")
    actors: List[ActorBasicInfo] = []
    seen_slugs: Set[str] = set()

    for a in soup.find_all("a", href=True):
        href: str = a["href"]
        parsed = urlparse(href)
        path = parsed.path or ""
        if not ACTOR_PATH_RE.match(path):
            continue
        slug = path.lstrip("/")
        first_segment = slug.split("/", 1)[0]
        if first_segment in NON_ACTOR_PREFIXES:
            continue
        if slug in seen_slugs:
            continue
        name = a.get_text(strip=True) or slug
        url = f"{BASE_URL}/{slug}"
        actors.append(ActorBasicInfo(slug=slug, name=name, url=url))
        seen_slugs.add(slug)

    return actors


def _find_next_page_url(html: str, current_url: str) -> Optional[str]:
    soup = BeautifulSoup(html, "lxml")

    def _normalize(href: str) -> str:
        if href.startswith("http"):
            return href
        if href.startswith("/"):
            return f"{BASE_URL}{href}"
        return f"{OPEN_SOURCE_CATEGORY_URL.rstrip('/')}/{href.lstrip('/')}"

    link = soup.find("a", attrs={"rel": "next"})
    if link and link.get("href"):
        href = _normalize(link["href"])
        if "store/categories/open-source" in href and href != current_url:
            return href

    candidates = soup.find_all("a", string=re.compile(r"next|more|›", re.I))
    for a in candidates:
        href = a.get("href")
        if not href:
            continue
        href = _normalize(href)
        if "store/categories/open-source" in href and href != current_url:
            return href

    return None


def _fetch_all_open_source_actors_via_html() -> List[ActorBasicInfo]:
    session = create_session()
    url: Optional[str] = OPEN_SOURCE_CATEGORY_URL
    all_actors: List[ActorBasicInfo] = []
    seen_slugs: Set[str] = set()
    page_index = 1

    while url:
        logger.info("Fetching category page %s: %s", page_index, url)
        html = fetch_html(session, url)
        actors = _extract_actors_from_html(html)
        new_actors = [a for a in actors if a.slug not in seen_slugs]
        all_actors.extend(new_actors)
        seen_slugs.update(a.slug for a in new_actors)
        logger.info(
            "Page %s: found %s actors, total unique %s",
            page_index,
            len(new_actors),
            len(all_actors),
        )
        url = _find_next_page_url(html, current_url=url)
        page_index += 1

    return all_actors


def fetch_all_open_source_actors() -> List[ActorBasicInfo]:
    """
    优先通过 Algolia 索引精确获取所有 Open-source Actors；
    若 Algolia 配置缺失或失败，则退回到 HTML 分类页解析。
    """
    actors = _list_open_source_actors_via_algolia()
    if actors is not None:
        return actors
    return _fetch_all_open_source_actors_via_html()

