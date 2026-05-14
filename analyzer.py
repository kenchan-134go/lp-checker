from __future__ import annotations

import re
from dataclasses import dataclass, asdict, field
from typing import List, Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36 "
    "LPChecker/1.0"
)

CTA_KEYWORDS = [
    "申し込み", "申込", "登録", "無料", "今すぐ", "始める", "はじめる",
    "ダウンロード", "資料請求", "問い合わせ", "お問い合わせ", "相談",
    "見積", "体験", "トライアル", "購入", "予約", "詳しく", "もっと",
    "sign up", "signup", "register", "free", "start", "try", "download",
    "contact", "buy", "subscribe", "demo", "learn more", "get started",
]


@dataclass
class LPMetrics:
    url: str
    fetched_ok: bool
    error: Optional[str]
    status_code: Optional[int]
    page_bytes: int
    is_https: bool
    title: Optional[str]
    title_length: int
    meta_description: Optional[str]
    meta_description_length: int
    h1_count: int
    h2_count: int
    h3_count: int
    image_count: int
    image_with_alt: int
    link_count: int
    form_count: int
    button_count: int
    cta_count: int
    cta_samples: List[str]
    text_length: int
    has_viewport_meta: bool
    has_canonical: bool
    ogp_tag_count: int
    has_twitter_card: bool
    has_json_ld: bool
    has_favicon: bool = False
    has_apple_touch_icon: bool = False
    video_embed_count: int = 0
    iframe_count: int = 0
    table_count: int = 0
    list_item_count: int = 0
    social_proof_count: int = 0
    social_proof_samples: List[str] = field(default_factory=list)
    has_privacy_link: bool = False
    has_contact_link: bool = False
    has_tel_link: bool = False


def _extract_ctas(soup: BeautifulSoup) -> tuple[int, List[str]]:
    candidates = soup.find_all(["a", "button"])
    count = 0
    samples: List[str] = []
    seen = set()
    for el in candidates:
        raw = (el.get_text() or "").strip()
        text_lower = raw.lower()
        if not raw:
            continue
        if len(raw) > 40:
            continue
        for kw in CTA_KEYWORDS:
            if kw.lower() in text_lower:
                count += 1
                norm = raw.strip()
                if norm not in seen:
                    seen.add(norm)
                    samples.append(norm)
                break
    return count, samples[:5]


def _get_text_length(soup: BeautifulSoup) -> int:
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator=" ", strip=True)
    text = re.sub(r"\s+", " ", text)
    return len(text)


_SOCIAL_PROOF_PATTERNS = [
    re.compile(r"[\d,]+\s*(?:社|名|人|件|個|店舗|事業所|団体|拠点|周年)"),
    re.compile(r"[\d,]+\s*(?:％|%)"),
    re.compile(r"(?:導入|利用|登録|採用|累計|実績|販売|シェア).{0,3}[\d,]+"),
    re.compile(r"[\d,]+\s*(?:companies|users|customers|clients|teams|members|downloads)", re.IGNORECASE),
    re.compile(r"No\.?\s*1|No1|業界\s*[1１一]\s*位|シェア\s*[\d,]+\s*位"),
]

_VIDEO_HOSTS_RE = re.compile(
    r"(youtube\.com|youtu\.be|vimeo\.com|wistia|brightcove|player\.vimeo|"
    r"facebook\.com/plugins/video|jwplayer)",
    re.IGNORECASE,
)


def _extract_social_proofs(soup: BeautifulSoup) -> tuple[int, List[str]]:
    text = soup.get_text(separator=" ", strip=True)
    text = re.sub(r"\s+", " ", text)
    found: List[str] = []
    seen = set()
    for pat in _SOCIAL_PROOF_PATTERNS:
        for m in pat.finditer(text):
            start = max(0, m.start() - 12)
            end = min(len(text), m.end() + 8)
            snippet = text[start:end].strip()
            key = m.group(0)
            if key in seen:
                continue
            seen.add(key)
            found.append(snippet)
            if len(found) >= 30:
                break
        if len(found) >= 30:
            break
    return len(found), found[:5]


def _link_text_match(soup: BeautifulSoup, keywords: list[str]) -> bool:
    lowered = [k.lower() for k in keywords]
    for a in soup.find_all("a"):
        t = (a.get_text() or "").strip().lower()
        if not t:
            continue
        for k in lowered:
            if k in t:
                return True
    return False


def _extract_extra(soup: BeautifulSoup) -> dict:
    has_favicon = bool(
        soup.find("link", attrs={"rel": re.compile(r"(^|\s)(shortcut\s+)?icon($|\s)", re.I)})
    )
    has_apple_touch_icon = bool(
        soup.find("link", attrs={"rel": re.compile(r"apple-touch-icon", re.I)})
    )

    iframes = soup.find_all("iframe")
    video_iframes = [
        f for f in iframes if f.get("src") and _VIDEO_HOSTS_RE.search(f.get("src", ""))
    ]
    video_embed_count = len(soup.find_all("video")) + len(video_iframes)

    table_count = len(soup.find_all("table"))
    list_item_count = len(soup.find_all("li"))

    social_proof_count, social_proof_samples = _extract_social_proofs(soup)

    has_privacy_link = _link_text_match(
        soup, ["プライバシー", "privacy", "個人情報", "特定商取引"]
    )
    has_contact_link = _link_text_match(
        soup, ["お問い合わせ", "問い合わせ", "問合せ", "お問合せ", "contact", "ご相談", "サポート"]
    )
    has_tel_link = bool(soup.find("a", href=re.compile(r"^tel:")))

    return dict(
        has_favicon=has_favicon,
        has_apple_touch_icon=has_apple_touch_icon,
        video_embed_count=video_embed_count,
        iframe_count=len(iframes),
        table_count=table_count,
        list_item_count=list_item_count,
        social_proof_count=social_proof_count,
        social_proof_samples=social_proof_samples,
        has_privacy_link=has_privacy_link,
        has_contact_link=has_contact_link,
        has_tel_link=has_tel_link,
    )


def analyze(url: str, timeout: float = 15.0) -> LPMetrics:
    url = url.strip()
    parsed = urlparse(url)
    is_https = parsed.scheme == "https"

    try:
        resp = requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "ja,en;q=0.8"},
            timeout=timeout,
            allow_redirects=True,
        )
    except requests.RequestException as e:
        return LPMetrics(
            url=url, fetched_ok=False, error=str(e), status_code=None,
            page_bytes=0, is_https=is_https,
            title=None, title_length=0,
            meta_description=None, meta_description_length=0,
            h1_count=0, h2_count=0, h3_count=0,
            image_count=0, image_with_alt=0,
            link_count=0, form_count=0, button_count=0, cta_count=0,
            cta_samples=[],
            text_length=0, has_viewport_meta=False, has_canonical=False,
            ogp_tag_count=0, has_twitter_card=False, has_json_ld=False,
        )

    if resp.status_code >= 400:
        return LPMetrics(
            url=url, fetched_ok=False,
            error=f"HTTP {resp.status_code}", status_code=resp.status_code,
            page_bytes=len(resp.content), is_https=is_https,
            title=None, title_length=0,
            meta_description=None, meta_description_length=0,
            h1_count=0, h2_count=0, h3_count=0,
            image_count=0, image_with_alt=0,
            link_count=0, form_count=0, button_count=0, cta_count=0,
            cta_samples=[],
            text_length=0, has_viewport_meta=False, has_canonical=False,
            ogp_tag_count=0, has_twitter_card=False, has_json_ld=False,
        )

    html = resp.text
    page_bytes = len(resp.content)
    soup = BeautifulSoup(html, "lxml")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else None

    md_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    meta_description = md_tag.get("content", "").strip() if md_tag else None

    h1_count = len(soup.find_all("h1"))
    h2_count = len(soup.find_all("h2"))
    h3_count = len(soup.find_all("h3"))

    images = soup.find_all("img")
    image_count = len(images)
    image_with_alt = sum(1 for img in images if img.get("alt"))

    link_count = len(soup.find_all("a"))
    form_count = len(soup.find_all("form"))
    button_count = len(soup.find_all("button"))
    cta_count, cta_samples = _extract_ctas(soup)

    text_length = _get_text_length(soup)

    has_viewport_meta = bool(
        soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)})
    )
    has_canonical = bool(soup.find("link", attrs={"rel": "canonical"}))

    ogp_tag_count = len(
        soup.find_all("meta", attrs={"property": re.compile(r"^og:")})
    )
    has_twitter_card = bool(
        soup.find("meta", attrs={"name": re.compile(r"^twitter:", re.I)})
    )
    has_json_ld = bool(
        soup.find("script", attrs={"type": "application/ld+json"})
    )

    extra = _extract_extra(soup)

    return LPMetrics(
        url=url,
        fetched_ok=True,
        error=None,
        status_code=resp.status_code,
        page_bytes=page_bytes,
        is_https=is_https,
        title=title,
        title_length=len(title) if title else 0,
        meta_description=meta_description,
        meta_description_length=len(meta_description) if meta_description else 0,
        h1_count=h1_count,
        h2_count=h2_count,
        h3_count=h3_count,
        image_count=image_count,
        image_with_alt=image_with_alt,
        link_count=link_count,
        form_count=form_count,
        button_count=button_count,
        cta_count=cta_count,
        cta_samples=cta_samples,
        text_length=text_length,
        has_viewport_meta=has_viewport_meta,
        has_canonical=has_canonical,
        ogp_tag_count=ogp_tag_count,
        has_twitter_card=has_twitter_card,
        has_json_ld=has_json_ld,
        **extra,
    )


def to_dict(metrics: LPMetrics) -> dict:
    return asdict(metrics)
