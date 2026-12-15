#!/usr/bin/env python3
"""Build personal blog HTML from ICLR 2027 Distill-format Markdown posts,
and export/validate posts for direct submission to iclr-blogposts/2027.

Usage:
  python3 scripts/build_blog.py
  python3 scripts/build_blog.py --new my-post --title "My Post Title"
  python3 scripts/build_blog.py --check [slug]
  python3 scripts/build_blog.py --export-iclr <slug> --out <dir> [--date 2027-04-30] [--camera-ready]
"""
import argparse
import html
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BLOG_DIR = ROOT / 'blog'
DEFAULT_INDEX_HTML = ROOT / 'blog.html'
SITE_URL = 'https://sh-jj.github.io'
ICLR_DEFAULT_DATE = '2027-04-30'

CITATION_KEY_STOPWORDS = {
    'a', 'an', 'the', 'of', 'in', 'on', 'for', 'to', 'and', 'or', 'what',
    'why', 'how', 'is', 'are', 'with', 'from', 'by', 'at', 'as', 'into',
}

POST_FILENAME_RE = re.compile(r'^(\d{4}-\d{2}-\d{2})-(.+)\.md$')


def strip_quotes(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
        return value[1:-1]
    return value


def parse_scalar(raw):
    text = raw.strip()
    if not text:
        return ''
    if text[0] in ('"', "'") and text[-1] == text[0] and len(text) >= 2:
        return text[1:-1]
    # Strip trailing inline comment for unquoted values
    if ' #' in text:
        text = text.split(' #', 1)[0].strip()
    low = text.lower()
    if low == 'true':
        return True
    if low == 'false':
        return False
    if text.startswith('[') and text.endswith(']'):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [strip_quotes(item) for item in inner.split(',') if item.strip()]
    return text


def split_frontmatter(text):
    """Return (frontmatter_text, body_text)."""
    if not text.startswith('---\n') and not text.startswith('---\r\n'):
        return '', text
    lines = text.splitlines()
    for idx in range(1, len(lines)):
        if lines[idx].strip() == '---':
            return '\n'.join(lines[1:idx]), '\n'.join(lines[idx + 1:]).lstrip('\n')
    return '', text


def parse_yaml_block(lines, start=0, base_indent=0):
    """Minimal indentation-aware YAML parser covering Distill frontmatter."""
    result = None
    i = start
    n = len(lines)
    while i < n:
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith('#'):
            i += 1
            continue
        indent = len(raw) - len(raw.lstrip(' '))
        if indent < base_indent:
            break
        if stripped.startswith('- '):
            if result is None:
                result = []
            item_rest = stripped[2:].strip()
            if ':' in item_rest and not item_rest.startswith(('"', "'")):
                key, _, val = item_rest.partition(':')
                item = {key.strip(): parse_scalar(val)} if val.strip() else {key.strip(): None}
                i += 1
                # Collect nested keys belonging to this list-item mapping
                child_indent = indent + 2
                while i < n:
                    nxt = lines[i]
                    nxt_stripped = nxt.strip()
                    if not nxt_stripped or nxt_stripped.startswith('#'):
                        i += 1
                        continue
                    nxt_indent = len(nxt) - len(nxt.lstrip(' '))
                    if nxt_indent < child_indent:
                        break
                    if nxt_stripped.startswith('- '):
                        break
                    ckey, _, cval = nxt_stripped.partition(':')
                    ckey = ckey.strip()
                    if cval.strip():
                        item[ckey] = parse_scalar(cval)
                        i += 1
                    else:
                        i += 1
                        sub_val, i = parse_yaml_block(lines, i, nxt_indent + 1)
                        item[ckey] = sub_val
                result.append(item)
            else:
                result.append(parse_scalar(item_rest))
                i += 1
        else:
            if result is None:
                result = {}
            key, sep, val = stripped.partition(':')
            if not sep:
                i += 1
                continue
            key = key.strip()
            if val.strip():
                result[key] = parse_scalar(val)
                i += 1
            else:
                i += 1
                sub_val, i = parse_yaml_block(lines, i, indent + 1)
                result[key] = sub_val if sub_val is not None else ''
    return result, i


def parse_frontmatter(fm_text):
    if not fm_text.strip():
        return {}
    parsed, _ = parse_yaml_block(fm_text.splitlines(), 0, 0)
    return parsed if isinstance(parsed, dict) else {}


def parse_bibtex(text):
    """Parse BibTeX entries into {key: {type, key, field: value}}."""
    entries = {}
    i = 0
    n = len(text)
    while i < n:
        at = text.find('@', i)
        if at == -1:
            break
        m = re.match(r'@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,', text[at:])
        if not m:
            i = at + 1
            continue
        entry_type = m.group(1).lower()
        key = m.group(2).strip()
        pos = at + m.end()
        fields = {'type': entry_type, 'key': key}
        while pos < n:
            while pos < n and text[pos] in ' \t\r\n,':
                pos += 1
            if pos >= n or text[pos] == '}':
                pos += 1
                break
            fm = re.match(r'([A-Za-z0-9_-]+)\s*=\s*', text[pos:])
            if not fm:
                pos += 1
                continue
            fname = fm.group(1).lower()
            pos += fm.end()
            if pos >= n:
                break
            if text[pos] == '{':
                depth = 1
                start = pos + 1
                pos += 1
                while pos < n and depth > 0:
                    if text[pos] == '{':
                        depth += 1
                    elif text[pos] == '}':
                        depth -= 1
                    pos += 1
                val = text[start:pos - 1]
            elif text[pos] == '"':
                start = pos + 1
                pos += 1
                while pos < n and text[pos] != '"':
                    if text[pos] == '\\' and pos + 1 < n:
                        pos += 2
                    else:
                        pos += 1
                val = text[start:pos]
                pos += 1
            else:
                start = pos
                while pos < n and text[pos] not in ',}\r\n':
                    pos += 1
                val = text[start:pos]
            val = re.sub(r'\s+', ' ', val).strip()
            if fname == 'author':
                fields['author_raw'] = val  # braces mark organization names
            val = val.replace('{', '').replace('}', '')
            fields[fname] = val
        entries[key] = fields
        i = pos
    return entries


def format_authors_short(author_str):
    if not author_str:
        return 'Unknown'
    # An "and" inside {braces} belongs to an organization name, not the author list.
    authors = [a.strip() for a in re.split(r'\s+and\s+(?![^{}]*\})', author_str) if a.strip()]
    surnames = []
    for a in authors:
        organization = re.fullmatch(r'\{([^{}]*)\}', a)
        a = a.replace('{', '').replace('}', '')
        if organization:
            surnames.append(a)
        elif ',' in a:
            surnames.append(a.split(',', 1)[0].strip())
        else:
            surnames.append(a.split()[-1].strip())
    if len(surnames) == 1:
        return surnames[0]
    if len(surnames) == 2:
        return f'{surnames[0]} & {surnames[1]}'
    return f'{surnames[0]} et al.'


def format_reference_html(entry):
    author = html.escape(entry.get('author', 'Unknown'))
    title = html.escape(entry.get('title', entry['key']))
    venue = html.escape(entry.get('journal') or entry.get('booktitle') or entry.get('publisher') or '')
    year = html.escape(entry.get('year', ''))
    url = entry.get('url', '')
    doi = entry.get('doi', '')
    if not url and doi:
        url = f'https://doi.org/{doi}'
    title_html = f'<a href="{html.escape(url)}" target="_blank" rel="noopener">{title}</a>' if url else title
    parts = [f'<strong>{title_html}</strong>']
    if author:
        parts.append(author)
    venue_year = ', '.join(p for p in [f'<em>{venue}</em>' if venue else '', year] if p)
    if venue_year:
        parts.append(venue_year)
    return '. '.join(parts) + '.'


def slugify_heading(text):
    clean = re.sub(r'<[^>]+>', '', text)
    clean = re.sub(r'[^\w\s-]', '', clean.lower()).strip()
    return re.sub(r'[-\s]+', '-', clean)


def format_display_date(date_str):
    try:
        dt = datetime.strptime(str(date_str), '%Y-%m-%d')
        return f'{dt.strftime("%b")} {dt.day}, {dt.year}'
    except ValueError:
        return str(date_str)


def estimate_read_minutes(body_md):
    text = re.sub(r'```[\s\S]*?```', ' ', body_md)
    text = re.sub(r'<[^>]+>', ' ', text)
    words = re.findall(r'\b\w+\b', text)
    return max(1, round(len(words) / 200))


def parse_liquid_attrs(attr_str):
    attrs = {}
    for m in re.finditer(r'([A-Za-z0-9_-]+)\s*=\s*"([^"]*)"', attr_str):
        attrs[m.group(1)] = m.group(2)
    for m in re.finditer(r"([A-Za-z0-9_-]+)\s*=\s*'([^']*)'", attr_str):
        attrs.setdefault(m.group(1), m.group(2))
    return attrs


def render_markdown_body(body_md, bib_entries, asset_prefix='../'):
    """Convert Distill/Jekyll Markdown to HTML, returning (html, citations, footnotes, headings, has_math)."""
    text = body_md.replace('\r\n', '\n')
    has_math = bool(re.search(r'(?<!\\)\$[^$\n]+?\$|\$\$[\s\S]+?\$\$', text))

    # 1. Protect fenced code blocks, inline code spans, and display math blocks first
    placeholders = {}

    def stash(content):
        token = f'@@BLOCK_{len(placeholders)}@@'
        placeholders[token] = content
        return token

    def replace_code_fence(match):
        lang = html.escape((match.group(1) or '').strip())
        code = html.escape(match.group(2))
        cls = f' class="language-{lang}"' if lang else ''
        return stash(f'<pre><code{cls}>{code}</code></pre>')

    text = re.sub(r'```([A-Za-z0-9_+-]*)\n([\s\S]*?)```', replace_code_fence, text)

    def replace_inline_code(match):
        return stash(f'<code>{html.escape(match.group(1))}</code>')

    text = re.sub(r'`([^`\n]+)`', replace_inline_code, text)

    # Strip standard Markdown/HTML comments outside code blocks
    text = re.sub(r'<!--[\s\S]*?-->', '', text)

    def replace_display_math(match):
        return stash(f'<div class="math-display">$$\n{match.group(1).strip()}\n$$</div>')

    text = re.sub(r'\$\$\s*\n?([\s\S]*?)\n?\s*\$\$', replace_display_math, text)

    # 2. Resolve Jekyll {{ 'assets/...' | relative_url }} expressions
    text = re.sub(
        r"\{\{\s*['\"]([^'\"]+)['\"]\s*\|\s*relative_url\s*\}\}",
        lambda m: f'{asset_prefix}{m.group(1).lstrip("/")}',
        text,
    )

    # 3. Resolve {% include figure.liquid ... %} and {% include figure.html ... %}
    def replace_figure(match):
        attrs = parse_liquid_attrs(match.group(1))
        path = attrs.get('path', '')
        if path and not path.startswith(('http://', 'https://', '/', '../')):
            src = f'{asset_prefix}{path}'
        else:
            src = path
        alt = html.escape(attrs.get('alt') or attrs.get('title') or attrs.get('caption') or '')
        title_attr = f' title="{html.escape(attrs["title"])}"' if attrs.get('title') else ''
        width_attr = f' width="{html.escape(attrs["width"])}"' if attrs.get('width') else ''
        cls = html.escape(attrs.get('class', 'img-fluid'))
        caption = attrs.get('caption', '')
        fig_parts = [f'<figure class="distill-figure"><img src="{html.escape(src)}" alt="{alt}" class="{cls}"{title_attr}{width_attr} loading="lazy">']
        if caption:
            fig_parts.append(f'<figcaption>{html.escape(caption)}</figcaption>')
        fig_parts.append('</figure>')
        return ''.join(fig_parts)

    text = re.sub(r'\{%\s*include\s+figure\.(?:liquid|html)\s+(.*?)\s*%\}', replace_figure, text, flags=re.DOTALL)

    # 4. Extract <d-cite> and <d-footnote>
    citations_order = []
    citations_map = {}

    def replace_cite(match):
        keys = [k.strip() for k in match.group(1).split(',') if k.strip()]
        nums = []
        tips = []
        for k in keys:
            if k not in citations_map:
                citations_order.append(k)
                citations_map[k] = len(citations_order)
            num = citations_map[k]
            nums.append(f'<a href="#ref-{html.escape(k)}">{num}</a>')
            entry = bib_entries.get(k)
            if entry:
                short = format_authors_short(entry.get('author_raw', ''))
                year = entry.get('year', '')
                title = entry.get('title', k)
                tips.append(f'[{num}] {short} ({year}). {title}')
            else:
                tips.append(f'[{num}] Missing bibliography entry: {k}')
        tip_html = '<br>'.join(html.escape(t) for t in tips)
        return stash(
            f'<span class="d-cite-wrap" tabindex="0">[{", ".join(nums)}]'
            f'<span class="d-popup" role="tooltip">{tip_html}</span></span>'
        )

    text = re.sub(r'<d-cite\s+key="([^"]+)"\s*>\s*</d-cite>', replace_cite, text)
    text = re.sub(r"<d-cite\s+key='([^']+)'\s*>\s*</d-cite>", replace_cite, text)

    footnotes = []

    def replace_footnote(match):
        fn_raw = match.group(1).strip()
        fn_num = len(footnotes) + 1
        fn_html = render_inline(fn_raw, placeholders)
        footnotes.append((fn_num, fn_html))
        return stash(
            f'<sup class="d-footnote-wrap" id="fnref-{fn_num}" tabindex="0">'
            f'<a href="#fn-{fn_num}">{fn_num}</a>'
            f'<span class="d-popup" role="tooltip">{fn_html}</span></sup>'
        )

    text = re.sub(r'<d-footnote>([\s\S]*?)</d-footnote>', replace_footnote, text)

    # 5. Block-level Markdown parsing
    lines = text.split('\n')
    out = []
    headings = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        # Stashed block alone on a line
        if re.fullmatch(r'@@BLOCK_\d+@@', stripped):
            out.append(stripped)
            i += 1
            continue

        # Raw HTML block passthrough (e.g. <div ...>, <figure>, <iframe ...>, <details>)
        if re.match(r'^<(?:div|figure|iframe|table|details|section|aside|script|style|hr|!--)\b', stripped, re.I):
            html_lines = [line]
            tag_m = re.match(r'^<([a-zA-Z0-9-]+)\b', stripped)
            tag = tag_m.group(1).lower() if tag_m else ''
            if tag and not stripped.endswith('/>') and f'</{tag}>' not in stripped.lower() and tag not in ('hr',):
                depth = len(re.findall(rf'<{tag}\b', line, re.I)) - len(re.findall(rf'</{tag}>', line, re.I))
                i += 1
                while i < n and depth > 0:
                    html_lines.append(lines[i])
                    depth += len(re.findall(rf'<{tag}\b', lines[i], re.I))
                    depth -= len(re.findall(rf'</{tag}>', lines[i], re.I))
                    i += 1
            else:
                i += 1
            out.append('\n'.join(html_lines))
            continue

        # Headings
        hm = re.match(r'^(#{1,6})\s+(.+?)\s*#*$', stripped)
        if hm:
            level = len(hm.group(1))
            raw_title = hm.group(2).strip()
            hid = slugify_heading(raw_title)
            headings.append({'level': level, 'text': raw_title, 'id': hid})
            out.append(f'<h{level} id="{hid}">{render_inline(raw_title, placeholders)}</h{level}>')
            i += 1
            continue

        # Horizontal rule
        if re.fullmatch(r'[-*_]{3,}', stripped):
            out.append('<hr>')
            i += 1
            continue

        # Blockquote
        if stripped.startswith('>'):
            bq_lines = []
            while i < n and lines[i].strip().startswith('>'):
                bq_lines.append(re.sub(r'^>\s?', '', lines[i].strip()))
                i += 1
            out.append(f'<blockquote><p>{render_inline(" ".join(bq_lines), placeholders)}</p></blockquote>')
            continue

        # Markdown pipe table
        if '|' in stripped and i + 1 < n and re.match(r'^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$', lines[i + 1].strip()):
            header_cells = [c.strip() for c in stripped.strip('|').split('|')]
            i += 2
            rows = []
            while i < n and '|' in lines[i].strip() and lines[i].strip():
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')])
                i += 1
            thead = ''.join(f'<th>{render_inline(c, placeholders)}</th>' for c in header_cells)
            tbody = ''.join(
                '<tr>' + ''.join(f'<td>{render_inline(c, placeholders)}</td>' for c in row) + '</tr>'
                for row in rows
            )
            out.append(f'<div class="table-wrap"><table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table></div>')
            continue

        # Unordered list
        if re.match(r'^[-*+]\s+', stripped):
            items = []
            while i < n and re.match(r'^[-*+]\s+', lines[i].strip()):
                items.append(re.sub(r'^[-*+]\s+', '', lines[i].strip()))
                i += 1
            out.append('<ul>' + ''.join(f'<li>{render_inline(it, placeholders)}</li>' for it in items) + '</ul>')
            continue

        # Ordered list
        if re.match(r'^\d+\.\s+', stripped):
            items = []
            while i < n and re.match(r'^\d+\.\s+', lines[i].strip()):
                items.append(re.sub(r'^\d+\.\s+', '', lines[i].strip()))
                i += 1
            out.append('<ol>' + ''.join(f'<li>{render_inline(it, placeholders)}</li>' for it in items) + '</ol>')
            continue

        # Paragraph
        para = []
        while i < n:
            cur = lines[i].strip()
            if not cur or re.fullmatch(r'@@BLOCK_\d+@@', cur) or re.match(r'^(#{1,6}\s|>|[-*+]\s|\d+\.\s|<div\b|<figure\b|<iframe\b)', cur, re.I):
                break
            para.append(cur)
            i += 1
        out.append(f'<p>{render_inline(" ".join(para), placeholders)}</p>')

    html_out = '\n'.join(out)
    # Restore placeholders (multiple passes for nested stashes)
    for _ in range(3):
        for token, val in placeholders.items():
            if token in html_out:
                html_out = html_out.replace(token, val)

    return html_out, citations_order, footnotes, headings, has_math


def render_inline(text, placeholders):
    """Render inline Markdown while preserving inline math and stashed tokens."""
    local = {}

    def stash_local(val):
        tok = f'@@INL_{len(local)}@@'
        local[tok] = val
        return tok

    # Preserve existing block/tag placeholders
    text = re.sub(r'@@BLOCK_\d+@@', lambda m: stash_local(m.group(0)), text)
    # Preserve inline code
    text = re.sub(r'`([^`]+)`', lambda m: stash_local(f'<code>{html.escape(m.group(1))}</code>'), text)
    # Preserve inline math $...$
    text = re.sub(r'(?<!\\)\$([^$\n]+?)(?<!\\)\$', lambda m: stash_local(f'\\({html.escape(m.group(1))}\\)'), text)
    # Preserve inline HTML tags like <code>, <em>, <strong>, <a>, <span>, <sub>, <sup>, <br>
    text = re.sub(r'</?(?:code|em|strong|a|span|sub|sup|br|img)\b[^>]*>', lambda m: stash_local(m.group(0)), text)

    text = html.escape(text)
    # Images ![alt](src)
    text = re.sub(
        r'!\[([^\]]*)\]\(([^)]+)\)',
        lambda m: f'<img src="{m.group(2)}" alt="{m.group(1)}" loading="lazy">',
        text,
    )
    # Links [label](url)
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', text)
    # Bold and italic
    text = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'\*([^*]+)\*', r'<em>\1</em>', text)

    for tok, val in local.items():
        text = text.replace(tok, val)
    return text


def render_toc_html(toc_entries, headings):
    if not toc_entries or not isinstance(toc_entries, list):
        return ''
    items = []
    for entry in toc_entries:
        if not isinstance(entry, dict) or not entry.get('name'):
            continue
        name = str(entry['name'])
        hid = slugify_heading(name)
        sub_html = ''
        subs = entry.get('subsections')
        if isinstance(subs, list) and subs:
            sub_items = []
            for sub in subs:
                if isinstance(sub, dict) and sub.get('name'):
                    sname = str(sub['name'])
                    shid = slugify_heading(sname)
                    sub_items.append(f'<li><a href="#{shid}">{html.escape(sname)}</a></li>')
            if sub_items:
                sub_html = '<ul>' + ''.join(sub_items) + '</ul>'
        items.append(f'<li><a href="#{hid}">{html.escape(name)}</a>{sub_html}</li>')
    if not items:
        return ''
    return (
        '<aside class="article-toc" aria-label="Table of contents">'
        '<div class="toc-title">Contents</div>'
        '<ul>' + ''.join(items) + '</ul>'
        '</aside>'
    )


def render_authors_html(authors):
    if not authors or not isinstance(authors, list):
        return 'By Jie-Jing Shao · A*STAR CFAR'
    parts = []
    affils = []
    for a in authors:
        if not isinstance(a, dict) or not a.get('name'):
            continue
        name = html.escape(str(a['name']))
        url = a.get('url')
        parts.append(f'<a href="{html.escape(str(url))}">{name}</a>' if url else name)
        aff = a.get('affiliations')
        if isinstance(aff, dict) and aff.get('name'):
            aff_name = str(aff['name'])
            if aff_name not in affils:
                affils.append(aff_name)
    author_str = ', '.join(parts) if parts else 'Anonymous'
    if affils:
        return f'By {author_str} · {html.escape("; ".join(affils))}'
    return f'By {author_str}'


def _split_author_name(name):
    name = str(name).strip()
    if ',' in name:
        last, first = [p.strip() for p in name.split(',', 1)]
        return first, last
    parts = name.split()
    if len(parts) <= 1:
        return '', name
    return ' '.join(parts[:-1]), parts[-1]


def build_citation_data(post, site_url=SITE_URL):
    meta = post['meta']
    raw_title = str(meta.get('title', post['slug'])).strip()
    date_str = str(meta.get('date', post['date'])).strip()
    year = date_str[:4] if len(date_str) >= 4 and date_str[:4].isdigit() else ''
    month = ''
    try:
        dt = datetime.strptime(date_str, '%Y-%m-%d')
        year = str(dt.year)
        month = dt.strftime('%b')
    except ValueError:
        pass

    authors_meta = meta.get('authors')
    author_names = []
    if isinstance(authors_meta, list):
        for a in authors_meta:
            if isinstance(a, dict) and a.get('name'):
                author_names.append(str(a['name']).strip())
    if not author_names:
        author_names = ['Jie-Jing Shao']

    # Optional `citation:` block: cite the accompanying arXiv paper instead of the post.
    citation_meta = meta.get('citation') if isinstance(meta.get('citation'), dict) else {}
    arxiv_id = str(citation_meta.get('arxiv', '')).strip()
    paper_authors = citation_meta.get('authors')
    if isinstance(paper_authors, list) and paper_authors:
        author_names = [str(a).strip() for a in paper_authors if str(a).strip()]
    raw_title = str(citation_meta.get('title', '')).strip() or raw_title
    year = str(citation_meta.get('year', '')).strip() or year

    bib_authors = []
    for name in author_names:
        first, last = _split_author_name(name)
        bib_authors.append(f'{last}, {first}' if first else last)
    bib_author_str = ' and '.join(bib_authors)

    if len(author_names) == 1:
        plain_authors = author_names[0]
    elif len(author_names) == 2:
        plain_authors = f'{author_names[0]} and {author_names[1]}'
    else:
        plain_authors = ', '.join(author_names[:-1]) + f', and {author_names[-1]}'

    custom_key = str(meta.get('citation_key', '')).strip()
    if custom_key:
        cite_key = custom_key
    else:
        _, first_surname = _split_author_name(author_names[0])
        surname_slug = re.sub(r'[^a-z0-9]+', '', first_surname.lower()) or 'author'
        slug_tokens = [t for t in re.split(r'[^a-z0-9]+', post['slug'].lower()) if t]
        topic = next((t for t in slug_tokens if t not in CITATION_KEY_STOPWORDS), slug_tokens[0] if slug_tokens else 'post')
        cite_key = f'{surname_slug}{year}{topic}'

    post_url = f'{site_url.rstrip("/")}/blog/posts/{post["slug"]}.html'
    if arxiv_id:
        arxiv_url = f'https://arxiv.org/abs/{arxiv_id}'
        primary_class = str(citation_meta.get('primary_class', '')).strip()
        class_line = f'  primaryClass  = {{{primary_class}}},\n' if primary_class else ''
        bibtex = (
            f'@misc{{{cite_key},\n'
            f'  author        = {{{bib_author_str}}},\n'
            f'  title         = {{{raw_title}}},\n'
            f'  year          = {{{year}}},\n'
            f'  eprint        = {{{arxiv_id}}},\n'
            f'  archivePrefix = {{arXiv}},\n'
            f'{class_line}'
            f'  url           = {{{arxiv_url}}}\n'
            f'}}'
        )
        return {
            'key': cite_key,
            'bibtex': bibtex,
            'plain': f'{plain_authors} ({year}). "{raw_title}." arXiv preprint arXiv:{arxiv_id}. {arxiv_url}',
            'url': arxiv_url,
            'lead': 'If you find this post useful, please cite the accompanying paper:',
        }
    month_line = f'  month        = {{{month}}},\n' if month else ''
    bibtex = (
        f'@misc{{{cite_key},\n'
        f'  author       = {{{bib_author_str}}},\n'
        f'  title        = {{{raw_title}}},\n'
        f'  year         = {{{year}}},\n'
        f'{month_line}'
        f'  howpublished = {{Blog post}},\n'
        f'  url          = {{{post_url}}}\n'
        f'}}'
    )
    date_paren = f'{month} {year}'.strip() if (month or year) else date_str
    plain_citation = f'{plain_authors} ({date_paren}). "{raw_title}." {post_url}'
    return {
        'key': cite_key,
        'bibtex': bibtex,
        'plain': plain_citation,
        'url': post_url,
        'lead': 'If you find this post useful, please cite it as:',
    }


def render_citation_html(post, site_url=SITE_URL):
    cite = build_citation_data(post, site_url=site_url)
    return (
        '<section class="article-appendix article-cite" id="citation">\n'
        '          <h2>Citation</h2>\n'
        f'          <p class="cite-lead">{html.escape(cite["lead"])}</p>\n'
        '          <div class="cite-box">\n'
        '            <div class="cite-box-head">\n'
        '              <span>BibTeX</span>\n'
        '              <button type="button" class="cite-copy-btn" data-copy-target="cite-bibtex" aria-label="Copy BibTeX citation">Copy</button>\n'
        '            </div>\n'
        f'            <pre class="cite-code"><code id="cite-bibtex">{html.escape(cite["bibtex"])}</code></pre>\n'
        '          </div>\n'
        '          <div class="cite-box cite-box-plain">\n'
        '            <div class="cite-box-head">\n'
        '              <span>Plain Text</span>\n'
        '              <button type="button" class="cite-copy-btn" data-copy-target="cite-plain" aria-label="Copy plain text citation">Copy</button>\n'
        '            </div>\n'
        f'            <p class="cite-plain-text" id="cite-plain">{html.escape(cite["plain"])}</p>\n'
        '          </div>\n'
        '        </section>'
    )


def render_post_page(post, body_html, citations_order, bib_entries, footnotes, headings, has_math):
    title = html.escape(str(post['meta'].get('title', post['slug'])))
    desc = html.escape(str(post['meta'].get('description', '')))
    date_str = str(post['meta'].get('date', post['date']))
    display_date = format_display_date(date_str)
    tags = post['tags']
    primary_tag = tags[0] if tags else 'Notes'
    read_min = post['read_minutes']
    byline_html = render_authors_html(post['meta'].get('authors'))
    toc_html = render_toc_html(post['meta'].get('toc'), headings)
    has_toc_cls = ' has-toc' if toc_html else ''

    citation_html = render_citation_html(post)

    # `lead_figure: true` puts the body's opening figure under the title in place of the
    # description (still used for the meta tag, index card and ICLR export).
    subtitle_html = f'<p class="article-sub">{desc}</p>'
    if str(post['meta'].get('lead_figure', '')).lower() == 'true':
        lead = re.match(r'\s*(?:<p>)?(<figure class="distill-figure">.*?</figure>)(?:</p>)?\s*', body_html, re.DOTALL)
        if lead:
            subtitle_html = lead.group(1)
            body_html = body_html[lead.end():]

    # `title_one_line: true` shrinks the title with the column so it stays on one line.
    fit_title_cls = ' fit-title' if str(post['meta'].get('title_one_line', '')).lower() == 'true' else ''

    footnotes_html = ''
    if footnotes:
        fn_items = ''.join(
            f'<li id="fn-{num}">{content} <a class="fn-back" href="#fnref-{num}" aria-label="Back to text">↩</a></li>'
            for num, content in footnotes
        )
        footnotes_html = f'<section class="article-appendix"><h2>Footnotes</h2><ol class="footnote-list">{fn_items}</ol></section>'

    refs_html = ''
    if citations_order:
        ref_items = []
        for k in citations_order:
            entry = bib_entries.get(k)
            if entry:
                ref_items.append(f'<li id="ref-{html.escape(k)}">{format_reference_html(entry)}</li>')
            else:
                ref_items.append(f'<li id="ref-{html.escape(k)}"><em>Missing BibTeX entry: {html.escape(k)}</em></li>')
        refs_html = f'<section class="article-appendix"><h2>References</h2><ol class="ref-list">{"".join(ref_items)}</ol></section>'

    mathjax_head = ''
    if has_math:
        mathjax_head = (
            '  <script>\n'
            '    window.MathJax = { tex: { inlineMath: [["\\\\(", "\\\\)"], ["$", "$"]], displayMath: [["$$", "$$"]] } };\n'
            '  </script>\n'
            '  <script defer src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>\n'
        )

    tag_pills = ''.join(
        f'<a class="tag" href="../../blog.html#tag={html.escape(t)}">{html.escape(t)}</a>'
        for t in tags
    ) or f'<a class="tag" href="../../blog.html#tag={html.escape(primary_tag)}">{html.escape(primary_tag)}</a>'

    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{desc}">
  <title>{title} · Jie-Jing Shao</title>
  <link rel="icon" href="../../img/favicon-clean-shaven.png">
  <link rel="stylesheet" href="../blog.css">
{mathjax_head}</head>
<body>
  <header class="blog-header">
    <nav class="blog-nav" aria-label="Primary navigation">
      <a class="blog-wordmark" href="../../index.html#home">Jie-Jing Shao</a>
      <div class="blog-nav-links">
        <a href="../../index.html#home">About</a>
        <a href="../../index.html#publications">Publications</a>
        <a href="../../blog.html" aria-current="page">Blog</a>
        <a href="../../photography.html">Photography</a>
      </div>
    </nav>
  </header>

  <main class="blog-main">
    <div class="article-layout{has_toc_cls}">
      {toc_html}
      <article class="article{fit_title_cls}">
        <a class="article-back" href="../../blog.html">← All posts</a>
        <div class="post-meta">
          {tag_pills}
          <time class="sep" datetime="{html.escape(date_str)}">{html.escape(display_date)}</time>
          <span class="sep">{read_min} min read</span>
        </div>
        <h1>{title}</h1>
        {subtitle_html}
        <div class="article-byline">{byline_html}</div>

        <div class="article-body">
{body_html}
        </div>
        {citation_html}
        {footnotes_html}
        {refs_html}

        <div class="article-foot"><a href="../../blog.html">← Back to all posts</a></div>
      </article>
    </div>
  </main>

  <footer class="blog-footer">© Jie-Jing Shao <span lang="zh">邵杰晶</span> · <a href="../../index.html#home">Back to academic homepage</a></footer>
  <script>
    document.querySelectorAll('.cite-copy-btn').forEach(function (btn) {{
      btn.addEventListener('click', function () {{
        var target = document.getElementById(btn.getAttribute('data-copy-target'));
        if (!target) return;
        var text = target.textContent || '';
        function markCopied() {{
          btn.textContent = 'Copied';
          btn.classList.add('is-copied');
          clearTimeout(btn._copyTimer);
          btn._copyTimer = setTimeout(function () {{
            btn.textContent = 'Copy';
            btn.classList.remove('is-copied');
          }}, 1800);
        }}
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(text).then(markCopied).catch(function () {{
            fallbackCopy(text, markCopied);
          }});
        }} else {{
          fallbackCopy(text, markCopied);
        }}
      }});
    }});
    function fallbackCopy(text, done) {{
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try {{ document.execCommand('copy'); done(); }} catch (e) {{}}
      document.body.removeChild(ta);
    }}
  </script>
</body>
</html>
'''


def load_post(path, blog_dir):
    m = POST_FILENAME_RE.match(path.name)
    if not m:
        return None
    file_date, slug = m.group(1), m.group(2)
    raw = path.read_text(encoding='utf-8')
    fm_text, body_md = split_frontmatter(raw)
    meta = parse_frontmatter(fm_text)
    tags = meta.get('tags') or ['Notes']
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(',') if t.strip()]
    bib_name = meta.get('bibliography', '')
    bib_entries = {}
    if bib_name:
        bib_path = blog_dir / 'assets' / 'bibliography' / str(bib_name)
        if bib_path.exists():
            bib_entries = parse_bibtex(bib_path.read_text(encoding='utf-8'))
    return {
        'path': path,
        'date': str(meta.get('date', file_date)),
        'file_date': file_date,
        'slug': slug,
        'prefix': f'{file_date}-{slug}',
        'meta': meta,
        'fm_text': fm_text,
        'body_md': body_md,
        'tags': tags,
        'bib_entries': bib_entries,
        'read_minutes': estimate_read_minutes(body_md),
    }


def build_blog(blog_dir=DEFAULT_BLOG_DIR, index_html=DEFAULT_INDEX_HTML):
    posts_src = blog_dir / '_posts'
    posts_out = blog_dir / 'posts'
    posts_out.mkdir(parents=True, exist_ok=True)

    posts = []
    if posts_src.exists():
        for path in sorted(posts_src.glob('*.md')):
            post = load_post(path, blog_dir)
            if post:
                posts.append(post)

    posts.sort(key=lambda p: (p['date'], p['slug']), reverse=True)

    for post in posts:
        body_html, cites, fns, headings, has_math = render_markdown_body(
            post['body_md'], post['bib_entries'], asset_prefix='../'
        )
        page_html = render_post_page(post, body_html, cites, post['bib_entries'], fns, headings, has_math)
        (posts_out / f"{post['slug']}.html").write_text(page_html, encoding='utf-8')

    if index_html and index_html.exists():
        update_blog_index(index_html, posts)

    return posts


def render_post_card_html(post):
    href = f"blog/posts/{post['slug']}.html"
    title = html.escape(str(post['meta'].get('title', post['slug'])))
    # Optional `summary` is a shorter blurb for the index card only; the post page keeps `description`.
    desc = html.escape(str(post['meta'].get('summary') or post['meta'].get('description', '')))
    date_str = str(post['date'])
    display_date = format_display_date(date_str)
    tags = post['tags']
    tags_attr = html.escape(', '.join(tags))
    tag_links = ''.join(f'<a class="tag" href="{href}">{html.escape(t)}</a>' for t in tags)
    thumb = post['meta'].get('thumbnail', '')
    if thumb:
        thumb_src = f"blog/{str(thumb).lstrip('/')}" if str(thumb).startswith('assets/') else str(thumb)
        thumb_html = f'\n        <a class="post-thumb" href="{href}"><img src="{html.escape(thumb_src)}" alt="{title}" loading="lazy"></a>'
        card_cls = 'post-card'
    else:
        thumb_html = ''
        card_cls = 'post-card no-thumb'
    return (
        f'      <li class="{card_cls}" data-tags="{tags_attr}">\n'
        f'        <div>\n'
        f'          <div class="post-meta">\n'
        f'            {tag_links}\n'
        f'            <time class="sep" datetime="{html.escape(date_str)}">{html.escape(display_date)}</time>\n'
        f'            <span class="sep">{post["read_minutes"]} min read</span>\n'
        f'          </div>\n'
        f'          <h2><a href="{href}">{title}</a></h2>\n'
        f'          <p>{desc}</p>\n'
        f'        </div>{thumb_html}\n'
        f'      </li>'
    )


def update_blog_index(index_html, posts):
    content = index_html.read_text(encoding='utf-8')
    cards = '\n'.join(render_post_card_html(p) for p in posts)
    pattern = re.compile(r'(<!-- BLOG-POSTS:START -->)[\s\S]*?(<!-- BLOG-POSTS:END -->)')
    if pattern.search(content):
        updated = pattern.sub(rf'\1\n{cards}\n      \2', content)
    else:
        updated = re.sub(
            r'(<ul class="post-list" id="post-list">)[\s\S]*?(</ul>)',
            rf'\1\n      <!-- BLOG-POSTS:START -->\n{cards}\n      <!-- BLOG-POSTS:END -->\n    \2',
            content,
            count=1,
        )
    index_html.write_text(updated, encoding='utf-8')


def validate_post(post, blog_dir, anonymize=False):
    """Validate a post against ICLR 2027 Blogpost Track rules. Returns (errors, warnings)."""
    errors, warnings = [], []
    meta = post['meta']
    body = post['body_md']

    if meta.get('layout') != 'distill':
        errors.append("Frontmatter must set `layout: distill`.")
    if not meta.get('title'):
        errors.append("Frontmatter must include a non-empty `title`.")
    desc = str(meta.get('description', ''))
    if not desc:
        errors.append("Frontmatter must include a non-empty `description` (abstract).")
    else:
        if '$' in desc or '\\(' in desc or '\\[' in desc:
            errors.append("Frontmatter `description` must not contain math/LaTeX.")
        if re.search(r'https?://|\[[^\]]+\]\([^)]+\)|<a\b', desc):
            errors.append("Frontmatter `description` must not contain hyperlinks.")
    if meta.get('future') is not True:
        warnings.append("ICLR 2027 template recommends `future: true` in frontmatter.")
    if meta.get('htmlwidgets') is not True:
        warnings.append("ICLR 2027 template recommends `htmlwidgets: true` in frontmatter.")

    # Check bibliography & citations
    cite_keys = []
    for m in re.finditer(r'<d-cite\s+key=["\']([^"\']+)["\']\s*>\s*</d-cite>', body):
        cite_keys.extend(k.strip() for k in m.group(1).split(',') if k.strip())
    bib_name = meta.get('bibliography', '')
    if cite_keys and not bib_name:
        errors.append("Post uses `<d-cite>` but frontmatter has no `bibliography:` field.")
    if bib_name:
        bib_path = blog_dir / 'assets' / 'bibliography' / str(bib_name)
        if not bib_path.exists():
            errors.append(f"Bibliography file not found: {bib_path.relative_to(blog_dir)}")
        else:
            missing = [k for k in dict.fromkeys(cite_keys) if k not in post['bib_entries']]
            if missing:
                errors.append(f"Missing BibTeX keys in {bib_name}: {', '.join(missing)}")

    # Check figure paths
    for m in re.finditer(r'\{%\s*include\s+figure\.(?:liquid|html)\s+(.*?)\s*%\}', body, flags=re.DOTALL):
        attrs = parse_liquid_attrs(m.group(1))
        path = attrs.get('path', '')
        if path.startswith(('http://', 'https://')):
            errors.append(f"Externally hosted figure URL not allowed: {path}")
        elif path:
            full = blog_dir / path
            if not full.exists():
                errors.append(f"Referenced figure not found: {path}")

    # Warn on raw markdown images
    for m in re.finditer(r'!\[[^\]]*\]\(([^)]+)\)', body):
        warnings.append(f"Raw Markdown image `{m.group(1)}` found; ICLR 2027 recommends `{{% include figure.liquid ... %}}`.")

    # Check HTML widgets referenced via relative_url
    for m in re.finditer(r"\{\{\s*['\"](assets/html/[^'\"]+)['\"]\s*\|\s*relative_url\s*\}\}", body):
        full = blog_dir / m.group(1)
        if not full.exists():
            errors.append(f"Referenced HTML widget not found: {m.group(1)}")

    # Check TOC matches headings
    body_headings = {
        slugify_heading(m.group(2).strip())
        for m in re.finditer(r'^(#{1,6})\s+(.+?)\s*#*$', body, flags=re.MULTILINE)
    }
    toc = meta.get('toc')
    if isinstance(toc, list):
        for item in toc:
            if isinstance(item, dict) and item.get('name'):
                if slugify_heading(str(item['name'])) not in body_headings:
                    warnings.append(f"TOC section `{item['name']}` does not match any Markdown heading.")
                for sub in item.get('subsections') or []:
                    if isinstance(sub, dict) and sub.get('name'):
                        if slugify_heading(str(sub['name'])) not in body_headings:
                            warnings.append(f"TOC subsection `{sub['name']}` does not match any Markdown heading.")

    if anonymize and re.search(r'\.\./\.\./index\.html', body):
        warnings.append("Body contains a relative link to `../../index.html`; remove personal homepage links before anonymous submission.")

    return errors, warnings


def rewrite_authors_for_anonymity(fm_text):
    """Replace the authors block with Anonymous and comment out the real authors and citation."""
    lines = fm_text.splitlines()
    out = []
    i = 0
    while i < len(lines):
        if re.match(r'^(authors|citation)\s*:', lines[i]):
            if lines[i].startswith('authors'):
                out.append('authors:')
                out.append('  - name: Anonymous')
            else:
                out.append(f'# {lines[i]}')
            i += 1
            while i < len(lines) and (lines[i].startswith(' ') or lines[i].startswith('\t') or not lines[i].strip()):
                if lines[i].strip():
                    out.append(f'# {lines[i]}')
                i += 1
        else:
            out.append(lines[i])
            i += 1
    return '\n'.join(out)


def export_iclr_post(slug, out_dir, blog_dir=DEFAULT_BLOG_DIR, target_date=ICLR_DEFAULT_DATE, anonymize=True):
    """Export a blog post into the exact iclr-blogposts/2027 repository layout."""
    posts_src = blog_dir / '_posts'
    matches = [p for p in sorted(posts_src.glob('*.md')) if POST_FILENAME_RE.match(p.name) and POST_FILENAME_RE.match(p.name).group(2) == slug]
    if not matches:
        raise FileNotFoundError(f'No post found for slug "{slug}" in {posts_src}')
    post = load_post(matches[-1], blog_dir)
    old_prefix = post['prefix']
    new_prefix = f'{target_date}-{slug}'

    errors, warnings = validate_post(post, blog_dir, anonymize=anonymize)

    out_path = Path(out_dir)
    (out_path / '_posts').mkdir(parents=True, exist_ok=True)

    fm_text = post['fm_text']
    # Rewrite date and bibliography filename in frontmatter
    fm_text = re.sub(r'^(date\s*:\s*).*$', rf'\g<1>{target_date}', fm_text, flags=re.MULTILINE)
    if post['meta'].get('bibliography'):
        fm_text = re.sub(
            r'^(bibliography\s*:\s*).*$',
            rf'\g<1>{new_prefix}.bib',
            fm_text,
            flags=re.MULTILINE,
        )
    if anonymize:
        fm_text = rewrite_authors_for_anonymity(fm_text)

    body_md = post['body_md'].replace(f'assets/img/{old_prefix}/', f'assets/img/{new_prefix}/')
    body_md = body_md.replace(f'assets/html/{old_prefix}/', f'assets/html/{new_prefix}/')

    dest_md = out_path / '_posts' / f'{new_prefix}.md'
    dest_md.write_text(f'---\n{fm_text}\n---\n\n{body_md}', encoding='utf-8')
    exported = [dest_md]

    # Copy bibliography
    bib_name = post['meta'].get('bibliography')
    if bib_name:
        src_bib = blog_dir / 'assets' / 'bibliography' / str(bib_name)
        if src_bib.exists():
            dest_bib_dir = out_path / 'assets' / 'bibliography'
            dest_bib_dir.mkdir(parents=True, exist_ok=True)
            dest_bib = dest_bib_dir / f'{new_prefix}.bib'
            shutil.copy2(src_bib, dest_bib)
            exported.append(dest_bib)

    # Copy static images and interactive HTML figures
    for kind in ('img', 'html'):
        src_assets = blog_dir / 'assets' / kind / old_prefix
        if src_assets.exists() and any(src_assets.iterdir()):
            dest_assets = out_path / 'assets' / kind / new_prefix
            if dest_assets.exists():
                shutil.rmtree(dest_assets)
            shutil.copytree(src_assets, dest_assets)
            exported.append(dest_assets)

    return exported, errors, warnings


def scaffold_new_post(slug, title=None, date_str=None, blog_dir=DEFAULT_BLOG_DIR):
    date_str = date_str or datetime.now().strftime('%Y-%m-%d')
    title = title or slug.replace('-', ' ').title()
    prefix = f'{date_str}-{slug}'

    md_path = blog_dir / '_posts' / f'{prefix}.md'
    bib_path = blog_dir / 'assets' / 'bibliography' / f'{prefix}.bib'
    img_dir = blog_dir / 'assets' / 'img' / prefix
    html_dir = blog_dir / 'assets' / 'html' / prefix

    if md_path.exists():
        raise FileExistsError(f'Post already exists: {md_path}')

    md_path.parent.mkdir(parents=True, exist_ok=True)
    bib_path.parent.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)
    html_dir.mkdir(parents=True, exist_ok=True)

    md_path.write_text(
        f'''---
layout: distill
title: "{title}"
description: "Short plain-text abstract without math or hyperlinks."
date: {date_str}
future: true
htmlwidgets: true
tags:
  - Research

authors:
  - name: Jie-Jing Shao
    url: "https://sh-jj.github.io/"
    affiliations:
      name: A*STAR CFAR

bibliography: {prefix}.bib

toc:
  - name: Introduction
  - name: Method
---

## Introduction

Start writing your post here. Cite references with `<d-cite key="example2027"></d-cite>` and add hoverable notes with `<d-footnote>Your note.</d-footnote>`.

## Method

Embed static images from `assets/img/{prefix}/` using:

```liquid
{{% include figure.liquid path="assets/img/{prefix}/figure.png" class="img-fluid rounded z-depth-1" caption="Caption here." %}}
```
''',
        encoding='utf-8',
    )

    bib_path.write_text(
        '''@article{example2027,
  author  = {Author, First},
  title   = {Example Reference},
  journal = {ICLR},
  year    = {2027}
}
''',
        encoding='utf-8',
    )
    return md_path, bib_path, img_dir, html_dir


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--new', metavar='SLUG', help='Scaffold a new ICLR-compatible blog post')
    parser.add_argument('--title', help='Title for --new post')
    parser.add_argument('--date', help='Date YYYY-MM-DD (for --new or --export-iclr)')
    parser.add_argument('--check', nargs='?', const='__all__', metavar='SLUG', help='Validate post(s) against ICLR 2027 rules')
    parser.add_argument('--export-iclr', metavar='SLUG', help='Export post into exact iclr-blogposts/2027 directory layout')
    parser.add_argument('--out', metavar='DIR', help='Output directory for --export-iclr (e.g. path to cloned iclr-blogposts/2027 repo)')
    parser.add_argument('--camera-ready', action='store_true', help='Keep real authors instead of anonymizing during --export-iclr')
    args = parser.parse_args(argv)

    if args.new:
        md_path, bib_path, img_dir, html_dir = scaffold_new_post(args.new, title=args.title, date_str=args.date)
        print(f'Created:\n  {md_path.relative_to(ROOT)}\n  {bib_path.relative_to(ROOT)}\n  {img_dir.relative_to(ROOT)}/\n  {html_dir.relative_to(ROOT)}/')
        return 0

    if args.export_iclr:
        out_dir = args.out or str(ROOT / 'blog' / 'iclr-export' / args.export_iclr)
        target_date = args.date or ICLR_DEFAULT_DATE
        anonymize = not args.camera_ready
        exported, errors, warnings = export_iclr_post(
            args.export_iclr, out_dir, target_date=target_date, anonymize=anonymize
        )
        print(f'Exported ICLR 2027 bundle to {out_dir} (anonymized={anonymize}):')
        for p in exported:
            print(f'  - {p}')
        for w in warnings:
            print(f'  [WARN] {w}')
        for e in errors:
            print(f'  [ERROR] {e}')
        return 1 if errors else 0

    if args.check:
        posts_src = DEFAULT_BLOG_DIR / '_posts'
        targets = [load_post(p, DEFAULT_BLOG_DIR) for p in sorted(posts_src.glob('*.md'))]
        targets = [p for p in targets if p and (args.check == '__all__' or p['slug'] == args.check)]
        if not targets:
            print('No matching posts found.', file=sys.stderr)
            return 1
        failed = False
        for post in targets:
            errors, warnings = validate_post(post, DEFAULT_BLOG_DIR)
            status = 'FAIL' if errors else 'OK'
            print(f'[{status}] {post["path"].relative_to(ROOT)}')
            for w in warnings:
                print(f'  [WARN] {w}')
            for e in errors:
                print(f'  [ERROR] {e}')
                failed = True
        return 1 if failed else 0

    posts = build_blog()
    print(f'Built {len(posts)} blog post(s) and updated blog.html.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
