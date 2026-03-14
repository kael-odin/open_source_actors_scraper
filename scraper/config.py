from pathlib import Path

BASE_URL = "https://apify.com"
OPEN_SOURCE_CATEGORY_URL = f"{BASE_URL}/store/categories/open-source"

# 并发与网络相关配置
CONCURRENCY = 8
RETRY_TIMES = 3
TIMEOUT = 20

# 数据存储根目录
DATA_ROOT = Path("data") / "actors"

USER_AGENT = (
    "open_source_actors_scraper/0.1 "
    "(https://apify.com/store/categories/open-source)"
)

