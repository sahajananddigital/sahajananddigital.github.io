"""Generate portfolio index, project detail pages, monorepo sub-pages, and markdown doc pages."""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

import repo_enrichment

GITHUB_USERNAME = "sahajananddigital"
EXCLUDED_REPOS = {"sahajananddigital", "sahajananddigital.github.io"}
PROJECTS_DIR = "projects"

# Categorization Logic (ordered so domain-specific matches win over generic tooling keywords)
CATEGORIES = {
    "WordPress & Plugins": [
        "wordpress",
        "wp-",
        "woocommerce",
        "elementor",
        "gutenberg",
        "quickwp",
        "divi",
    ],
    "Server & Hosting": [
        "cipi",
        "hestia",
        "server",
        "docker",
        "cloud",
        "dns",
        "fossbilling",
        "status-page",
        "uptime",
        "upptime",
    ],
    "Automation & Tools": [
        "attendance",
        "certificate",
        "generator",
        "automated",
        "workflow",
        "script",
        "labels",
        "printing",
        "browser-extensions",
    ],
    "Business & Management": [
        "hrm",
        "erp",
        "gst",
        "accounting",
        "inventory",
        "project-manager",
        "billing",
        "support",
        "books",
    ],
    "Communication": ["whatsapp", "sms", "chat", "gateway", "messenger"],
    "Education & Social": [
        "gurukul",
        "student",
        "learning",
        "assignment",
        "quiz",
        "satsang",
        "invitation",
        "selfie",
        "photo-frame",
        "harismruti",
    ],
    "Design & Web": [
        "brand",
        "figma",
        "templates",
        "sahajananddigital.in",
        "astro",
    ],
}

LANGUAGE_COLORS = {
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "PHP": "#4F5D95",
    "Python": "#3572A5",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Shell": "#89e051",
    "Astro": "#ff5a03",
    "Markdown": "#083fa1",
}

SHARED_DOC_CSS = """
        :root {
            --primary: #2563eb;
            --primary-dark: #1d4ed8;
            --primary-soft: #eff6ff;
            --bg: #f8fafc;
            --text-main: #0f172a;
            --text-muted: #64748b;
            --card-bg: #ffffff;
            --border: #e2e8f0;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg);
            color: var(--text-main);
            line-height: 1.65;
            padding: 2rem 1rem 4rem;
        }
        .container {
            max-width: 980px;
            margin: 0 auto;
            background: var(--card-bg);
            padding: 2.25rem;
            border-radius: 0.75rem;
            border: 1px solid var(--border);
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
        }
        .breadcrumb {
            font-size: 0.875rem;
            color: var(--text-muted);
            margin-bottom: 1.25rem;
            word-break: break-word;
        }
        .breadcrumb a { color: var(--primary); text-decoration: none; font-weight: 500; }
        .breadcrumb a:hover { text-decoration: underline; }
        .badges { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-bottom: 0.85rem; }
        .badge {
            display: inline-flex;
            align-items: center;
            padding: 0.2rem 0.65rem;
            border-radius: 9999px;
            font-size: 0.75rem;
            font-weight: 600;
        }
        .badge-category { background: var(--primary-soft); color: var(--primary-dark); }
        .badge-original { background: #ecfdf5; color: #047857; }
        .badge-fork { background: #f1f5f9; color: #475569; }
        .badge-archived { background: #fef3c7; color: #b45309; }
        .badge-monorepo { background: #f3e8ff; color: #6d28d9; }
        .badge-docs { background: #e0f2fe; color: #0369a1; }
        h1 {
            color: var(--text-main);
            margin-bottom: 0.75rem;
            font-size: clamp(1.6rem, 3vw, 2.25rem);
            word-break: break-word;
        }
        .description { margin-bottom: 1.35rem; color: var(--text-muted); font-size: 1.075rem; }
        .topics { display: flex; flex-wrap: wrap; gap: 0.45rem; margin-bottom: 1.5rem; }
        .topic-pill {
            background: #f1f5f9;
            color: #334155;
            padding: 0.2rem 0.6rem;
            border-radius: 0.375rem;
            font-size: 0.8rem;
            font-weight: 500;
        }
        .meta-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 0.9rem;
            padding: 1rem;
            background: var(--bg);
            border: 1px solid var(--border);
            border-radius: 0.5rem;
            margin-bottom: 1.5rem;
        }
        .meta-item { display: flex; flex-direction: column; }
        .meta-label { font-size: 0.75rem; text-transform: uppercase; color: var(--text-muted); letter-spacing: 0.04em; }
        .meta-value { font-size: 0.95rem; font-weight: 600; color: var(--text-main); margin-top: 0.15rem; }
        .actions { display: flex; flex-wrap: wrap; gap: 0.75rem; margin-bottom: 1.5rem; }
        .btn {
            display: inline-block;
            padding: 0.62rem 1.2rem;
            background-color: var(--primary);
            color: white;
            text-decoration: none;
            border-radius: 0.5rem;
            font-weight: 500;
            font-size: 0.95rem;
            transition: background-color 0.2s;
        }
        .btn:hover { background-color: var(--primary-dark); }
        .btn-outline { background-color: transparent; color: var(--primary); border: 1px solid var(--primary); }
        .btn-outline:hover { background-color: var(--primary); color: white; }
        .btn-subtle { background-color: var(--bg); color: var(--text-main); border: 1px solid var(--border); }
        .btn-subtle:hover { border-color: var(--primary); color: var(--primary); }
        .detail-section { margin-top: 2.25rem; padding-top: 1.75rem; border-top: 1px solid var(--border); }
        .detail-section h2.section-heading {
            font-size: 1.3rem;
            margin-bottom: 1rem;
            color: var(--text-main);
        }
        .sub-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
            gap: 1rem;
        }
        .sub-card {
            background: var(--bg);
            border: 1px solid var(--border);
            border-radius: 0.6rem;
            padding: 1rem;
            display: flex;
            flex-direction: column;
            gap: 0.5rem;
        }
        .sub-card h3 { font-size: 1rem; color: var(--text-main); word-break: break-word; }
        .sub-card h3 a { color: var(--text-main); text-decoration: none; }
        .sub-card h3 a:hover { color: var(--primary); }
        .sub-path { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.76rem; color: var(--text-muted); }
        .sub-desc { font-size: 0.88rem; color: var(--text-muted); flex-grow: 1; }
        .sub-links { display: flex; flex-wrap: wrap; gap: 0.75rem; font-size: 0.84rem; font-weight: 600; margin-top: 0.25rem; }
        .sub-links a { color: var(--primary); text-decoration: none; }
        .sub-links a:hover { text-decoration: underline; }
        .sub-links a.link-demo { color: #047857; }
        .links-list {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
            gap: 0.65rem;
        }
        .resource-link {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.75rem;
            padding: 0.75rem 0.95rem;
            background: var(--bg);
            border: 1px solid var(--border);
            border-radius: 0.5rem;
            color: var(--text-main);
            text-decoration: none;
            font-size: 0.9rem;
            font-weight: 500;
        }
        .resource-link:hover { border-color: var(--primary); color: var(--primary); }
        .markdown-body { color: var(--text-main); font-size: 0.98rem; line-height: 1.7; overflow-wrap: anywhere; }
        .markdown-body h1, .markdown-body h2, .markdown-body h3, .markdown-body h4 {
            margin: 1.5rem 0 0.75rem;
            line-height: 1.3;
            color: var(--text-main);
        }
        .markdown-body h1 { font-size: 1.6rem; border-bottom: 1px solid var(--border); padding-bottom: 0.35rem; }
        .markdown-body h2 { font-size: 1.3rem; border-bottom: 1px solid var(--border); padding-bottom: 0.3rem; }
        .markdown-body h3 { font-size: 1.12rem; }
        .markdown-body p { margin-bottom: 1rem; color: #334155; }
        .markdown-body ul, .markdown-body ol { margin: 0 0 1rem 1.5rem; color: #334155; }
        .markdown-body li { margin-bottom: 0.35rem; }
        .markdown-body li.task-item { list-style: none; margin-left: -1.2rem; }
        .markdown-body a { color: var(--primary); text-decoration: none; }
        .markdown-body a:hover { text-decoration: underline; }
        .markdown-body code {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            background: #f1f5f9;
            padding: 0.15rem 0.4rem;
            border-radius: 0.3rem;
            font-size: 0.88em;
        }
        .markdown-body pre {
            background: #0f172a;
            color: #e2e8f0;
            padding: 1rem;
            border-radius: 0.5rem;
            overflow-x: auto;
            margin-bottom: 1.1rem;
            font-size: 0.87rem;
            line-height: 1.55;
        }
        .markdown-body pre code { background: transparent; padding: 0; color: inherit; font-size: inherit; }
        .markdown-body blockquote {
            border-left: 4px solid var(--primary);
            background: var(--primary-soft);
            padding: 0.75rem 1rem;
            border-radius: 0 0.4rem 0.4rem 0;
            margin-bottom: 1rem;
        }
        .markdown-body blockquote p { margin-bottom: 0; color: #1e293b; }
        .markdown-body img { max-width: 100%; height: auto; border-radius: 0.5rem; margin: 0.5rem 0; }
        .markdown-body hr { border: none; border-top: 1px solid var(--border); margin: 1.5rem 0; }
        .table-wrap { overflow-x: auto; margin-bottom: 1.15rem; }
        .markdown-body table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
        .markdown-body th, .markdown-body td {
            border: 1px solid var(--border);
            padding: 0.55rem 0.75rem;
            text-align: left;
        }
        .markdown-body th { background: var(--bg); font-weight: 600; }
        .doc-nav {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin-bottom: 1.5rem;
            padding: 0.85rem;
            background: var(--bg);
            border: 1px solid var(--border);
            border-radius: 0.5rem;
        }
        .doc-nav-pill {
            font-size: 0.82rem;
            padding: 0.25rem 0.65rem;
            border-radius: 9999px;
            text-decoration: none;
            color: var(--text-main);
            background: var(--card-bg);
            border: 1px solid var(--border);
        }
        .doc-nav-pill.active { background: var(--primary); border-color: var(--primary); color: #fff; }
        .back-link {
            display: inline-block;
            margin-top: 2rem;
            color: var(--primary);
            text-decoration: none;
            font-weight: 500;
        }
        .back-link:hover { text-decoration: underline; }
        @media (max-width: 640px) {
            .container { padding: 1.35rem; }
        }
"""


def fetch_repos_from_github(username: str) -> list[dict]:
    """Fetch all public repositories for the given GitHub user with pagination."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    headers = {
        "User-Agent": "sahajananddigital-portfolio-generator",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    all_repos: list[dict] = []
    page = 1
    while True:
        url = (
            f"https://api.github.com/users/{username}/repos"
            f"?per_page=100&page={page}&sort=updated"
        )
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as response:
            batch = json.loads(response.read().decode("utf-8"))
        if not isinstance(batch, list):
            raise ValueError(f"Unexpected GitHub API response on page {page}")
        all_repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return all_repos


def load_repos(input_path: str | None) -> list[dict]:
    """Load repositories from a local JSON file or the GitHub API."""
    if input_path:
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError(f"Expected a JSON array in {input_path}")
        return data
    return fetch_repos_from_github(GITHUB_USERNAME)


def get_category(repo: dict, enriched: dict | None = None) -> str:
    """Assign a repository to a portfolio category based on repo metadata and README summary."""
    name = (repo.get("name") or "").lower()
    desc = (repo.get("description") or "").lower()
    topics = [t.lower() for t in (repo.get("topics") or [])]
    readme_summary = ((enriched or {}).get("readme_summary") or "").lower()
    combined_text = f"{name} {desc} {' '.join(topics)} {readme_summary}"

    for category, keywords in CATEGORIES.items():
        if any(kw in combined_text for kw in keywords):
            return category
    return "Other Projects"


def normalize_homepage(raw_url: str | None) -> str:
    """Return a validated http(s) homepage URL or empty string."""
    url = (raw_url or "").strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"
    return url


def format_date(iso_str: str | None) -> tuple[str, str]:
    """Return (YYYY-MM-DD, human-readable date) from an ISO 8601 timestamp."""
    if not iso_str:
        return "", "Unknown"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d"), dt.strftime("%b %d, %Y")
    except ValueError:
        return iso_str[:10], iso_str[:10]


def slugify_category(category: str) -> str:
    """Create a stable data-category slug."""
    return category.lower().replace("&", "and").replace(" ", "-")


def clean_stale_project_dirs(active_names: set[str]) -> None:
    """Remove directories under projects/ that no longer correspond to active repos."""
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    for entry in os.listdir(PROJECTS_DIR):
        entry_path = os.path.join(PROJECTS_DIR, entry)
        if os.path.isdir(entry_path) and entry not in active_names:
            shutil.rmtree(entry_path)


def build_doc_url_map(enriched: dict) -> dict[str, str]:
    """Map repo-relative markdown paths to generated HTML paths relative to projects/<repo>/."""
    mapping: dict[str, str] = {}
    if enriched.get("root_readme_path"):
        mapping[enriched["root_readme_path"]] = "index.html"
    for sp in enriched.get("subprojects", []):
        if sp.get("readme_path"):
            mapping[sp["readme_path"]] = f"items/{sp['slug']}.html"
    for doc in enriched.get("docs", []):
        mapping[doc["path"]] = f"docs/{doc['slug']}.html"
    return mapping


def get_effective_description(repo: dict, enriched: dict) -> tuple[str, bool]:
    """Pick the best project description from GitHub metadata, README summary, or monorepo count."""
    gh_desc = (repo.get("description") or "").strip()
    if gh_desc:
        return gh_desc, False
    readme_sum = (enriched.get("readme_summary") or "").strip()
    if readme_sum:
        return readme_sum, False
    sub_count = len(enriched.get("subprojects", []))
    if sub_count > 0:
        return f"Collection of {sub_count} modules and tools by Sahajanand Digital.", False
    return "Open-source repository by Sahajanand Digital.", True


def render_doc_page(
    repo: dict,
    doc: dict,
    all_docs: list[dict],
    doc_url_map: dict[str, str],
) -> str:
    """Render a standalone HTML documentation page from a Markdown file."""
    repo_name = repo["name"]
    branch = repo.get("default_branch") or "main"
    safe_repo = html.escape(repo_name)
    safe_title = html.escape(doc["title"])
    safe_path = html.escape(doc["path"])

    body_html = repo_enrichment.render_markdown_to_html(
        doc["content"],
        repo_name=repo_name,
        branch=branch,
        current_file_path=doc["path"],
        doc_url_map=doc_url_map,
        current_page_depth_prefix="../",
    )

    nav_pills = "".join(
        f'<a href="{html.escape(d["slug"])}.html" class="doc-nav-pill{" active" if d["slug"] == doc["slug"] else ""}">'
        f'{html.escape(d["title"])}</a>'
        for d in all_docs
    )

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_title} | {safe_repo} | Sahajanand Digital</title>
    <style>{SHARED_DOC_CSS}</style>
</head>
<body>
    <div class="container">
        <nav class="breadcrumb">
            <a href="../../../index.html">Portfolio</a> /
            <a href="../index.html">{safe_repo}</a> /
            <span>Docs</span> /
            <span>{safe_title}</span>
        </nav>
        <div class="badges">
            <span class="badge badge-docs">Documentation</span>
            <span class="badge badge-fork">{safe_path}</span>
        </div>
        <h1>{safe_title}</h1>
        <div class="actions">
            <a href="../index.html" class="btn btn-subtle">&larr; {safe_repo} Overview</a>
            <a href="{html.escape(doc["github_url"], quote=True)}" class="btn btn-outline" target="_blank" rel="noopener noreferrer">View Source Markdown &nearr;</a>
        </div>
        <div class="doc-nav">{nav_pills}</div>
        <article class="markdown-body">
            {body_html}
        </article>
        <a href="../index.html" class="back-link">&larr; Back to {safe_repo}</a>
    </div>
</body>
</html>
'''


def render_subproject_page(
    repo: dict,
    sub: dict,
    all_subs: list[dict],
    doc_url_map: dict[str, str],
) -> str:
    """Render a standalone page for a monorepo package/plugin/sub-app."""
    repo_name = repo["name"]
    branch = repo.get("default_branch") or "main"
    safe_repo = html.escape(repo_name)
    safe_name = html.escape(sub["name"])
    safe_path = html.escape(sub["path"])
    safe_desc = html.escape(sub.get("description") or f"Module inside the {repo_name} repository.")

    body_html = ""
    if sub.get("readme_content"):
        body_html = repo_enrichment.render_markdown_to_html(
            sub["readme_content"],
            repo_name=repo_name,
            branch=branch,
            current_file_path=sub["readme_path"],
            doc_url_map=doc_url_map,
            current_page_depth_prefix="../",
        )

    nav_pills = "".join(
        f'<a href="{html.escape(s["slug"])}.html" class="doc-nav-pill{" active" if s["slug"] == sub["slug"] else ""}">'
        f'{html.escape(s["name"])}</a>'
        for s in all_subs
        if s.get("readme_content")
    )

    actions = []
    if sub.get("live_url"):
        actions.append(
            f'<a href="{html.escape(sub["live_url"], quote=True)}" class="btn" target="_blank" rel="noopener noreferrer">Open Live Demo &nearr;</a>'
        )
    actions.append(
        f'<a href="{html.escape(sub["github_url"], quote=True)}" class="btn btn-outline" target="_blank" rel="noopener noreferrer">Browse Folder on GitHub &nearr;</a>'
    )
    actions.append(f'<a href="../index.html" class="btn btn-subtle">&larr; {safe_repo} Overview</a>')

    readme_section = (
        f'<div class="detail-section"><article class="markdown-body">{body_html}</article></div>'
        if body_html
        else ""
    )

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_name} | {safe_repo} | Sahajanand Digital</title>
    <style>{SHARED_DOC_CSS}</style>
</head>
<body>
    <div class="container">
        <nav class="breadcrumb">
            <a href="../../../index.html">Portfolio</a> /
            <a href="../index.html">{safe_repo}</a> /
            <span>Modules</span> /
            <span>{safe_name}</span>
        </nav>
        <div class="badges">
            <span class="badge badge-monorepo">Monorepo Module</span>
            <span class="badge badge-fork">{safe_path}</span>
        </div>
        <h1>{safe_name}</h1>
        <p class="description">{safe_desc}</p>
        <div class="actions">{"".join(actions)}</div>
        {f'<div class="doc-nav">{nav_pills}</div>' if nav_pills else ""}
        {readme_section}
        <a href="../index.html" class="back-link">&larr; Back to {safe_repo}</a>
    </div>
</body>
</html>
'''


def render_detail_page(repo: dict, category: str, enriched: dict, doc_url_map: dict[str, str]) -> str:
    """Render the enriched project detail page including monorepo items, docs, links, and README."""
    name = repo["name"]
    branch = repo.get("default_branch") or "main"
    safe_name = html.escape(name)
    safe_category = html.escape(category)
    desc_text, _ = get_effective_description(repo, enriched)
    safe_desc = html.escape(desc_text)
    html_url = html.escape(repo.get("html_url") or "#", quote=True)
    homepage = normalize_homepage(repo.get("homepage"))
    safe_homepage = html.escape(homepage, quote=True)
    language = (repo.get("language") or "").strip()
    safe_language = html.escape(language) if language else "Multiple / N/A"
    stars = int(repo.get("stargazers_count") or 0)
    forks = int(repo.get("forks_count") or 0)
    is_fork = bool(repo.get("fork"))
    is_archived = bool(repo.get("archived"))
    default_branch = html.escape(branch)
    license_info = repo.get("license") or {}
    license_name = html.escape(license_info.get("spdx_id") or license_info.get("name") or "Not specified")
    _, updated_human = format_date(repo.get("pushed_at") or repo.get("updated_at"))
    topics = repo.get("topics") or []

    subprojects = enriched.get("subprojects", [])
    docs = enriched.get("docs", [])
    readme_links = enriched.get("readme_links", [])
    is_monorepo = bool(enriched.get("is_monorepo"))
    docs_folder_url = enriched.get("docs_folder_url") or ""

    badges_html = f'<span class="badge badge-category">{safe_category}</span>'
    badges_html += '<span class="badge badge-fork">Fork</span>' if is_fork else '<span class="badge badge-original">Original</span>'
    if is_monorepo:
        badges_html += f'<span class="badge badge-monorepo">Monorepo &middot; {len(subprojects)} modules</span>'
    elif subprojects:
        badges_html += f'<span class="badge badge-monorepo">{len(subprojects)} module</span>'
    if docs or enriched.get("has_docs_site"):
        doc_badge_label = f"Docs ({len(docs)})" if docs else "Docs Site"
        badges_html += f'<span class="badge badge-docs">{doc_badge_label}</span>'
    if is_archived:
        badges_html += '<span class="badge badge-archived">Archived</span>'

    topics_html = ""
    if topics:
        pills = "".join(f'<span class="topic-pill">#{html.escape(t)}</span>' for t in topics)
        topics_html = f'<div class="topics">{pills}</div>'

    actions_list: list[str] = []
    if homepage:
        actions_list.append(
            f'<a href="{safe_homepage}" class="btn" target="_blank" rel="noopener noreferrer">Open Live Demo &nearr;</a>'
        )
        actions_list.append(
            f'<a href="{html_url}" class="btn btn-outline" target="_blank" rel="noopener noreferrer">View Source on GitHub &nearr;</a>'
        )
    else:
        actions_list.append(
            f'<a href="{html_url}" class="btn" target="_blank" rel="noopener noreferrer">View Source on GitHub &nearr;</a>'
        )
    if docs_folder_url:
        actions_list.append(
            f'<a href="{html.escape(docs_folder_url, quote=True)}" class="btn btn-subtle" target="_blank" rel="noopener noreferrer">Docs Folder &nearr;</a>'
        )
    if subprojects:
        actions_list.append('<a href="#modules" class="btn btn-subtle">Browse Modules &darr;</a>')
    if docs:
        actions_list.append('<a href="#documentation" class="btn btn-subtle">Read Docs &darr;</a>')

    # Monorepo / Modules Section
    modules_section = ""
    if subprojects:
        sub_cards: list[str] = []
        for sp in subprojects:
            sp_name = html.escape(sp["name"])
            sp_path = html.escape(sp["path"])
            sp_desc = html.escape(sp.get("description") or "Included module inside this repository.")
            has_page = bool(sp.get("readme_content"))
            title_html = (
                f'<a href="items/{html.escape(sp["slug"], quote=True)}.html">{sp_name}</a>'
                if has_page
                else sp_name
            )
            links_parts: list[str] = []
            if has_page:
                links_parts.append(
                    f'<a href="items/{html.escape(sp["slug"], quote=True)}.html">Details &rarr;</a>'
                )
            if sp.get("live_url"):
                links_parts.append(
                    f'<a href="{html.escape(sp["live_url"], quote=True)}" class="link-demo" target="_blank" rel="noopener noreferrer">Live &nearr;</a>'
                )
            links_parts.append(
                f'<a href="{html.escape(sp["github_url"], quote=True)}" target="_blank" rel="noopener noreferrer">GitHub &nearr;</a>'
            )
            sub_cards.append(
                f'''<div class="sub-card">
                    <h3>{title_html}</h3>
                    <span class="sub-path">{sp_path}</span>
                    <p class="sub-desc">{sp_desc}</p>
                    <div class="sub-links">{"".join(links_parts)}</div>
                </div>'''
            )
        modules_section = f'''
        <section id="modules" class="detail-section">
            <h2 class="section-heading">Included Modules &amp; Sub-Projects ({len(subprojects)})</h2>
            <div class="sub-grid">{"".join(sub_cards)}</div>
        </section>'''

    # Documentation Pages Section
    docs_section = ""
    if docs:
        doc_cards: list[str] = []
        for doc in docs:
            doc_href = f"docs/{html.escape(doc['slug'], quote=True)}.html"
            doc_summary = html.escape(doc.get("summary") or "Markdown documentation page.")
            doc_cards.append(
                f'''<div class="sub-card">
                    <h3><a href="{doc_href}">{html.escape(doc["title"])}</a></h3>
                    <span class="sub-path">{html.escape(doc["path"])}</span>
                    <p class="sub-desc">{doc_summary}</p>
                    <div class="sub-links">
                        <a href="{doc_href}">Read Page &rarr;</a>
                        <a href="{html.escape(doc["github_url"], quote=True)}" target="_blank" rel="noopener noreferrer">Source &nearr;</a>
                    </div>
                </div>'''
            )
        docs_section = f'''
        <section id="documentation" class="detail-section">
            <h2 class="section-heading">Documentation Pages ({len(docs)})</h2>
            <div class="sub-grid">{"".join(doc_cards)}</div>
        </section>'''

    # Extracted Links Section (skip noisy duplicate links if none meaningful)
    links_section = ""
    if readme_links:
        link_items = "".join(
            f'<a href="{html.escape(l["url"], quote=True)}" class="resource-link" target="_blank" rel="noopener noreferrer">'
            f'<span>{html.escape(l["label"])}</span><span>&nearr;</span></a>'
            for l in readme_links[:16]
        )
        links_section = f'''
        <section id="links" class="detail-section">
            <h2 class="section-heading">Project Links &amp; Resources</h2>
            <div class="links-list">{link_items}</div>
        </section>'''

    # Rendered Root README
    readme_section = ""
    if enriched.get("root_readme"):
        rendered_readme = repo_enrichment.render_markdown_to_html(
            enriched["root_readme"],
            repo_name=name,
            branch=branch,
            current_file_path=enriched.get("root_readme_path") or "README.md",
            doc_url_map=doc_url_map,
            current_page_depth_prefix="",
        )
        readme_section = f'''
        <section id="readme" class="detail-section">
            <h2 class="section-heading">README</h2>
            <article class="markdown-body">{rendered_readme}</article>
        </section>'''

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_name} | Sahajanand Digital</title>
    <style>{SHARED_DOC_CSS}</style>
</head>
<body>
    <div class="container">
        <nav class="breadcrumb">
            <a href="../../index.html">Portfolio</a> / <span>{safe_category}</span> / <span>{safe_name}</span>
        </nav>
        <div class="badges">{badges_html}</div>
        <h1>{safe_name}</h1>
        <p class="description">{safe_desc}</p>
        {topics_html}
        <div class="meta-grid">
            <div class="meta-item">
                <span class="meta-label">Language</span>
                <span class="meta-value">{safe_language}</span>
            </div>
            <div class="meta-item">
                <span class="meta-label">Stars</span>
                <span class="meta-value">&#9733; {stars}</span>
            </div>
            <div class="meta-item">
                <span class="meta-label">Forks</span>
                <span class="meta-value">{forks}</span>
            </div>
            <div class="meta-item">
                <span class="meta-label">Last Updated</span>
                <span class="meta-value">{html.escape(updated_human)}</span>
            </div>
            <div class="meta-item">
                <span class="meta-label">License</span>
                <span class="meta-value">{license_name}</span>
            </div>
            <div class="meta-item">
                <span class="meta-label">Branch</span>
                <span class="meta-value">{default_branch}</span>
            </div>
        </div>
        <div class="actions">
            {"".join(actions_list)}
        </div>
        {modules_section}
        {docs_section}
        {links_section}
        {readme_section}
        <a href="../../index.html" class="back-link">&larr; Back to Portfolio</a>
    </div>
</body>
</html>
'''


def render_card(repo: dict, category: str, enriched: dict) -> str:
    """Render an enriched project card for index.html."""
    name = repo["name"]
    safe_name = html.escape(name)
    encoded_name = html.escape(urllib.parse.quote(name, safe="._-"), quote=True)
    safe_category = html.escape(category, quote=True)
    cat_slug = slugify_category(category)

    desc_text, is_fallback_desc = get_effective_description(repo, enriched)
    desc_cls = "card-desc card-desc-empty" if is_fallback_desc else "card-desc"
    desc_html = f'<p class="{desc_cls}">{html.escape(desc_text)}</p>'

    html_url = html.escape(repo.get("html_url") or "#", quote=True)
    homepage = normalize_homepage(repo.get("homepage"))
    safe_homepage = html.escape(homepage, quote=True)
    has_demo = "true" if homepage else "false"

    is_fork = bool(repo.get("fork"))
    is_archived = bool(repo.get("archived"))
    stars = int(repo.get("stargazers_count") or 0)
    language = (repo.get("language") or "").strip()
    topics = repo.get("topics") or []
    pushed_iso, pushed_human = format_date(repo.get("pushed_at") or repo.get("updated_at"))

    subprojects = enriched.get("subprojects", [])
    docs = enriched.get("docs", [])
    readme_links = enriched.get("readme_links", [])
    is_monorepo = bool(enriched.get("is_monorepo"))
    has_docs = bool(docs or enriched.get("has_docs_site") or enriched.get("docs_folder_url"))

    sub_names_blob = " ".join(
        f"{s['name']} {s.get('description', '')}" for s in subprojects
    )
    doc_titles_blob = " ".join(d["title"] for d in docs)
    links_blob = " ".join(l["label"] for l in readme_links[:10])
    search_blob = html.escape(
        f"{name} {desc_text} {language} {' '.join(topics)} {category} {sub_names_blob} {doc_titles_blob} {links_blob}".lower(),
        quote=True,
    )

    badges = (
        '<span class="badge badge-fork">Fork</span>'
        if is_fork
        else '<span class="badge badge-original">Original</span>'
    )
    if is_monorepo:
        badges += f'<span class="badge badge-monorepo">Monorepo &middot; {len(subprojects)}</span>'
    if has_docs:
        badge_txt = f"Docs ({len(docs)})" if docs else "Docs"
        badges += f'<span class="badge badge-docs">{badge_txt}</span>'
    if is_archived:
        badges += '<span class="badge badge-archived">Archived</span>'

    # Relevant highlights directly on the main home page card:
    # 1) Sub-projects/modules for monorepos, OR 2) Curated links if README has live items (e.g. photo-frame)
    highlights_html = ""
    if subprojects:
        chips: list[str] = []
        for sp in subprojects[:4]:
            if sp.get("readme_content"):
                href = f"projects/{encoded_name}/items/{html.escape(sp['slug'], quote=True)}.html"
                chips.append(f'<a href="{href}" class="sub-chip">{html.escape(sp["name"])}</a>')
            elif sp.get("live_url"):
                href = html.escape(sp["live_url"], quote=True)
                chips.append(
                    f'<a href="{href}" class="sub-chip" target="_blank" rel="noopener noreferrer">{html.escape(sp["name"])} &nearr;</a>'
                )
            else:
                chips.append(f'<span class="sub-chip">{html.escape(sp["name"])}</span>')
        if len(subprojects) > 4:
            chips.append(
                f'<a href="projects/{encoded_name}/index.html#modules" class="sub-chip sub-chip-more">+{len(subprojects) - 4} more</a>'
            )
        highlights_html = (
            f'<div class="card-highlights"><span class="highlights-label">Modules:</span>{"".join(chips)}</div>'
        )
    elif not is_fork and readme_links and any("sahajananddigital" in l["url"] for l in readme_links):
        chips = [
            f'<a href="{html.escape(l["url"], quote=True)}" class="sub-chip" target="_blank" rel="noopener noreferrer">{html.escape(l["label"])} &nearr;</a>'
            for l in readme_links[:3]
        ]
        highlights_html = (
            f'<div class="card-highlights"><span class="highlights-label">Links:</span>{"".join(chips)}</div>'
        )

    meta_parts: list[str] = []
    if language:
        dot_color = LANGUAGE_COLORS.get(language, "#94a3b8")
        meta_parts.append(
            f'<span class="meta-chip"><span class="lang-dot" style="background:{dot_color};"></span>{html.escape(language)}</span>'
        )
    if stars > 0:
        meta_parts.append(f'<span class="meta-chip">&#9733; {stars}</span>')
    if pushed_human != "Unknown":
        meta_parts.append(f'<span class="meta-chip">Updated {html.escape(pushed_human)}</span>')

    topic_pills = "".join(
        f'<span class="topic-pill">{html.escape(t)}</span>' for t in topics[:3]
    )
    topics_block = f'<div class="card-topics">{topic_pills}</div>' if topic_pills else ""

    demo_link = ""
    if homepage:
        demo_link = (
            f'<a href="{safe_homepage}" class="footer-link footer-link-demo" '
            f'target="_blank" rel="noopener noreferrer">Live Demo &nearr;</a>'
        )

    docs_link = ""
    if docs:
        docs_link = f'<a href="projects/{encoded_name}/index.html#documentation" class="footer-link footer-link-docs">Docs ({len(docs)})</a>'
    elif enriched.get("docs_folder_url"):
        docs_link = (
            f'<a href="{html.escape(enriched["docs_folder_url"], quote=True)}" '
            f'class="footer-link footer-link-docs" target="_blank" rel="noopener noreferrer">Docs &nearr;</a>'
        )

    return f'''        <article class="card"
            data-name="{html.escape(name.lower(), quote=True)}"
            data-category="{cat_slug}"
            data-category-label="{safe_category}"
            data-fork="{"true" if is_fork else "false"}"
            data-monorepo="{"true" if is_monorepo else "false"}"
            data-docs="{"true" if has_docs else "false"}"
            data-demo="{has_demo}"
            data-stars="{stars}"
            data-updated="{html.escape(pushed_iso, quote=True)}"
            data-search="{search_blob}">
            <div class="card-header">
                <div class="card-badges">{badges}</div>
                <h3><a href="projects/{encoded_name}/index.html">{safe_name}</a></h3>
            </div>
            {desc_html}
            {highlights_html}
            {topics_block}
            <div class="card-meta">{"".join(meta_parts)}</div>
            <div class="card-footer">
                <a href="projects/{encoded_name}/index.html" class="footer-link">Details &rarr;</a>
                {docs_link}
                {demo_link}
                <a href="{html_url}" class="footer-link footer-link-muted" target="_blank" rel="noopener noreferrer">GitHub &nearr;</a>
            </div>
        </article>'''


def replace_marker_block(document: str, start_marker: str, end_marker: str, content: str) -> str:
    """Replace content between HTML comment markers while preserving the markers."""
    start_idx = document.find(start_marker)
    end_idx = document.find(end_marker)
    if start_idx == -1 or end_idx == -1 or end_idx < start_idx:
        raise ValueError(f"Markers {start_marker} / {end_marker} not found in index.html")
    insert_at = start_idx + len(start_marker)
    return f"{document[:insert_at]}\n{content}\n        {document[end_idx:]}"


def build_portfolio(
    repos: list[dict],
    enriched_map: dict[str, dict],
    index_path: str = "index.html",
) -> None:
    """Generate project detail, subproject, and doc pages and update index.html."""
    filtered_repos = [
        repo
        for repo in repos
        if repo.get("name") and repo["name"] not in EXCLUDED_REPOS
    ]

    grouped_repos: dict[str, list[dict]] = {}
    for repo in filtered_repos:
        enriched = enriched_map.get(repo["name"], {})
        category = get_category(repo, enriched)
        grouped_repos.setdefault(category, []).append(repo)

    category_order = list(CATEGORIES.keys()) + ["Other Projects"]
    sorted_categories = [c for c in category_order if c in grouped_repos]

    active_names = {repo["name"] for repo in filtered_repos}
    clean_stale_project_dirs(active_names)

    sections_html_parts: list[str] = []
    filter_buttons_parts: list[str] = [
        f'<button type="button" class="filter-pill active" data-category="all">All <span class="pill-count">{len(filtered_repos)}</span></button>'
    ]

    demo_count = 0
    monorepo_items_count = 0
    docs_pages_count = 0

    for category in sorted_categories:
        category_repos = sorted(
            grouped_repos[category],
            key=lambda x: (
                bool(normalize_homepage(x.get("homepage"))),
                not bool(x.get("fork")),
                bool(enriched_map.get(x["name"], {}).get("is_monorepo")),
                int(x.get("stargazers_count") or 0),
                x.get("pushed_at") or "",
            ),
            reverse=True,
        )

        cat_slug = slugify_category(category)
        safe_category = html.escape(category)
        filter_buttons_parts.append(
            f'<button type="button" class="filter-pill" data-category="{cat_slug}">'
            f'{safe_category} <span class="pill-count">{len(category_repos)}</span></button>'
        )

        cards_html: list[str] = []
        for repo in category_repos:
            name = repo["name"]
            enriched = enriched_map.get(name, {})
            if normalize_homepage(repo.get("homepage")):
                demo_count += 1
            subprojects = enriched.get("subprojects", [])
            docs = enriched.get("docs", [])
            monorepo_items_count += len(subprojects)
            docs_pages_count += len(docs)

            repo_dir = os.path.join(PROJECTS_DIR, name)
            if os.path.exists(repo_dir):
                shutil.rmtree(repo_dir)
            os.makedirs(repo_dir, exist_ok=True)

            doc_url_map = build_doc_url_map(enriched)

            # Write main project detail page
            with open(os.path.join(repo_dir, "index.html"), "w", encoding="utf-8") as f:
                f.write(render_detail_page(repo, category, enriched, doc_url_map))

            # Write monorepo sub-project pages
            if any(sp.get("readme_content") for sp in subprojects):
                items_dir = os.path.join(repo_dir, "items")
                os.makedirs(items_dir, exist_ok=True)
                for sp in subprojects:
                    if not sp.get("readme_content"):
                        continue
                    with open(os.path.join(items_dir, f"{sp['slug']}.html"), "w", encoding="utf-8") as f:
                        f.write(render_subproject_page(repo, sp, subprojects, doc_url_map))

            # Write documentation markdown pages
            if docs:
                docs_dir = os.path.join(repo_dir, "docs")
                os.makedirs(docs_dir, exist_ok=True)
                for doc in docs:
                    with open(os.path.join(docs_dir, f"{doc['slug']}.html"), "w", encoding="utf-8") as f:
                        f.write(render_doc_page(repo, doc, docs, doc_url_map))

            cards_html.append(render_card(repo, category, enriched))

        count_label = "project" if len(category_repos) == 1 else "projects"
        sections_html_parts.append(
            f'''<section class="category-section" data-category="{cat_slug}">
            <div class="section-header">
                <h2 class="section-title">{safe_category}</h2>
                <span class="section-count">{len(category_repos)} {count_label}</span>
            </div>
            <div class="grid">
{chr(10).join(cards_html)}
            </div>
        </section>'''
        )

    stats_html = f'''            <div class="stat-item">
                <span class="stat-value">{len(filtered_repos)}</span>
                <span class="stat-label">Repositories</span>
            </div>
            <div class="stat-item">
                <span class="stat-value">{monorepo_items_count}</span>
                <span class="stat-label">Monorepo Modules</span>
            </div>
            <div class="stat-item">
                <span class="stat-value">{docs_pages_count}</span>
                <span class="stat-label">Doc Pages</span>
            </div>
            <div class="stat-item">
                <span class="stat-value">{demo_count}</span>
                <span class="stat-label">Live Demos</span>
            </div>'''

    with open(index_path, "r", encoding="utf-8") as f:
        document = f.read()

    document = replace_marker_block(
        document, "<!-- STATS_START -->", "<!-- STATS_END -->", stats_html
    )
    document = replace_marker_block(
        document,
        "<!-- FILTERS_START -->",
        "<!-- FILTERS_END -->",
        "\n            ".join(filter_buttons_parts),
    )
    document = replace_marker_block(
        document,
        "<!-- PROJECTS_START -->",
        "<!-- PROJECTS_END -->",
        "\n\n        ".join(sections_html_parts),
    )

    with open(index_path, "w", encoding="utf-8") as f:
        f.write(document)

    print(
        f"Portfolio generated successfully: {len(filtered_repos)} repositories, "
        f"{monorepo_items_count} monorepo modules, {docs_pages_count} doc pages "
        f"across {len(sorted_categories)} categories."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Sahajanand Digital portfolio pages.")
    parser.add_argument(
        "--input",
        help="Optional path to a local repositories JSON file instead of querying the GitHub API.",
    )
    parser.add_argument(
        "--enriched-json",
        help="Optional path to pre-fetched enrichment JSON file for offline testing.",
    )
    parser.add_argument(
        "--skip-enrichment",
        action="store_true",
        help="Skip fetching repo trees, READMEs, and docs.",
    )
    args = parser.parse_args()

    try:
        repos = load_repos(args.input)
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error fetching repositories: {exc}", file=sys.stderr)
        return 1

    try:
        if args.enriched_json:
            with open(args.enriched_json, "r", encoding="utf-8") as f:
                enriched_map = json.load(f)
        else:
            filtered = [r for r in repos if r.get("name") and r["name"] not in EXCLUDED_REPOS]
            enriched_map = repo_enrichment.enrich_repositories(filtered, skip_network=args.skip_enrichment)
        build_portfolio(repos, enriched_map)
    except Exception as exc:
        print(f"Error building portfolio: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
