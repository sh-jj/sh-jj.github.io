# Blog Authoring & ICLR 2027 Blogpost Track Export

All blog posts are authored in the exact **ICLR 2027 Blogpost Track** (`layout: distill`, `al-folio`) file format so that any post can be published both on this personal website and submitted directly to `iclr-blogposts/2027` with a single command.

## Directory Structure

```text
blog/
├── _posts/
│   └── YYYY-MM-DD-<slug>.md              # Distill Markdown source (YAML frontmatter)
├── assets/
│   ├── bibliography/
│   │   └── YYYY-MM-DD-<slug>.bib         # BibTeX references for <d-cite>
│   ├── img/
│   │   └── YYYY-MM-DD-<slug>/            # Static images for {% include figure.liquid ... %}
│   └── html/
│       └── YYYY-MM-DD-<slug>/            # Interactive HTML widgets for <iframe>
├── posts/
│   └── <slug>.html                       # Generated static HTML (do not edit by hand)
└── blog.css                              # Site + Distill styling
```

## Common Commands

### 1. Create a new post
```bash
python3 scripts/build_blog.py --new my-topic --title "My Research Post"
```
This scaffolds `blog/_posts/YYYY-MM-DD-my-topic.md`, its `.bib` file, and its `assets/img/` and `assets/html/` directories.

### 2. Build for the personal website
```bash
python3 scripts/build_blog.py
```
Compiles all `blog/_posts/*.md` into `blog/posts/<slug>.html` (with MathJax, TOC, hoverable `<d-cite>` citations, `<d-footnote>` footnotes, and figures) and updates `blog.html`.

The card on `blog.html` shows the post's `description`. If the description is long, add an optional `summary:` line to the front matter; the card then shows the summary and the post page keeps the full description.

The Citation box at the end of a post cites the post itself. When the post has an accompanying arXiv paper, add a `citation:` block to the front matter and the box cites the paper instead (the BibTeX key still comes from `citation_key`):
```yaml
citation:
  arxiv: "2612.19882"
  primary_class: cs.AI
  authors:
    - First Author
    - Second Author
```
The anonymized ICLR export comments this block out.

### 3. Validate against ICLR 2027 submission rules
```bash
python3 scripts/build_blog.py --check
# or check a single post:
python3 scripts/build_blog.py --check my-topic
```
Checks `layout: distill`, plain-text `description` (no LaTeX or hyperlinks), BibTeX key coverage, local figure/widget paths, and TOC heading alignment.

### 4. Export directly to `iclr-blogposts/2027`
For **double-blind peer review** (default: sets `date: 2027-04-30`, rewrites asset paths, and anonymizes `authors:` to `Anonymous`):
```bash
python3 scripts/build_blog.py --export-iclr my-topic --out /path/to/iclr-blogposts-2027
```

For the **camera-ready** merge (keeps real authors and affiliations):
```bash
python3 scripts/build_blog.py --export-iclr my-topic --out /path/to/iclr-blogposts-2027 --camera-ready
```
