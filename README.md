## open_source_actors_scraper

用 Python 爬取 Apify Store 中 **Open-source Actors** 分类下的所有 Actors，收集：

- 每个 Actor 的基础信息（slug、名称、URL 等）
- `Source code` 页面上的 **GitHub 仓库链接**（如果存在）
- 直接在 Apify 页面中展示的 **源码文件内容**（如果没有 GitHub 链接）

源码会按 **每个 Actor 一个目录** 的方式存储在本地。

### 安装依赖

```bash
pip install -r requirements.txt
```

### 基本使用

```bash
python -m scripts.run_full_crawl
```

执行后，抓取结果会写入 `data/actors/` 目录下，每个 Actor 一个子目录，包含：

- `meta.json`：Actor 元信息、source-code URL、GitHub 链接（如果有）等
- `src/`：若是内嵌源码，则为源代码文件树

### 运行测试

本仓库包含针对 `source-code` 页面解析逻辑的简单单元测试：

```bash
python -m pytest tests
```

### 导出统计汇总（用于挑选“优秀”开源 Actor）

抓取完成后，可以把 `data/actors` 下所有 `meta.json` 汇总成一个 CSV，方便按书签数、用户数等筛选：

```bash
python -m scripts.export_stats_summary
```

会在仓库根目录生成 `open_source_actors_summary.csv`，每行对应一个开源 Actor，包含：

- `slug` / `title` / `actor_url`
- `source_type` / `github_url` / `files_count`
- `bookmark_count` / `total_users` / `monthly_active_users` / `last_modified`
- `categories` 等字段
```


