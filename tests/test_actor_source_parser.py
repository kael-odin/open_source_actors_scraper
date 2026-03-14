from __future__ import annotations

from scraper.actor_source_crawler import parse_source_code_page
from scraper.models import ActorBasicInfo


def test_parse_github_link_preferred():
    html = """
    <html>
      <body>
        <a href="https://github.com/example/repo">GitHub</a>
        <h3>Dockerfile</h3>
        <pre><code>FROM node:18</code></pre>
      </body>
    </html>
    """
    actor = ActorBasicInfo(
        slug="user/actor",
        name="Test Actor",
        url="https://apify.com/user/actor",
    )
    result = parse_source_code_page(html, actor)
    assert result.source_type == "github"
    assert result.github_url == "https://github.com/example/repo"
    assert result.files == []


def test_parse_inline_files_when_no_github():
    html = """
    <html>
      <body>
        <h3>Dockerfile</h3>
        <pre><code>FROM node:18</code></pre>
        <h3>main.js</h3>
        <pre><code>console.log("hello")</code></pre>
      </body>
    </html>
    """
    actor = ActorBasicInfo(
        slug="user/actor2",
        name="Test Actor 2",
        url="https://apify.com/user/actor2",
    )
    result = parse_source_code_page(html, actor)
    assert result.source_type == "inline"
    assert result.github_url is None
    assert len(result.files) == 2
    paths = {f.path for f in result.files}
    assert "Dockerfile" in paths
    assert "main.js" in paths

