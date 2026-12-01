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

GITHUB_USERNAME = "sahajananddigital"
EXCLUDED_REPOS = {"sahajananddigital", "sahajananddigital.github.io"}
PROJECTS_DIR = "projects"

# Categorization Logic (ordered by specificity)
CATEGORIES = {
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
    "WordPress & Plugins": [
        "wordpress",
        "wp-",
        "woocommerce",
        "elementor",
        "gutenberg",
        "quickwp",
        "divi",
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


def get_category(repo: dict) -> str:
    """Assign a repository to a portfolio category based on name, description, and topics."""
    name = (repo.get("name") or "").lower()
    desc = (repo.get("description") or "").lower()
    topics = [t.lower() for t in (repo.get("topics") or [])]
    combined_text = f"{name} {desc} {' '.join(topics)}"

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
    return (
        category.lower()
        .replace("&", "and")
        .replace(" ", "-")
    )


def clean_stale_project_dirs(active_names: set[str]) -> None:
    """Remove directories under projects/ that no longer correspond to active repos."""
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    for entry in os.listdir(PROJECTS_DIR):
        entry_path = os.path.join(PROJECTS_DIR, entry)
        if os.path.isdir(entry_path) and entry not in active_names:
            shutil.rmtree(entry_path)


def render_detail_page(repo: dict, category: str) -> str:
    """Render the standalone detail HTML page for a single repository."""
    name = repo["name"]
    safe_name = html.escape(name)
    safe_category = html.escape(category)
    raw_desc = (repo.get("description") or "").strip()
    safe_desc = html.escape(raw_desc) if raw_desc else "Open-source repository by Sahajanand Digital."
    html_url = html.escape(repo.get("html_url") or "#", quote=True)
    homepage = normalize_homepage(repo.get("homepage"))
    safe_homepage = html.escape(homepage, quote=True)
    language = (repo.get("language") or "").strip()
    safe_language = html.escape(language) if language else "Multiple / N/A"
    stars = int(repo.get("stargazers_count") or 0)
    forks = int(repo.get("forks_count") or 0)
    is_fork = bool(repo.get("fork"))
    is_archived = bool(repo.get("archived"))
    default_branch = html.escape(repo.get("default_branch") or "main")
    license_info = repo.get("license") or {}
    license_name = html.escape(license_info.get("spdx_id") or license_info.get("name") or "Not specified")
    _, updated_human = format_date(repo.get("pushed_at") or repo.get("updated_at"))
    topics = repo.get("topics") or []

    badges_html = f'<span class="badge badge-category">{safe_category}</span>'
    badges_html += (
        '<span class="badge badge-fork">Fork</span>'
        if is_fork
        else '<span class="badge badge-original">Original</span>'
    )
    if is_archived:
        badges_html += '<span class="badge badge-archived">Archived</span>'

    topics_html = ""
    if topics:
        pills = "".join(f'<span class="topic-pill">#{html.escape(t)}</span>' for t in topics)
        topics_html = f'<div class="topics">{pills}</div>'

    if homepage:
        actions_html = (
            f'<a href="{safe_homepage}" class="btn" target="_blank" rel="noopener noreferrer">Open Live Demo &nearr;</a>'
            f'<a href="{html_url}" class="btn btn-outline" target="_blank" rel="noopener noreferrer">View Source on GitHub &nearr;</a>'
        )
    else:
        actions_html = (
            f'<a href="{html_url}" class="btn" target="_blank" rel="noopener noreferrer">View Source on GitHub &nearr;</a>'
        )

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_name} | Sahajanand Digital</title>
    <style>
        :root {{
            --primary: #2563eb;
            --primary-dark: #1d4ed8;
            --primary-soft: #eff6ff;
            --bg: #f8fafc;
            --text-main: #0f172a;
            --text-muted: #64748b;
            --card-bg: #ffffff;
            --border: #e2e8f0;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg);
            color: var(--text-main);
            line-height: 1.6;
            padding: 2rem 1rem;
        }}
        .container {{
            max-width: 820px;
            margin: 0 auto;
            background: var(--card-bg);
            padding: 2.25rem;
            border-radius: 0.75rem;
            border: 1px solid var(--border);
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
        }}
        .breadcrumb {{
            font-size: 0.875rem;
            color: var(--text-muted);
            margin-bottom: 1.25rem;
        }}
        .breadcrumb a {{
            color: var(--primary);
            text-decoration: none;
            font-weight: 500;
        }}
        .breadcrumb a:hover {{ text-decoration: underline; }}
        .badges {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin-bottom: 0.85rem;
        }}
        .badge {{
            display: inline-flex;
            align-items: center;
            padding: 0.2rem 0.65rem;
            border-radius: 9999px;
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.02em;
        }}
        .badge-category {{ background: var(--primary-soft); color: var(--primary-dark); }}
        .badge-original {{ background: #ecfdf5; color: #047857; }}
        .badge-fork {{ background: #f1f5f9; color: #475569; }}
        .badge-archived {{ background: #fef3c7; color: #b45309; }}
        h1 {{
            color: var(--text-main);
            margin-bottom: 0.75rem;
            font-size: clamp(1.6rem, 3vw, 2.25rem);
            word-break: break-word;
        }}
        .description {{
            margin-bottom: 1.5rem;
            color: var(--text-muted);
            font-size: 1.075rem;
        }}
        .topics {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            margin-bottom: 1.75rem;
        }}
        .topic-pill {{
            background: #f1f5f9;
            color: #334155;
            padding: 0.2rem 0.6rem;
            border-radius: 0.375rem;
            font-size: 0.8rem;
            font-weight: 500;
        }}
        .meta-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 0.9rem;
            padding: 1rem;
            background: var(--bg);
            border: 1px solid var(--border);
            border-radius: 0.5rem;
            margin-bottom: 1.75rem;
        }}
        .meta-item {{ display: flex; flex-direction: column; }}
        .meta-label {{ font-size: 0.75rem; text-transform: uppercase; color: var(--text-muted); letter-spacing: 0.04em; }}
        .meta-value {{ font-size: 0.95rem; font-weight: 600; color: var(--text-main); margin-top: 0.15rem; }}
        .actions {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.75rem;
        }}
        .btn {{
            display: inline-block;
            padding: 0.65rem 1.25rem;
            background-color: var(--primary);
            color: white;
            text-decoration: none;
            border-radius: 0.5rem;
            font-weight: 500;
            transition: background-color 0.2s;
        }}
        .btn:hover {{ background-color: var(--primary-dark); }}
        .btn-outline {{
            background-color: transparent;
            color: var(--primary);
            border: 1px solid var(--primary);
        }}
        .btn-outline:hover {{ background-color: var(--primary); color: white; }}
        .back-link {{
            display: inline-block;
            margin-top: 2rem;
            color: var(--primary);
            text-decoration: none;
            font-weight: 500;
        }}
        .back-link:hover {{ text-decoration: underline; }}
    </style>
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
            {actions_html}
        </div>
        <a href="../../index.html" class="back-link">&larr; Back to Portfolio</a>
    </div>
</body>
</html>
'''


def render_card(repo: dict, category: str) -> str:
    """Render a single project card for index.html."""
    name = repo["name"]
    safe_name = html.escape(name)
    encoded_name = html.escape(urllib.parse.quote(name, safe="._-"), quote=True)
    safe_category = html.escape(category, quote=True)
    cat_slug = slugify_category(category)

    raw_desc = (repo.get("description") or "").strip()
    if raw_desc:
        desc_html = f'<p class="card-desc">{html.escape(raw_desc)}</p>'
    else:
        desc_html = '<p class="card-desc card-desc-empty">Open-source repository by Sahajanand Digital.</p>'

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

    search_blob = html.escape(
        f"{name} {raw_desc} {language} {' '.join(topics)} {category}".lower(),
        quote=True,
    )

    badges = (
        '<span class="badge badge-fork">Fork</span>'
        if is_fork
        else '<span class="badge badge-original">Original</span>'
    )
    if is_archived:
        badges += '<span class="badge badge-archived">Archived</span>'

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

    return f'''        <article class="card"
            data-name="{html.escape(name.lower(), quote=True)}"
            data-category="{cat_slug}"
            data-category-label="{safe_category}"
            data-fork="{"true" if is_fork else "false"}"
            data-demo="{has_demo}"
            data-stars="{stars}"
            data-updated="{html.escape(pushed_iso, quote=True)}"
            data-search="{search_blob}">
            <div class="card-header">
                <h3><a href="projects/{encoded_name}/index.html">{safe_name}</a></h3>
                <div class="card-badges">{badges}</div>
            </div>
            {desc_html}
            {topics_block}
            <div class="card-meta">{"".join(meta_parts)}</div>
            <div class="card-footer">
                <a href="projects/{encoded_name}/index.html" class="footer-link">Details &rarr;</a>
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


def build_portfolio(repos: list[dict], index_path: str = "index.html") -> None:
    """Generate project detail pages and update index.html."""
    filtered_repos = [
        repo
        for repo in repos
        if repo.get("name") and repo["name"] not in EXCLUDED_REPOS
    ]

    grouped_repos: dict[str, list[dict]] = {}
    for repo in filtered_repos:
        category = get_category(repo)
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
    original_count = 0

    for category in sorted_categories:
        category_repos = sorted(
            grouped_repos[category],
            key=lambda x: (
                bool(normalize_homepage(x.get("homepage"))),
                not bool(x.get("fork")),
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
            if normalize_homepage(repo.get("homepage")):
                demo_count += 1
            if not repo.get("fork"):
                original_count += 1

            repo_dir = os.path.join(PROJECTS_DIR, repo["name"])
            os.makedirs(repo_dir, exist_ok=True)
            detail_path = os.path.join(repo_dir, "index.html")
            with open(detail_path, "w", encoding="utf-8") as f:
                f.write(render_detail_page(repo, category))

            cards_html.append(render_card(repo, category))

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
                <span class="stat-label">Public Projects</span>
            </div>
            <div class="stat-item">
                <span class="stat-value">{original_count}</span>
                <span class="stat-label">Original Repos</span>
            </div>
            <div class="stat-item">
                <span class="stat-value">{demo_count}</span>
                <span class="stat-label">Live Demos</span>
            </div>
            <div class="stat-item">
                <span class="stat-value">{len(sorted_categories)}</span>
                <span class="stat-label">Categories</span>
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
        f"Portfolio generated successfully: {len(filtered_repos)} projects "
        f"across {len(sorted_categories)} categories."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Sahajanand Digital portfolio pages.")
    parser.add_argument(
        "--input",
        help="Optional path to a local repositories JSON file instead of querying the GitHub API.",
    )
    args = parser.parse_args()

    try:
        repos = load_repos(args.input)
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error fetching repositories: {exc}", file=sys.stderr)
        return 1

    try:
        build_portfolio(repos)
    except Exception as exc:
        print(f"Error building portfolio: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
