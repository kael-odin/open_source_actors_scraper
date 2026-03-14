from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List


def collect_rows(root: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for actor_dir in sorted(root.iterdir()):
        if not actor_dir.is_dir():
            continue
        meta_path = actor_dir / "meta.json"
        if not meta_path.exists():
            continue
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        rows.append(
            {
                "dir_name": actor_dir.name,
                "slug": data.get("slug"),
                "title": data.get("title"),
                "actor_url": data.get("actor_url"),
                "source_code_url": data.get("source_code_url"),
                "source_type": data.get("source_type"),
                "github_url": data.get("github_url"),
                "bookmark_count": data.get("bookmark_count"),
                "total_users": data.get("total_users"),
                "monthly_active_users": data.get("monthly_active_users"),
                "last_modified": data.get("last_modified"),
                "categories": ", ".join(data.get("categories") or []),
                "files_count": data.get("files_count"),
                "fetched_at": data.get("fetched_at"),
            }
        )
    return rows


def write_csv(rows: List[Dict[str, Any]], path: Path) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    root = Path("data") / "actors"
    if not root.exists():
        print("data/actors not found, please run scripts.run_full_crawl first.")
        return
    rows = collect_rows(root)
    out_path = Path("open_source_actors_summary.csv")
    write_csv(rows, out_path)
    print(f"Wrote {len(rows)} rows to {out_path}")


if __name__ == "__main__":
    main()

