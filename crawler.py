from __future__ import annotations

import concurrent.futures
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional
from urllib.parse import urlparse

from analyzer import LPMetrics, analyze


CATEGORY_DEFS = {
    "features": {
        "label": "製品特徴",
        "path_patterns": [
            r"/features?", r"/product", r"/services?", r"/solution",
            r"/tokucho", r"/特徴", r"/機能", r"/playground", r"/gallery",
            r"/demo", r"/components?", r"/capabilities", r"/platform",
        ],
        "subdomain_keywords": ["product", "platform", "playground", "gallery"],
        "max_pages": 5,
    },
    "cases": {
        "label": "導入事例",
        "path_patterns": [
            r"/case[-_]?stud", r"/cases?", r"/works?", r"/jirei", r"/事例",
            r"/customers?", r"/users?", r"/voices?", r"/koe", r"/story",
            r"/showcase", r"/testimonial",
        ],
        "subdomain_keywords": ["case", "cases", "customers", "stories"],
        "max_pages": 20,
    },
    "pricing": {
        "label": "料金",
        "path_patterns": [
            r"/pricing", r"/plans?", r"/price", r"/料金", r"/ryokin",
            r"/subscription",
        ],
        "subdomain_keywords": [],
        "max_pages": 5,
    },
    "content": {
        "label": "ブログ/お知らせ/FAQ",
        "path_patterns": [
            r"/blog", r"/news", r"/faq", r"/column", r"/article",
            r"/お知らせ", r"/oshirase", r"/topics?", r"/posts?", r"/press",
            r"/help", r"/support", r"/q[-_]?and[-_]?a", r"/docs?",
            r"/documentation", r"/guides?", r"/tutorials?", r"/resources?",
            r"/learn", r"/academy",
        ],
        "subdomain_keywords": [
            "blog", "news", "docs", "documentation", "help",
            "support", "faq", "knowledge", "learn", "academy",
            "community", "resources",
        ],
        "max_pages": 20,
    },
}


@dataclass
class CategoryPages:
    category_key: str
    label: str
    pages: List[LPMetrics] = field(default_factory=list)

    @property
    def total_text_length(self) -> int:
        return sum(p.text_length for p in self.pages)


@dataclass
class SiteEvaluation:
    base_url: str
    home_metrics: LPMetrics
    categories: Dict[str, CategoryPages] = field(default_factory=dict)
    extra_pages: List[LPMetrics] = field(default_factory=list)
    unclassified_input_urls: List[str] = field(default_factory=list)

    @property
    def total_pages(self) -> int:
        n = 1 if self.home_metrics.fetched_ok else 0
        n += sum(len(c.pages) for c in self.categories.values())
        n += len(self.extra_pages)
        return n

    def get_category(self, key: str) -> Optional[CategoryPages]:
        return self.categories.get(key)


def classify_url(url: str) -> Optional[str]:
    parsed = urlparse(url)
    path = parsed.path.lower()
    host = parsed.netloc.lower()
    host_parts = host.split(".")
    subdomain = host_parts[0] if len(host_parts) >= 3 else ""

    for key, cfg in CATEGORY_DEFS.items():
        for pat in cfg["path_patterns"]:
            if re.search(pat, path, re.IGNORECASE):
                return key
        for kw in cfg.get("subdomain_keywords", []):
            if not subdomain:
                continue
            if subdomain == kw or subdomain.startswith(kw + "-") or subdomain.endswith("-" + kw):
                return key
    return None


def build_site_from_urls(
    home_url: str,
    other_urls: List[str],
    max_workers: int = 6,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> SiteEvaluation:
    home_url = home_url.strip()
    other_urls = [u.strip() for u in other_urls if u.strip()]

    if progress_callback:
        progress_callback(f"🏠 LP分析中: {home_url}")
    home_metrics = analyze(home_url)

    if not home_metrics.fetched_ok and progress_callback:
        progress_callback(f"❌ LP取得失敗: {home_metrics.error}")

    grouped: Dict[str, List[str]] = {k: [] for k in CATEGORY_DEFS}
    unclassified: List[str] = []
    for u in other_urls:
        cat = classify_url(u)
        if cat:
            grouped[cat].append(u)
        else:
            unclassified.append(u)

    if progress_callback:
        counts = " / ".join(
            f"{CATEGORY_DEFS[k]['label']}:{len(v)}"
            for k, v in grouped.items()
        )
        suffix = f" / 未分類:{len(unclassified)}" if unclassified else ""
        progress_callback(f"📋 分類: {counts}{suffix}")

    all_urls = []
    for urls in grouped.values():
        all_urls.extend(urls)
    all_urls.extend(unclassified)

    metrics_map: Dict[str, LPMetrics] = {}
    if all_urls:
        if progress_callback:
            progress_callback(f"📥 {len(all_urls)}件のページを並列分析中...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
            for url, m in zip(all_urls, ex.map(analyze, all_urls)):
                metrics_map[url] = m

    categories: Dict[str, CategoryPages] = {}
    for key, cfg in CATEGORY_DEFS.items():
        pages = [
            metrics_map[u]
            for u in grouped[key]
            if u in metrics_map and metrics_map[u].fetched_ok
        ]
        categories[key] = CategoryPages(
            category_key=key, label=cfg["label"], pages=pages
        )

    extra_pages = [
        metrics_map[u]
        for u in unclassified
        if u in metrics_map and metrics_map[u].fetched_ok
    ]

    return SiteEvaluation(
        base_url=home_url,
        home_metrics=home_metrics,
        categories=categories,
        extra_pages=extra_pages,
        unclassified_input_urls=unclassified,
    )
