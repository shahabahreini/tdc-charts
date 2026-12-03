"""MkDocs hook: structured data (JSON-LD) and AI-crawler files for the TDC docs site.

- Every page gets a canonical URL and a description (front-matter ``description``
  or the site description), used by ``overrides/main.html`` for Open Graph/Twitter.
- The FAQ page gets ``FAQPage`` JSON-LD generated from its own ``##`` questions,
  so the visible answers and the structured data can never drift apart.
- ``llms.txt`` from the repository root is published at the site root.
"""

from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

_TAG = re.compile(r"<[^>]+>")
_PERMALINK = re.compile(r'<a class="headerlink"[^>]*>.*?</a>', re.S)
_H2_SPLIT = re.compile(r"<h2[^>]*>(.*?)</h2>(.*?)(?=<h2|\Z)", re.S)


def _text(fragment: str) -> str:
    fragment = _PERMALINK.sub("", fragment)
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", fragment))).strip()


def on_page_content(content: str, page, config, files):  # noqa: ANN001
    if page.file.src_uri == "faq.md":
        entities = []
        for question_html, answer_html in _H2_SPLIT.findall(content):
            question = _text(question_html)
            answer = _text(answer_html)
            if question.endswith("?") and answer:
                entities.append(
                    {
                        "@type": "Question",
                        "name": question,
                        "acceptedAnswer": {"@type": "Answer", "text": answer},
                    }
                )
        if entities:
            page.meta["jsonld_faq"] = json.dumps(
                {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": entities},
                ensure_ascii=False,
            )
    return content


def on_post_build(config):  # noqa: ANN001
    root = Path(config["config_file_path"]).parent
    llms = root / "llms.txt"
    if llms.exists():
        shutil.copyfile(llms, Path(config["site_dir"]) / "llms.txt")
