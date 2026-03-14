from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List

from scraper.category_crawler import fetch_all_open_source_actors
from scraper.actor_source_crawler import fetch_actor_source
from scraper.config import CONCURRENCY, DATA_ROOT
from scraper.storage import save_actor_source


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("open_source_actors_scraper")


def main() -> None:
    DATA_ROOT.mkdir(parents=True, exist_ok=True)

    logger.info("Fetching open-source actors list...")
    actors = fetch_all_open_source_actors()
    logger.info("Total actors discovered: %s", len(actors))

    failed: List[str] = []

    with ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
        future_to_actor = {
            executor.submit(fetch_actor_source, actor): actor for actor in actors
        }

        for future in as_completed(future_to_actor):
            actor = future_to_actor[future]
            try:
                actor_source = future.result()
                save_actor_source(actor_source)
            except Exception as exc:  # noqa: BLE001
                logger.error(
                    "Failed to process actor %s: %s",
                    actor.slug,
                    exc,
                    exc_info=True,
                )
                failed.append(actor.slug)

    if failed:
        failed_path = Path("failed_actors.jsonl")
        with failed_path.open("w", encoding="utf-8") as f:
            for slug in failed:
                f.write(json.dumps({"slug": slug}, ensure_ascii=False) + "\n")
        logger.warning(
            "Finished with %s failed actors, see %s",
            len(failed),
            failed_path,
        )
    else:
        logger.info("Finished successfully, all actors processed.")


if __name__ == "__main__":
    main()

