"""Regression coverage for ICLR 2027 Distill blog build, validation, and export."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('blog_builder', Path(__file__).resolve().parents[1] / 'scripts/build_blog.py')
blog_builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(blog_builder)


class BlogBuildTests(unittest.TestCase):
    def test_build_validate_and_export_iclr(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            blog_dir = base / 'blog'
            index_html = base / 'blog.html'
            index_html.write_text(
                '<ul class="post-list" id="post-list">\n'
                '<!-- BLOG-POSTS:START -->\n<!-- BLOG-POSTS:END -->\n</ul>\n',
                encoding='utf-8',
            )

            # Scaffold a new post
            md_path, bib_path, img_dir, html_dir = blog_builder.scaffold_new_post(
                'agent-eval', title='Evaluating LLM Agents', date_str='2026-12-02', blog_dir=blog_dir
            )
            (img_dir / 'plot.png').write_bytes(b'PNG')
            (html_dir / 'widget.html').write_text('<div>demo</div>', encoding='utf-8')
            md_path.write_text(
                '''---
layout: distill
title: "Evaluating LLM Agents"
description: "A plain-text abstract describing evaluation pitfalls."
date: 2026-12-02
future: true
htmlwidgets: true
tags:
  - Agents
  - Evaluation

authors:
  - name: Jie-Jing Shao
    url: "https://sh-jj.github.io/"
    affiliations:
      name: A*STAR CFAR

bibliography: 2026-12-02-agent-eval.bib

toc:
  - name: Introduction
  - name: Results
---

## Introduction

Agents need reliable benchmarks <d-cite key="example2027"></d-cite><d-footnote>See appendix.</d-footnote>.

$$x^2 + y^2 = z^2$$

## Results

{% include figure.liquid path="assets/img/2026-12-02-agent-eval/plot.png" caption="Main plot" %}
<iframe src="{{ 'assets/html/2026-12-02-agent-eval/widget.html' | relative_url }}"></iframe>
''',
                encoding='utf-8',
            )

            # Build personal site HTML
            posts = blog_builder.build_blog(blog_dir=blog_dir, index_html=index_html)
            self.assertEqual(len(posts), 1)
            built_html = (blog_dir / 'posts' / 'agent-eval.html').read_text(encoding='utf-8')
            self.assertIn('Evaluating LLM Agents', built_html)
            self.assertIn('MathJax', built_html)
            self.assertIn('href="#ref-example2027"', built_html)
            self.assertIn('id="fn-1"', built_html)
            self.assertIn('id="citation"', built_html)
            self.assertIn('@misc{shao2026agent,', built_html)
            self.assertIn('data-copy-target="cite-bibtex"', built_html)
            self.assertIn('../assets/img/2026-12-02-agent-eval/plot.png', built_html)
            self.assertIn('../assets/html/2026-12-02-agent-eval/widget.html', built_html)
            self.assertIn('blog/posts/agent-eval.html', index_html.read_text(encoding='utf-8'))

            # Validate passes cleanly
            errors, warnings = blog_builder.validate_post(posts[0], blog_dir)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

            # Export anonymized ICLR 2027 bundle
            iclr_out = base / 'iclr-2027'
            exported, exp_errors, _ = blog_builder.export_iclr_post(
                'agent-eval', iclr_out, blog_dir=blog_dir, target_date='2027-04-30', anonymize=True
            )
            self.assertEqual(exp_errors, [])
            exported_md = (iclr_out / '_posts' / '2027-04-30-agent-eval.md').read_text(encoding='utf-8')
            self.assertIn('date: 2027-04-30', exported_md)
            self.assertIn('bibliography: 2027-04-30-agent-eval.bib', exported_md)
            self.assertIn('  - name: Anonymous', exported_md)
            self.assertIn('#   - name: Jie-Jing Shao', exported_md)
            self.assertIn('assets/img/2027-04-30-agent-eval/plot.png', exported_md)
            self.assertIn('assets/html/2027-04-30-agent-eval/widget.html', exported_md)
            self.assertTrue((iclr_out / 'assets' / 'bibliography' / '2027-04-30-agent-eval.bib').exists())
            self.assertTrue((iclr_out / 'assets' / 'img' / '2027-04-30-agent-eval' / 'plot.png').exists())
            self.assertTrue((iclr_out / 'assets' / 'html' / '2027-04-30-agent-eval' / 'widget.html').exists())

    def test_index_card_prefers_summary_over_description(self):
        post = {
            'slug': 'demo', 'date': '2026-12-02', 'tags': ['Notes'], 'read_minutes': 3,
            'meta': {'title': 'Demo', 'description': 'Long abstract for the post page.'},
        }
        self.assertIn('<p>Long abstract for the post page.</p>', blog_builder.render_post_card_html(post))
        post['meta']['summary'] = 'Short card blurb.'
        card = blog_builder.render_post_card_html(post)
        self.assertIn('<p>Short card blurb.</p>', card)
        self.assertNotIn('Long abstract', card)

    def test_lead_figure_replaces_subtitle(self):
        post = {
            'slug': 'demo', 'date': '2026-12-02', 'tags': ['Notes'], 'read_minutes': 3,
            'meta': {'title': 'Demo', 'description': 'Long abstract.', 'lead_figure': 'true'},
        }
        body = '<figure class="distill-figure"><img src="a.svg" alt=""></figure>\n<h2>Intro</h2>'
        page = blog_builder.render_post_page(post, body, [], {}, [], [], False)
        self.assertNotIn('class="article-sub"', page)
        self.assertEqual(page.count('a.svg'), 1)
        self.assertLess(page.index('a.svg'), page.index('class="article-byline"'))

    def test_citation_block_cites_the_arxiv_paper(self):
        fm = (
            'title: "Demo Paper"\n'
            'date: 2026-12-02\n'
            'citation_key: shao2026demo\n'
            'citation:\n'
            '  arxiv: "2612.00001"\n'
            '  primary_class: cs.AI\n'
            '  authors:\n'
            '    - Jie-Jing Shao\n'
            '    - Ada Lovelace\n'
            'authors:\n'
            '  - name: Jie-Jing Shao\n'
            'tags:\n'
            '  - Notes'
        )
        post = {'slug': 'demo', 'date': '2026-12-02', 'meta': blog_builder.parse_frontmatter(fm)}
        cite = blog_builder.build_citation_data(post)
        self.assertIn('@misc{shao2026demo,', cite['bibtex'])
        self.assertIn('{Shao, Jie-Jing and Lovelace, Ada}', cite['bibtex'])
        self.assertIn('eprint        = {2612.00001}', cite['bibtex'])
        self.assertIn('archivePrefix = {arXiv}', cite['bibtex'])
        self.assertIn('primaryClass  = {cs.AI}', cite['bibtex'])
        self.assertIn('url           = {https://arxiv.org/abs/2612.00001}', cite['bibtex'])
        self.assertNotIn('Blog post', cite['bibtex'])
        self.assertEqual(
            cite['plain'],
            'Jie-Jing Shao and Ada Lovelace (2026). "Demo Paper." '
            'arXiv preprint arXiv:2612.00001. https://arxiv.org/abs/2612.00001',
        )
        self.assertIn('cite the accompanying paper', blog_builder.render_citation_html(post))
        anonymized = blog_builder.rewrite_authors_for_anonymity(fm)
        self.assertIn('  - name: Anonymous', anonymized)
        self.assertIn('#   arxiv: "2612.00001"', anonymized)
        self.assertNotIn('\n    - Ada Lovelace', anonymized)
        self.assertIn('\ntags:\n  - Notes', anonymized)

    def test_validation_catches_iclr_violations(self):
        with tempfile.TemporaryDirectory() as tmp:
            blog_dir = Path(tmp) / 'blog'
            (blog_dir / '_posts').mkdir(parents=True)
            bad = blog_dir / '_posts' / '2026-12-02-bad.md'
            bad.write_text(
                '''---
layout: post
title: "Bad Post"
description: "Has math $x$ and https://example.com"
date: 2026-12-02
---

Text with <d-cite key="missing"></d-cite>.
''',
                encoding='utf-8',
            )
            post = blog_builder.load_post(bad, blog_dir)
            errors, _ = blog_builder.validate_post(post, blog_dir)
            self.assertTrue(any('layout: distill' in e for e in errors))
            self.assertTrue(any('math/LaTeX' in e for e in errors))
            self.assertTrue(any('hyperlinks' in e for e in errors))
            self.assertTrue(any('bibliography' in e for e in errors))

    def test_citation_popup_keeps_organization_names(self):
        short = blog_builder.format_authors_short
        self.assertEqual(short('{Hugging Face}'), 'Hugging Face')
        self.assertEqual(
            short('{Cybersecurity and Infrastructure Security Agency} and {National Security Agency}'),
            'Cybersecurity and Infrastructure Security Agency & National Security Agency',
        )
        self.assertEqual(short('Yao, Shunyu and Zhao, Jeffrey and Yu, Dian'), 'Yao et al.')
        self.assertEqual(short('Shunyu Yao'), 'Yao')


if __name__ == '__main__':
    unittest.main()
