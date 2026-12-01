"""Repository tree inspection, monorepo detection, and Markdown rendering helpers."""

from __future__ import annotations

import html
import json
import os
import posixpath
import re
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

GITHUB_OWNER = "sahajananddigital"

IGNORED_DIRS = {
    ".git",
    ".github",
    ".agents",
    ".gemini",
    ".vscode",
    "node_modules",
    "vendor",
    "dist",
    "build",
    "__pycache__",
}

GENERIC_APP_DIRS = {
    "src",
    "public",
    "assets",
    "images",
    "img",
    "css",
    "js",
    "docs",
    "doc",
    "document",
    "documents",
    "documentation",
    "scripts",
    "test",
    "tests",
    "includes",
    "api",
    "graphs",
    "history",
    "logo",
    "google",
    "bin",
    "func",
    "install",
    "web",
    "backend",
    "frontend",
    "models",
    "fixtures",
    "reports",
    "schemas",
    "jobs",
    "regional",
    "dummy",
    "fyo",
    "main",
    "app",
    "plugin",
    "functions",
    "scratch",
    "examples",
    "tools",
    "shared-ui",
}

MONOREPO_CONTAINERS = {
    "packages",
    "plugins",
    "apps",
    "addons",
    "extensions",
    "modules",
    "core-infra",
    "google apps script",
    "php-apis",
}

IGNORED_MD_FILENAMES = {
    "agents.md",
    "gemini.md",
    "claude.md",
    "ai_context.md",
    "ai_readme.md",
    "ai_brain.md",
    "skill.md",
    "license.md",
    "changelog.md",
    "code_of_conduct.md",
    "security.md",
}

DOC_DIR_NAMES = {"docs", "doc", "document", "documents", "documentation"}
MAX_DOC_FILES_PER_REPO = 30
MAX_SUBPROJECTS_PER_REPO = 25


def _github_headers(raw: bool = False) -> dict[str, str]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    headers = {
        "User-Agent": "sahajananddigital-portfolio-generator",
        "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_repo_tree(repo_name: str, branch: str) -> list[dict]:
    """Fetch recursive git tree items for a repository, returning [] on failure."""
    encoded_branch = urllib.parse.quote(branch or "main", safe="")
    url = (
        f"https://api.github.com/repos/{GITHUB_OWNER}/{urllib.parse.quote(repo_name)}"
        f"/git/trees/{encoded_branch}?recursive=1"
    )
    req = urllib.request.Request(url, headers=_github_headers())
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return payload.get("tree", []) if isinstance(payload, dict) else []
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
        return []


def fetch_raw_file(repo_name: str, branch: str, path: str) -> str:
    """Fetch raw UTF-8 text content of a repository file."""
    encoded_branch = urllib.parse.quote(branch or "main", safe="/")
    encoded_path = urllib.parse.quote(path, safe="/")
    raw_url = f"https://raw.githubusercontent.com/{GITHUB_OWNER}/{urllib.parse.quote(repo_name)}/{encoded_branch}/{encoded_path}"
    req = urllib.request.Request(raw_url, headers={"User-Agent": "sahajananddigital-portfolio-generator"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, urllib.error.HTTPError, OSError):
        return ""


def _is_ignored_path(path: str) -> bool:
    parts = path.split("/")
    for part in parts[:-1]:
        if part.lower() in IGNORED_DIRS or part.startswith("."):
            return True
    return False


def slugify_path(path: str) -> str:
    """Convert a repository file path into a clean URL-safe HTML filename slug."""
    no_ext = re.sub(r"\.[^.]+$", "", path)
    slug = re.sub(r"[^a-z0-9]+", "-", no_ext.lower()).strip("-")
    return slug or "document"


def extract_markdown_title(md_text: str, fallback_path: str) -> str:
    """Extract the first Markdown H1/H2 heading or format the filename nicely."""
    for line in md_text.splitlines():
        stripped = line.strip()
        m = re.match(r"^#{1,2}\s+(.+)$", stripped)
        if m:
            title = re.sub(r":[a-z0-9_+-]+:", "", m.group(1))
            title = re.sub(r"[`*_]", "", title).strip()
            if title:
                return title
    base = posixpath.basename(fallback_path)
    if base.lower() in {"readme.md", "index.md"}:
        parent = posixpath.basename(posixpath.dirname(fallback_path))
        if parent:
            base = parent
    else:
        base = re.sub(r"\.md$", "", base, flags=re.IGNORECASE)
    return base.replace("-", " ").replace("_", " ").strip() or fallback_path


def extract_readme_summary(md_text: str, max_len: int = 190) -> str:
    """Extract a clean one-paragraph summary from Markdown text."""
    if not md_text:
        return ""
    in_code = False
    para_lines: list[str] = []

    lines = md_text.splitlines()
    for idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        if line.startswith(("```", "~~~")):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not line:
            if para_lines:
                break
            continue
        if idx + 1 < len(lines) and re.match(r"^(?:={3,}|-{3,})$", lines[idx + 1].strip()):
            if para_lines:
                break
            continue
        if re.match(r"^(?:={3,}|-{3,})$", line):
            continue
        if re.match(r"^https?://\S+$", line):
            continue
        if line.startswith(("#", "|", "---", "***", ">", "![", "[![")):
            if para_lines:
                break
            continue
        if line.startswith("<") and line.endswith(">"):
            continue
        if re.match(r"^[-*+]\s+", line) or re.match(r"^\d+\.\s+", line):
            if para_lines:
                break
            continue
        para_lines.append(line)

    text = " ".join(para_lines)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"[*_~]+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
    return text


def extract_readme_links(md_text: str, repo_name: str) -> list[dict]:
    """Extract notable external/demo links from README tables, headings, or bullet lists."""
    if not md_text:
        return []

    links: list[dict] = []
    seen_urls: set[str] = set()
    repo_root_url = f"https://github.com/{GITHUB_OWNER}/{repo_name}".lower()
    current_heading = ""

    def _add_link(label: str, url: str) -> None:
        clean_url = url.strip().rstrip(").,;")
        lower_url = clean_url.lower()
        if not clean_url.startswith(("http://", "https://")):
            return
        if any(
            skip in lower_url
            for skip in (
                "shields.io",
                "badge",
                "travis-ci",
                "codecov",
                "github.com/login",
                "raw.githubusercontent.com",
                "/issues",
                "/pulls",
                "/actions",
                "/graphs",
                "/stargazers",
                "/watchers",
                "/network/members",
            )
        ):
            return
        if lower_url.rstrip("/") == repo_root_url:
            return
        if clean_url in seen_urls:
            return
        seen_urls.add(clean_url)
        clean_label = re.sub(r"[`*_]", "", label).strip() or clean_url
        links.append({"label": clean_label, "url": clean_url})

    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        heading_match = re.match(r"^#{1,4}\s+(.+)$", line)
        if heading_match:
            current_heading = heading_match.group(1).strip()
            continue

        # Markdown table row: | Label | https://... |
        if line.startswith("|") and "|" in line[1:]:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 2 and not all(set(c) <= set("-: ") for c in cells):
                row_urls = re.findall(r"https?://[^\s|)>]+", line)
                for u in row_urls:
                    label_candidate = next(
                        (c for c in cells if "http" not in c and c and not c.startswith("---")),
                        current_heading or u,
                    )
                    md_link = re.search(r"\[([^\]]+)\]\((https?://[^)]+)\)", line)
                    if md_link:
                        _add_link(md_link.group(1), md_link.group(2))
                    else:
                        _add_link(label_candidate, u)
            continue

        # Markdown link [Label](https://...)
        for label, url in re.findall(r"(?<!!)\[([^\]]+)\]\((https?://[^)\s]+)\)", line):
            _add_link(label, url)

        # Standalone bare URL under a heading
        if re.match(r"^https?://\S+$", line):
            _add_link(current_heading or line, line)

    return links[:24]


def _resolve_repo_path(base_dir: str, rel_path: str) -> str:
    joined = posixpath.join(base_dir, rel_path) if base_dir else rel_path
    norm = posixpath.normpath(joined)
    return "" if norm == "." else norm.lstrip("/")


def render_markdown_to_html(
    md_text: str,
    repo_name: str,
    branch: str,
    current_file_path: str,
    doc_url_map: dict[str, str] | None = None,
    current_page_depth_prefix: str = "",
) -> str:
    """Convert GitHub-Flavored Markdown into clean, safe HTML with resolved repo links/images."""
    if not md_text:
        return ""

    doc_url_map = doc_url_map or {}
    base_dir = posixpath.dirname(current_file_path)

    def resolve_href(href: str) -> tuple[str, bool]:
        """Return (resolved_url, is_external)."""
        href = href.strip()
        if not href:
            return "#", False
        if href.startswith("#"):
            return href, False
        if href.startswith(("http://", "https://", "mailto:")):
            return href, href.startswith(("http://", "https://"))

        path_part, _, anchor = href.partition("#")
        resolved = _resolve_repo_path(base_dir, path_part)
        if resolved in doc_url_map:
            target = f"{current_page_depth_prefix}{doc_url_map[resolved]}"
            if anchor:
                target = f"{target}#{anchor}"
            return target, False

        encoded = urllib.parse.quote(resolved, safe="/")
        github_url = f"https://github.com/{GITHUB_OWNER}/{urllib.parse.quote(repo_name)}/blob/{urllib.parse.quote(branch or 'main')}/{encoded}"
        if anchor:
            github_url = f"{github_url}#{anchor}"
        return github_url, True

    def resolve_img_src(src: str) -> str:
        src = src.strip()
        if src.startswith(("http://", "https://", "data:")):
            return src
        resolved = _resolve_repo_path(base_dir, src)
        encoded = urllib.parse.quote(resolved, safe="/")
        return f"https://raw.githubusercontent.com/{GITHUB_OWNER}/{urllib.parse.quote(repo_name)}/{urllib.parse.quote(branch or 'main')}/{encoded}"

    def render_inline(text: str) -> str:
        tokens: list[str] = []

        def stash(rendered_html: str) -> str:
            idx = len(tokens)
            tokens.append(rendered_html)
            return f"\x00TOK{idx}\x00"

        # 1. Inline code
        def _code_sub(m: re.Match) -> str:
            return stash(f"<code>{html.escape(m.group(1))}</code>")

        text = re.sub(r"`([^`]+)`", _code_sub, text)

        # 2. Images ![alt](src)
        def _img_sub(m: re.Match) -> str:
            alt = html.escape(m.group(1), quote=True)
            src = html.escape(resolve_img_src(m.group(2)), quote=True)
            return stash(f'<img src="{src}" alt="{alt}" loading="lazy">')

        text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", _img_sub, text)

        # 3. Markdown links [label](href)
        def _link_sub(m: re.Match) -> str:
            label = html.escape(m.group(1))
            href, is_ext = resolve_href(m.group(2))
            safe_href = html.escape(href, quote=True)
            attrs = ' target="_blank" rel="noopener noreferrer"' if is_ext else ""
            return stash(f'<a href="{safe_href}"{attrs}>{label}</a>')

        text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", _link_sub, text)

        # 4. Bare URLs
        def _bare_url_sub(m: re.Match) -> str:
            url = m.group(1)
            safe_url = html.escape(url, quote=True)
            return stash(f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">{html.escape(url)}</a>')

        text = re.sub(r"(?<![\"'>])(https?://[^\s<>)\]]+)", _bare_url_sub, text)

        # Escape remaining text before formatting tags
        escaped = html.escape(text)
        escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
        escaped = re.sub(r"__(.+?)__", r"<strong>\1</strong>", escaped)
        escaped = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", escaped)
        escaped = re.sub(r"~~(.+?)~~", r"<del>\1</del>", escaped)

        for idx, tok_html in enumerate(tokens):
            escaped = escaped.replace(f"\x00TOK{idx}\x00", tok_html)
        return escaped

    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code block
        fence_match = re.match(r"^(```+|~~~+)(.*)$", stripped)
        if fence_match:
            fence_char = fence_match.group(1)[0]
            fence_len = len(fence_match.group(1))
            lang = fence_match.group(2).strip()
            code_lines: list[str] = []
            i += 1
            while i < n:
                end_match = re.match(rf"^{re.escape(fence_char)}{{{fence_len},}}\s*$", lines[i].strip())
                if end_match:
                    i += 1
                    break
                code_lines.append(lines[i])
                i += 1
            lang_cls = f' class="language-{html.escape(lang, quote=True)}"' if lang else ""
            out.append(f"<pre><code{lang_cls}>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        # Horizontal rule
        if re.match(r"^(?:-{3,}|\*{3,}|_{3,})$", stripped):
            out.append("<hr>")
            i += 1
            continue

        # Setext headings (Title\n==== or Title\n----)
        if i + 1 < n and re.match(r"^(?:={3,}|-{3,})$", lines[i + 1].strip()):
            level = 1 if lines[i + 1].strip().startswith("=") else 2
            anchor = re.sub(r"[^a-z0-9]+", "-", stripped.lower()).strip("-")
            id_attr = f' id="{html.escape(anchor, quote=True)}"' if anchor else ""
            out.append(f"<h{level}{id_attr}>{render_inline(stripped)}</h{level}>")
            i += 2
            continue

        # Headings
        h_match = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", stripped)
        if h_match:
            level = len(h_match.group(1))
            heading_text = h_match.group(2)
            anchor = re.sub(r"[^a-z0-9]+", "-", heading_text.lower()).strip("-")
            id_attr = f' id="{html.escape(anchor, quote=True)}"' if anchor else ""
            out.append(f"<h{level}{id_attr}>{render_inline(heading_text)}</h{level}>")
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            quote_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            out.append(f"<blockquote><p>{render_inline(' '.join(quote_lines))}</p></blockquote>")
            continue

        # Pipe table
        if (
            "|" in stripped
            and i + 1 < n
            and re.match(r"^\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1].strip())
        ):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            th_html = "".join(f"<th>{render_inline(h)}</th>" for h in headers)
            tr_html = "".join(
                "<tr>" + "".join(f"<td>{render_inline(c)}</td>" for c in row) + "</tr>"
                for row in rows
            )
            out.append(
                f'<div class="table-wrap"><table><thead><tr>{th_html}</tr></thead><tbody>{tr_html}</tbody></table></div>'
            )
            continue

        # Unordered or ordered list
        ul_match = re.match(r"^[-*+]\s+(.+)$", stripped)
        ol_match = re.match(r"^\d+\.\s+(.+)$", stripped)
        if ul_match or ol_match:
            tag = "ul" if ul_match else "ol"
            items: list[str] = []
            pattern = r"^[-*+]\s+(.+)$" if ul_match else r"^\d+\.\s+(.+)$"
            while i < n:
                cur = lines[i].strip()
                m = re.match(pattern, cur)
                if not m:
                    break
                item_text = m.group(1)
                task = re.match(r"^\[(x|X| )\]\s+(.+)$", item_text)
                if task:
                    checked = "checked" if task.group(1).lower() == "x" else ""
                    items.append(
                        f'<li class="task-item"><input type="checkbox" disabled {checked}> {render_inline(task.group(2))}</li>'
                    )
                else:
                    items.append(f"<li>{render_inline(item_text)}</li>")
                i += 1
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
            continue

        # Paragraph
        para: list[str] = []
        while i < n:
            cur = lines[i].strip()
            if (
                not cur
                or cur.startswith(("#", ">", "```", "~~~"))
                or re.match(r"^(?:-{3,}|\*{3,}|_{3,})$", cur)
                or re.match(r"^[-*+]\s+", cur)
                or re.match(r"^\d+\.\s+", cur)
            ):
                break
            if "|" in cur and i + 1 < n and re.match(r"^\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1].strip()):
                break
            para.append(cur)
            i += 1
        out.append(f"<p>{render_inline(' '.join(para))}</p>")

    return "\n".join(out)


def _detect_subprojects(tree: list[dict], repo_name: str, is_fork: bool) -> list[dict]:
    """Identify monorepo packages, plugins, or sub-apps inside a repository tree."""
    if is_fork:
        return []

    blobs = {
        item["path"]
        for item in tree
        if item.get("type") == "blob" and not _is_ignored_path(item["path"])
    }

    dir_files: dict[str, list[str]] = {}
    for path in blobs:
        if "/" not in path:
            continue
        parent = posixpath.dirname(path)
        dir_files.setdefault(parent, []).append(posixpath.basename(path))

    candidates: dict[str, dict] = {}

    # 1. Explicit monorepo container folders (packages/*, plugins/*, apps/*, etc.)
    for path in sorted(blobs):
        parts = path.split("/")
        if len(parts) >= 3 and parts[0].lower() in MONOREPO_CONTAINERS:
            sub_dir = f"{parts[0]}/{parts[1]}"
            if sub_dir in candidates:
                continue
            sub_name = parts[1]
            if sub_name.lower() in IGNORED_DIRS or sub_name.startswith("."):
                continue
            files_in_dir = [
                f for p, flist in dir_files.items() if p == sub_dir or p.startswith(sub_dir + "/") for f in flist
            ]
            readme_path = next(
                (p for p in blobs if p.lower() == f"{sub_dir.lower()}/readme.md"),
                "",
            )
            pkg_json_path = f"{sub_dir}/package.json" if f"{sub_dir}/package.json" in blobs else ""
            if readme_path or pkg_json_path or any(f.endswith((".php", ".html", ".md", ".gs")) for f in files_in_dir):
                candidates[sub_dir] = {
                    "name": sub_name,
                    "path": sub_dir,
                    "readme_path": readme_path,
                    "package_json_path": pkg_json_path,
                    "has_index_html": f"{sub_dir}/index.html" in blobs,
                }

    # 2. Top-level multi-project folders (workflow-tools, photo-frame-react, selfie.sahajananddigital.in, etc.)
    top_level_candidates: dict[str, dict] = {}
    for path in sorted(blobs):
        parts = path.split("/")
        if len(parts) < 2:
            continue
        top_dir = parts[0]
        if top_dir.lower() in IGNORED_DIRS or top_dir.lower() in GENERIC_APP_DIRS or top_dir.startswith("."):
            continue
        if top_dir in top_level_candidates or any(k.startswith(f"{top_dir}/") for k in candidates):
            continue
        readme_path = next((p for p in blobs if p.lower() == f"{top_dir.lower()}/readme.md"), "")
        pkg_json_path = f"{top_dir}/package.json" if f"{top_dir}/package.json" in blobs else ""
        has_index_html = f"{top_dir}/index.html" in blobs
        if readme_path or pkg_json_path or has_index_html:
            top_level_candidates[top_dir] = {
                "name": top_dir,
                "path": top_dir,
                "readme_path": readme_path,
                "package_json_path": pkg_json_path,
                "has_index_html": has_index_html,
            }

    if len(top_level_candidates) >= 2 or (
        len(top_level_candidates) == 1
        and any(k in repo_name.lower() for k in ("plugins", "extensions", "tools", "projects"))
    ):
        for k, v in top_level_candidates.items():
            candidates.setdefault(k, v)

    items = sorted(candidates.values(), key=lambda x: x["name"].lower())
    return items[:MAX_SUBPROJECTS_PER_REPO]


def _detect_doc_markdowns(
    tree: list[dict],
    is_fork: bool,
    subproject_readmes: set[str],
) -> tuple[list[str], bool]:
    """Identify markdown documentation files and whether docs/index.html exists."""
    blobs = [
        item["path"]
        for item in tree
        if item.get("type") == "blob" and not _is_ignored_path(item["path"])
    ]
    has_docs_site = any(
        p.lower() in {"docs/index.html", "document/index.html", "documentation/index.html"}
        for p in blobs
    )
    if is_fork and len(tree) > 500:
        return [], has_docs_site

    doc_mds: list[str] = []
    for path in sorted(blobs):
        lower = path.lower()
        if not lower.endswith(".md"):
            continue
        base = posixpath.basename(lower)
        if lower == "readme.md":
            continue
        if path in subproject_readmes:
            continue
        if base in IGNORED_MD_FILENAMES:
            continue

        parts = lower.split("/")
        in_docs_dir = any(p in DOC_DIR_NAMES for p in parts[:-1])

        if is_fork:
            if in_docs_dir:
                doc_mds.append(path)
        else:
            if in_docs_dir or len(parts) <= 3:
                doc_mds.append(path)

    return doc_mds[:MAX_DOC_FILES_PER_REPO], has_docs_site


def inspect_single_repo(repo: dict) -> dict:
    """Fetch and assemble README, monorepo sub-projects, links, and doc pages for one repo."""
    name = repo["name"]
    branch = repo.get("default_branch") or "main"
    is_fork = bool(repo.get("fork"))

    tree = fetch_repo_tree(name, branch)
    blobs = {
        item["path"]
        for item in tree
        if item.get("type") == "blob" and not _is_ignored_path(item["path"])
    }

    root_readme_path = next((p for p in blobs if p.lower() == "readme.md"), "")
    root_readme = fetch_raw_file(name, branch, root_readme_path) if root_readme_path else ""

    subprojects = _detect_subprojects(tree, name, is_fork)
    subproject_readmes = {sp["readme_path"] for sp in subprojects if sp.get("readme_path")}

    doc_paths, has_docs_site = _detect_doc_markdowns(tree, is_fork, subproject_readmes)

    # Fetch sub-project READMEs / package.json and doc markdowns in parallel
    files_to_fetch: list[str] = []
    for sp in subprojects:
        if sp.get("readme_path"):
            files_to_fetch.append(sp["readme_path"])
        if sp.get("package_json_path"):
            files_to_fetch.append(sp["package_json_path"])
    files_to_fetch.extend(doc_paths)

    fetched: dict[str, str] = {}
    if files_to_fetch:
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = {path: pool.submit(fetch_raw_file, name, branch, path) for path in set(files_to_fetch)}
            for path, fut in futures.items():
                fetched[path] = fut.result()

    readme_links = extract_readme_links(root_readme, name)
    link_segments: list[tuple[str, str, str]] = []
    for item in readme_links:
        parsed_path = urllib.parse.urlparse(item["url"]).path.strip("/")
        last_seg = re.sub(r"[^a-z0-9]+", "", posixpath.basename(parsed_path).lower()) if parsed_path else ""
        full_key = re.sub(r"[^a-z0-9]+", "", item["url"].lower())
        link_segments.append((last_seg, full_key, item["url"]))

    enriched_subprojects: list[dict] = []
    used_item_slugs: set[str] = set()
    for sp in subprojects:
        sp_readme = fetched.get(sp["readme_path"], "") if sp.get("readme_path") else ""
        sp_pkg_raw = fetched.get(sp["package_json_path"], "") if sp.get("package_json_path") else ""
        sp_desc = extract_readme_summary(sp_readme, max_len=150) if sp_readme else ""
        if not sp_desc and sp_pkg_raw:
            try:
                sp_desc = (json.loads(sp_pkg_raw).get("description") or "").strip()
            except ValueError:
                pass

        # Match live URL from README links (prefer exact path segment match over substring)
        sp_key = re.sub(r"[^a-z0-9]+", "", sp["name"].lower())
        live_url = next((u for seg, _, u in link_segments if sp_key and seg == sp_key), "")
        if not live_url:
            live_url = next((u for _, fk, u in link_segments if sp_key and sp_key in fk), "")

        item_slug = slugify_path(sp["name"])
        if item_slug in used_item_slugs:
            item_slug = slugify_path(sp["path"])
        used_item_slugs.add(item_slug)

        enriched_subprojects.append(
            {
                "name": sp["name"],
                "path": sp["path"],
                "slug": item_slug,
                "description": sp_desc,
                "readme_path": sp["readme_path"],
                "readme_content": sp_readme,
                "live_url": live_url,
                "github_url": f"https://github.com/{GITHUB_OWNER}/{urllib.parse.quote(name)}/tree/{urllib.parse.quote(branch)}/{urllib.parse.quote(sp['path'], safe='/')}",
            }
        )

    enriched_docs: list[dict] = []
    used_doc_slugs: set[str] = set()
    for doc_path in doc_paths:
        content = fetched.get(doc_path, "")
        if not content.strip():
            continue
        doc_slug = slugify_path(doc_path)
        while doc_slug in used_doc_slugs:
            doc_slug = f"{doc_slug}-doc"
        used_doc_slugs.add(doc_slug)
        enriched_docs.append(
            {
                "path": doc_path,
                "slug": doc_slug,
                "title": extract_markdown_title(content, doc_path),
                "summary": extract_readme_summary(content, max_len=140),
                "content": content,
                "github_url": f"https://github.com/{GITHUB_OWNER}/{urllib.parse.quote(name)}/blob/{urllib.parse.quote(branch)}/{urllib.parse.quote(doc_path, safe='/')}",
            }
        )

    # Disambiguate duplicate doc titles across different folders (e.g. monorepo packages)
    title_counts: dict[str, int] = {}
    for d in enriched_docs:
        title_counts[d["title"]] = title_counts.get(d["title"], 0) + 1
    for d in enriched_docs:
        if title_counts[d["title"]] > 1:
            parts = d["path"].split("/")
            scope = parts[-3] if len(parts) >= 3 and parts[-2].lower() in DOC_DIR_NAMES else (parts[-2] if len(parts) >= 2 else "")
            if scope:
                d["title"] = f"{d['title']} ({scope})"

    return {
        "root_readme_path": root_readme_path,
        "root_readme": root_readme,
        "readme_summary": extract_readme_summary(root_readme),
        "readme_links": readme_links,
        "subprojects": enriched_subprojects,
        "is_monorepo": len(enriched_subprojects) >= 2
        or (len(enriched_subprojects) == 1 and "monorepo" in root_readme.lower()),
        "docs": enriched_docs,
        "has_docs_site": has_docs_site,
        "docs_folder_url": (
            f"https://github.com/{GITHUB_OWNER}/{urllib.parse.quote(name)}/tree/{urllib.parse.quote(branch)}/docs"
            if any(p.lower().startswith("docs/") for p in blobs)
            else ""
        ),
    }


def enrich_repositories(repos: list[dict], skip_network: bool = False) -> dict[str, dict]:
    """Enrich a list of repositories concurrently with README, monorepo, and docs data."""
    if skip_network:
        return {r["name"]: {} for r in repos if r.get("name")}

    results: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {r["name"]: pool.submit(inspect_single_repo, r) for r in repos if r.get("name")}
        for name, fut in futures.items():
            try:
                results[name] = fut.result()
            except Exception:
                results[name] = {}
    return results
