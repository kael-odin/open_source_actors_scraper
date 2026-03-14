from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict

from .config import DATA_ROOT
from .models import ActorSource, SourceFile


logger = logging.getLogger(__name__)


def _slug_to_dir_name(slug: str) -> str:
    # apify slug 形如 "user/actor-name"
    return slug.replace("/", "__")


def _sanitize_relative_path(path: str) -> str:
    # 防止路径穿越，去掉前导的 / 和 .. 片段
    cleaned = path.strip().lstrip("/").replace("\\", "/")
    parts = []
    for part in cleaned.split("/"):
        if part in {"", ".", ".."}:
            continue
        parts.append(part)
    if not parts:
        return "file.txt"
    return "/".join(parts)


def _serialize_actor_source(actor_source: ActorSource) -> Dict[str, Any]:
    return {
        "slug": actor_source.slug,
        "actor_url": actor_source.actor_url,
        "source_code_url": actor_source.url,
        "source_type": actor_source.source_type,
        "github_url": actor_source.github_url,
        "title": actor_source.title,
        "bookmark_count": actor_source.bookmark_count,
        "total_users": actor_source.total_users,
        "monthly_active_users": actor_source.monthly_active_users,
        "last_modified": actor_source.last_modified,
        "categories": actor_source.categories,
        "files_count": len(actor_source.files),
        "fetched_at": actor_source.fetched_at.isoformat(),
    }


def _write_file(root: Path, src_file: SourceFile) -> None:
    rel_path = _sanitize_relative_path(src_file.path)
    target = root / "src" / rel_path
    target_parent = target.parent
    target_parent.mkdir(parents=True, exist_ok=True)
    target.write_text(src_file.content, encoding="utf-8")


def save_actor_source(actor_source: ActorSource) -> Path:
    """
    将单个 Actor 的源码信息写入本地目录，返回该 Actor 目录路径。
    """
    dir_name = _slug_to_dir_name(actor_source.slug)
    actor_dir = DATA_ROOT / dir_name
    actor_dir.mkdir(parents=True, exist_ok=True)

    meta_path = actor_dir / "meta.json"
    meta = _serialize_actor_source(actor_source)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if actor_source.source_type == "inline" and actor_source.files:
        for src_file in actor_source.files:
            _write_file(actor_dir, src_file)

    logger.info(
        "Saved actor %s to %s (source_type=%s, files=%s)",
        actor_source.slug,
        actor_dir,
        actor_source.source_type,
        len(actor_source.files),
    )
    return actor_dir

