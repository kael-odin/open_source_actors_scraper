from __future__ import annotations

import logging
import re
from typing import List
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from .config import BASE_URL
from .models import ActorBasicInfo, ActorSource, SourceFile
from .utils import create_session, fetch_html


logger = logging.getLogger(__name__)


def _find_github_url(soup: BeautifulSoup, actor: ActorBasicInfo) -> str | None:
    """
    查找 Actor 的 GitHub 仓库链接，并滤掉类似 https://github.com/apify 这种全局组织链接。
    """
    candidates: list[tuple[str, str]] = []  # (href, text)

    for a in soup.find_all("a", href=True):
        href = (a.get("href") or "").strip()
        if "github.com" not in href.lower():
            continue
        text = (a.get_text() or "").strip().lower()

        # 先做一次归一化，方便判断是否是组织级链接
        parsed = urlparse(href)
        if not parsed.netloc and href.startswith("/"):
            # 相对路径形式的 GitHub 链接在这里基本可以忽略
            continue
        if "github.com" in (parsed.netloc or "").lower():
            path = (parsed.path or "").strip("/")
            # 跳过 https://github.com 或 https://github.com/apify 这类组织/主页链接
            if not path or path.lower() == "apify":
                continue

        candidates.append((href, text))

    if not candidates:
        return None

    # 1) 优先选择文案中包含 "source" 或 "github" 的链接
    for href, text in candidates:
        if "source" in text or "github" in text:
            return href

    # 2) 退一步：返回第一个看起来正常的 GitHub 仓库链接
    return candidates[0][0]


def _normalize_github_url(url: str) -> str:
    url = url.strip()
    if url.startswith("//"):
        url = "https:" + url
    elif url.startswith("/"):
        # 相对链接不太可能指向 GitHub，但依然按 https://apify.com 拼起来
        url = f"{BASE_URL}{url}"
    return url


def _extract_inline_files(soup: BeautifulSoup) -> List[SourceFile]:
    files: List[SourceFile] = []
    used_names: dict[str, int] = {}

    # 根据 Apify 源码页常见结构：每个文件以 h3/h4 标题 + 代码块展示
    headings = soup.find_all(["h2", "h3", "h4"])
    for heading in headings:
        title = (heading.get_text() or "").strip()
        if not title:
            continue

        code_block = heading.find_next("pre")
        if not code_block:
            continue

        code = code_block.get_text() or ""
        code = code.lstrip("\n")
        if not code.strip():
            continue

        raw_name = title
        # 简单 sanitize 文件名
        name = re.sub(r"[^A-Za-z0-9_.\\-]", "_", raw_name)
        if not name:
            name = "file"

        count = used_names.get(name, 0)
        used_names[name] = count + 1
        if count > 0:
            base, dot, ext = name.partition(".")
            if dot:
                name = f"{base}_{count}.{ext}"
            else:
                name = f"{name}_{count}"

        path = name
        files.append(SourceFile(path=path, content=code))

    # 兜底：如果没解析到任何带标题的文件，尝试抓页面上所有顶级 <pre><code>
    if not files:
        for idx, pre in enumerate(soup.find_all("pre"), start=1):
            code = pre.get_text() or ""
            code = code.lstrip("\n")
            if not code.strip():
                continue
            path = f"snippet_{idx}.txt"
            files.append(SourceFile(path=path, content=code))

    return files


def parse_source_code_page(html: str, actor: ActorBasicInfo) -> ActorSource:
    soup = BeautifulSoup(html, "lxml")

    github_url = _find_github_url(soup, actor)
    source_code_url = f"{BASE_URL}/{actor.slug}/source-code"

    if github_url:
        github_url = _normalize_github_url(github_url)
        logger.info("Actor %s uses GitHub: %s", actor.slug, github_url)
        return ActorSource(
            slug=actor.slug,
            actor_url=actor.url,
            url=source_code_url,
            source_type="github",
            github_url=github_url,
            files=[],
            title=actor.title,
            bookmark_count=actor.bookmark_count,
            total_users=actor.total_users,
            monthly_active_users=actor.monthly_active_users,
            last_modified=actor.last_modified,
            categories=actor.categories,
        )

    files = _extract_inline_files(soup)
    logger.info(
        "Actor %s uses inline source code, files=%s",
        actor.slug,
        len(files),
    )
    return ActorSource(
        slug=actor.slug,
        actor_url=actor.url,
        url=source_code_url,
        source_type="inline",
        github_url=None,
        files=files,
        title=actor.title,
        bookmark_count=actor.bookmark_count,
        total_users=actor.total_users,
        monthly_active_users=actor.monthly_active_users,
        last_modified=actor.last_modified,
        categories=actor.categories,
    )


def fetch_actor_source(actor: ActorBasicInfo) -> ActorSource:
    session = create_session()
    source_code_url = f"{BASE_URL}/{actor.slug}/source-code"
    logger.info("Fetching source code for %s: %s", actor.slug, source_code_url)
    html = fetch_html(session, source_code_url)
    return parse_source_code_page(html, actor)

