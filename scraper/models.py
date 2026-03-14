from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal, Optional, List


@dataclass
class ActorBasicInfo:
    slug: str
    name: str
    url: str
    category: str = "open-source"
    # 以下字段来自 Algolia hits，用于补充 meta.json 统计信息
    title: Optional[str] = None
    bookmark_count: Optional[int] = None
    total_users: Optional[int] = None
    monthly_active_users: Optional[int] = None
    last_modified: Optional[int] = None  # Algolia 的 modifiedAt 数值
    categories: Optional[List[str]] = None


@dataclass
class SourceFile:
    path: str
    content: str


SourceType = Literal["github", "inline"]


@dataclass
class ActorSource:
    slug: str
    actor_url: str  # actor 页面 URL
    url: str  # source-code URL
    source_type: SourceType
    github_url: Optional[str] = None
    files: List[SourceFile] = field(default_factory=list)
    # 统计信息（从 ActorBasicInfo 透传）
    title: Optional[str] = None
    bookmark_count: Optional[int] = None
    total_users: Optional[int] = None
    monthly_active_users: Optional[int] = None
    last_modified: Optional[int] = None
    categories: Optional[List[str]] = None
    fetched_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

