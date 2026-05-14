from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import urlparse

from analyzer import LPMetrics


@dataclass
class CheckResult:
    key: str
    label: str
    passed: bool
    score: int
    max_score: int
    actual: str
    recommendation: str


def _check_title(m: LPMetrics) -> List[CheckResult]:
    results = []
    has_title = bool(m.title)
    results.append(CheckResult(
        key="title_exists",
        label="title タグ",
        passed=has_title,
        score=10 if has_title else 0,
        max_score=10,
        actual=(m.title or "未設定")[:80],
        recommendation="title タグを設定してください。検索結果やSNSシェア時に表示される最重要要素です。"
            if not has_title else "",
    ))
    if has_title:
        ok = 20 <= m.title_length <= 60
        results.append(CheckResult(
            key="title_length",
            label="title 文字数 (20-60)",
            passed=ok,
            score=5 if ok else 2,
            max_score=5,
            actual=f"{m.title_length}文字",
            recommendation="" if ok else "title は20〜60文字が推奨です（検索結果で省略されにくい長さ）。",
        ))
    return results


def _check_meta_description(m: LPMetrics) -> List[CheckResult]:
    results = []
    has_md = bool(m.meta_description)
    results.append(CheckResult(
        key="meta_description_exists",
        label="meta description",
        passed=has_md,
        score=10 if has_md else 0,
        max_score=10,
        actual=(m.meta_description or "未設定")[:80],
        recommendation="meta description を設定してください。検索結果のスニペットに表示されCTRに直結します。"
            if not has_md else "",
    ))
    if has_md:
        ok = 80 <= m.meta_description_length <= 160
        results.append(CheckResult(
            key="meta_description_length",
            label="meta description 文字数 (80-160)",
            passed=ok,
            score=5 if ok else 2,
            max_score=5,
            actual=f"{m.meta_description_length}文字",
            recommendation="" if ok else "meta description は80〜160文字が推奨です。",
        ))
    return results


def _check_h1(m: LPMetrics) -> CheckResult:
    ok = m.h1_count == 1
    return CheckResult(
        key="h1",
        label="h1 タグが1つ",
        passed=ok,
        score=5 if ok else 0,
        max_score=5,
        actual=f"{m.h1_count}個",
        recommendation="" if ok else (
            "h1タグはページに1つだけ設置するのが推奨です。"
            + ("複数あると主題が伝わりにくくなります。" if m.h1_count > 1 else "未設置のためページの主題が不明瞭です。")
        ),
    )


def _check_image_alt(m: LPMetrics) -> CheckResult:
    if m.image_count == 0:
        return CheckResult(
            key="image_alt",
            label="画像 alt 属性率",
            passed=True,
            score=5,
            max_score=5,
            actual="画像なし",
            recommendation="",
        )
    rate = m.image_with_alt / m.image_count
    ok = rate >= 0.8
    return CheckResult(
        key="image_alt",
        label="画像 alt 属性率 (80%以上)",
        passed=ok,
        score=5 if ok else max(0, int(rate * 5)),
        max_score=5,
        actual=f"{m.image_with_alt}/{m.image_count} ({rate*100:.0f}%)",
        recommendation="" if ok else "画像の alt 属性を設定してください。SEOとアクセシビリティの基本です。",
    )


def _check_https(m: LPMetrics) -> CheckResult:
    return CheckResult(
        key="https",
        label="HTTPS",
        passed=m.is_https,
        score=5 if m.is_https else 0,
        max_score=5,
        actual="HTTPS" if m.is_https else "HTTP",
        recommendation="" if m.is_https else "HTTPS化してください。SEOにもセキュリティにも必須です。",
    )


def _check_viewport(m: LPMetrics) -> CheckResult:
    return CheckResult(
        key="viewport",
        label="viewport meta (モバイル対応)",
        passed=m.has_viewport_meta,
        score=5 if m.has_viewport_meta else 0,
        max_score=5,
        actual="あり" if m.has_viewport_meta else "なし",
        recommendation="" if m.has_viewport_meta else "viewport meta タグを設定してモバイル対応してください。",
    )


def _check_cta(m: LPMetrics) -> CheckResult:
    ok = m.cta_count >= 3
    return CheckResult(
        key="cta",
        label="CTA要素 (3個以上)",
        passed=ok,
        score=10 if ok else max(0, m.cta_count * 3),
        max_score=10,
        actual=f"{m.cta_count}個",
        recommendation="" if ok else (
            "CTA（行動喚起ボタン/リンク）を増やしてください。ファーストビュー・中盤・末尾の3箇所が基本です。"
        ),
    )


def _check_form(m: LPMetrics) -> CheckResult:
    ok = m.form_count >= 1
    return CheckResult(
        key="form",
        label="フォーム",
        passed=ok,
        score=5 if ok else 0,
        max_score=5,
        actual=f"{m.form_count}個",
        recommendation="" if ok else (
            "コンバージョンを取るためのフォームを設置してください（問い合わせ/資料請求/登録など）。"
        ),
    )


def _check_ogp(m: LPMetrics) -> CheckResult:
    ok = m.ogp_tag_count >= 3
    return CheckResult(
        key="ogp",
        label="OGP (og:* タグ 3個以上)",
        passed=ok,
        score=10 if ok else max(0, m.ogp_tag_count * 2),
        max_score=10,
        actual=f"{m.ogp_tag_count}個",
        recommendation="" if ok else (
            "OGPタグ（og:title, og:description, og:image など）を設定してください。SNS共有時の見栄えに直結します。"
        ),
    )


def _check_twitter(m: LPMetrics) -> CheckResult:
    return CheckResult(
        key="twitter_card",
        label="Twitter Card",
        passed=m.has_twitter_card,
        score=5 if m.has_twitter_card else 0,
        max_score=5,
        actual="あり" if m.has_twitter_card else "なし",
        recommendation="" if m.has_twitter_card else "twitter:card メタタグを設定してください。",
    )


def _check_canonical(m: LPMetrics) -> CheckResult:
    return CheckResult(
        key="canonical",
        label="canonical",
        passed=m.has_canonical,
        score=5 if m.has_canonical else 0,
        max_score=5,
        actual="あり" if m.has_canonical else "なし",
        recommendation="" if m.has_canonical else "canonical タグを設定して正規URLを明示してください。",
    )


def _check_json_ld(m: LPMetrics) -> CheckResult:
    return CheckResult(
        key="json_ld",
        label="構造化データ (JSON-LD)",
        passed=m.has_json_ld,
        score=5 if m.has_json_ld else 0,
        max_score=5,
        actual="あり" if m.has_json_ld else "なし",
        recommendation="" if m.has_json_ld else (
            "JSON-LD形式の構造化データを設定してください。リッチリザルト対象になり検索結果で目立ちます。"
        ),
    )


def _check_favicon(m: LPMetrics) -> CheckResult:
    return CheckResult(
        key="favicon",
        label="favicon",
        passed=m.has_favicon,
        score=3 if m.has_favicon else 0,
        max_score=3,
        actual="あり" if m.has_favicon else "なし",
        recommendation="" if m.has_favicon else "<link rel=\"icon\" href=\"/favicon.ico\"> を設定してください。",
    )


def _check_apple_touch_icon(m: LPMetrics) -> CheckResult:
    return CheckResult(
        key="apple_touch_icon",
        label="apple-touch-icon",
        passed=m.has_apple_touch_icon,
        score=3 if m.has_apple_touch_icon else 0,
        max_score=3,
        actual="あり" if m.has_apple_touch_icon else "なし",
        recommendation="" if m.has_apple_touch_icon else (
            "<link rel=\"apple-touch-icon\" sizes=\"180x180\" href=\"/apple-touch-icon.png\"> を設定。"
            "スマホのホーム画面追加時の見栄えに影響します。"
        ),
    )


def _check_video(m: LPMetrics) -> CheckResult:
    ok = m.video_embed_count >= 1
    return CheckResult(
        key="video_embed",
        label="動画/iframe埋め込み",
        passed=ok,
        score=5 if ok else 0,
        max_score=5,
        actual=f"{m.video_embed_count}個",
        recommendation="" if ok else (
            "製品デモ動画やお客様インタビュー動画を埋め込むと滞在時間と理解度が大幅に向上します。"
        ),
    )


def _check_table(m: LPMetrics) -> CheckResult:
    ok = m.table_count >= 1
    return CheckResult(
        key="table",
        label="比較表/料金表 (table)",
        passed=ok,
        score=5 if ok else 0,
        max_score=5,
        actual=f"{m.table_count}個",
        recommendation="" if ok else (
            "他社比較表や機能/プラン比較表を table 要素で実装してください。情報整理と信頼性向上に効果大。"
        ),
    )


def _check_lists(m: LPMetrics) -> CheckResult:
    ok = m.list_item_count >= 10
    return CheckResult(
        key="lists",
        label="リスト要素 (ul/ol/li)",
        passed=ok,
        score=3 if ok else 0,
        max_score=3,
        actual=f"{m.list_item_count}個",
        recommendation="" if ok else (
            "特徴・メリット・FAQ等は箇条書きにすると可読性とSEOが向上します。"
        ),
    )


def _check_social_proof(m: LPMetrics) -> CheckResult:
    ok = m.social_proof_count >= 3
    score = min(10, m.social_proof_count * 3)
    return CheckResult(
        key="social_proof",
        label="ソーシャルプルーフ (数値訴求)",
        passed=ok,
        score=score if not ok else 10,
        max_score=10,
        actual=f"{m.social_proof_count}件検出",
        recommendation="" if ok else (
            "「導入○○社」「○○%向上」「累計○○名」など、具体的な数値による信頼訴求を増やしてください。"
        ),
    )


def _check_privacy(m: LPMetrics) -> CheckResult:
    return CheckResult(
        key="privacy_link",
        label="プライバシーポリシー等のリンク",
        passed=m.has_privacy_link,
        score=5 if m.has_privacy_link else 0,
        max_score=5,
        actual="あり" if m.has_privacy_link else "なし",
        recommendation="" if m.has_privacy_link else (
            "プライバシーポリシー / 特定商取引法 のリンクをフッターに設置してください。"
            "コンプライアンスと信頼性の基本です。"
        ),
    )


def _check_contact_link(m: LPMetrics) -> CheckResult:
    return CheckResult(
        key="contact_link",
        label="お問い合わせリンク",
        passed=m.has_contact_link,
        score=5 if m.has_contact_link else 0,
        max_score=5,
        actual="あり" if m.has_contact_link else "なし",
        recommendation="" if m.has_contact_link else (
            "ヘッダーまたはフッターに「お問い合わせ」リンクを必ず設置してください。"
        ),
    )


def _check_text(m: LPMetrics) -> CheckResult:
    ok = m.text_length >= 500
    return CheckResult(
        key="text_length",
        label="本文文字数 (500字以上)",
        passed=ok,
        score=10 if ok else max(0, int(m.text_length / 500 * 10)),
        max_score=10,
        actual=f"{m.text_length}文字",
        recommendation="" if ok else (
            "本文のコンテンツ量が少なめです。製品の特徴・ベネフィット・お客様の声などを追加してください。"
        ),
    )


def score_lp(m: LPMetrics):
    if not m.fetched_ok:
        return 0, 0, []

    checks: List[CheckResult] = []
    checks.extend(_check_title(m))
    checks.extend(_check_meta_description(m))
    checks.append(_check_h1(m))
    checks.append(_check_image_alt(m))
    checks.append(_check_https(m))
    checks.append(_check_viewport(m))
    checks.append(_check_cta(m))
    checks.append(_check_form(m))
    checks.append(_check_ogp(m))
    checks.append(_check_twitter(m))
    checks.append(_check_canonical(m))
    checks.append(_check_json_ld(m))
    checks.append(_check_text(m))
    checks.append(_check_favicon(m))
    checks.append(_check_apple_touch_icon(m))
    checks.append(_check_video(m))
    checks.append(_check_table(m))
    checks.append(_check_lists(m))
    checks.append(_check_social_proof(m))
    checks.append(_check_privacy(m))
    checks.append(_check_contact_link(m))

    total = sum(c.score for c in checks)
    max_total = sum(c.max_score for c in checks)
    return total, max_total, checks


@dataclass
class DetailedSuggestion:
    priority: str  # "高" / "中" / "低"
    label: str
    own_value: str
    competitor_summary: str
    competitor_examples: List[str] = field(default_factory=list)
    gap_description: str = ""
    action_steps: List[str] = field(default_factory=list)


def _domain(url: str) -> str:
    try:
        return urlparse(url).netloc or url
    except Exception:
        return url


def _priority(passed_rate: float, gap_signal: float = 0) -> str:
    if passed_rate >= 0.8 or gap_signal >= 0.7:
        return "高"
    if passed_rate >= 0.5 or gap_signal >= 0.3:
        return "中"
    return "低"


def _suggest_title(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid:
        return None
    own_short = own.title_length < 20 if own.title else True
    if own.title and 20 <= own.title_length <= 60:
        return None
    examples = [
        f'{_domain(c.url)}: "{c.title}" ({c.title_length}文字)'
        for c in valid if c.title
    ][:3]
    passed = sum(1 for c in valid if c.title and 20 <= c.title_length <= 60)
    rate = passed / len(valid)
    if not own.title:
        own_value = "未設定"
        gap = "検索結果やSNSシェア時にページの主題が伝わらず、CTRが大きく下がります。"
        actions = [
            "30〜50文字で「製品名 | 一言ベネフィット | 会社名」の構成で設定",
            "ターゲットキーワードを冒頭に置く",
            f"競合例を参考に: {examples[0] if examples else 'N/A'}",
        ]
    else:
        own_value = f'"{own.title}" ({own.title_length}文字)'
        gap = "title 文字数が推奨範囲外。検索結果で省略される、または情報量が足りない可能性。"
        actions = [
            "title を 30〜50文字に調整",
            "数字や具体的ベネフィットを盛り込み訴求力を上げる",
            "重要キーワードは前半に配置",
        ]
    return DetailedSuggestion(
        priority=_priority(rate),
        label="title タグ",
        own_value=own_value,
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が適切に設定（20〜60文字）",
        competitor_examples=examples,
        gap_description=gap,
        action_steps=actions,
    )


def _suggest_meta_description(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid:
        return None
    if own.meta_description and 80 <= own.meta_description_length <= 160:
        return None
    examples = []
    for c in valid:
        if c.meta_description:
            preview = c.meta_description[:100] + ("…" if len(c.meta_description) > 100 else "")
            examples.append(f'{_domain(c.url)} ({c.meta_description_length}文字): "{preview}"')
        if len(examples) >= 3:
            break
    passed = sum(1 for c in valid if c.meta_description and 80 <= c.meta_description_length <= 160)
    rate = passed / len(valid)
    if not own.meta_description:
        own_value = "未設定"
        gap = "検索結果のスニペットが本文から自動抽出されるため意図した訴求ができない。"
        actions = [
            "120〜150文字で「課題提起 → 解決策 → 行動喚起」を入れた説明文を設定",
            "ターゲットキーワードを1〜2回自然に含める",
            "数字や具体的なベネフィット（実績・期間など）を入れる",
        ]
    else:
        own_value = f"{own.meta_description_length}文字"
        gap = ("短すぎて訴求要素が不足しています。" if own.meta_description_length < 80
               else "長すぎて検索結果で省略される可能性があります。")
        actions = ["120〜150文字に調整", "競合の構成を参考に訴求要素を見直し"]
    return DetailedSuggestion(
        priority=_priority(rate),
        label="meta description",
        own_value=own_value,
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が適切に設定（80〜160文字）",
        competitor_examples=examples,
        gap_description=gap,
        action_steps=actions,
    )


def _suggest_h1(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid:
        return None
    if own.h1_count == 1:
        return None
    passed = sum(1 for c in valid if c.h1_count == 1)
    rate = passed / len(valid)
    counts = [c.h1_count for c in valid]
    if own.h1_count == 0:
        gap = "h1未設置のためページの主題が検索エンジン・ユーザー双方に伝わりにくい。"
        actions = [
            "ファーストビュー直下にh1を1つ設置",
            "h1には製品の核となるベネフィットを15〜30文字で記述",
            "title と内容は近いが、より具体的・キャッチーな表現にする",
        ]
    else:
        gap = f"h1が{own.h1_count}個あり、SEO観点で主題が分散しています。"
        actions = [
            "h1は1つだけ残し、他は h2 / h3 に降格",
            "残すh1はファーストビューの主見出しに",
        ]
    return DetailedSuggestion(
        priority=_priority(rate),
        label="h1 タグ",
        own_value=f"{own.h1_count}個",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が h1=1個（競合h1数 min={min(counts)}, max={max(counts)}）",
        competitor_examples=[],
        gap_description=gap,
        action_steps=actions,
    )


def _suggest_cta(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid:
        return None
    if own.cta_count >= 3:
        return None
    counts = [c.cta_count for c in valid]
    avg = sum(counts) / len(counts)
    examples = []
    for c in valid:
        if c.cta_samples:
            sample_str = " / ".join(f'"{s}"' for s in c.cta_samples[:3])
            examples.append(f"{_domain(c.url)} (計{c.cta_count}個): {sample_str}")
        if len(examples) >= 3:
            break
    passed = sum(1 for c in valid if c.cta_count >= 3)
    rate = passed / len(valid)
    gap_signal = min(1.0, (avg - own.cta_count) / max(avg, 1))
    diff = avg - own.cta_count
    return DetailedSuggestion(
        priority=_priority(rate, gap_signal),
        label="CTA要素数",
        own_value=f"{own.cta_count}個",
        competitor_summary=f"競合平均 {avg:.1f}個（min={min(counts)}, max={max(counts)}）。差は {diff:+.1f}個",
        competitor_examples=examples,
        gap_description="ユーザーが行動を起こせる導線が少なく、コンバージョン機会を逃しています。",
        action_steps=[
            f"少なくとも {max(1, 3 - own.cta_count)}個のCTAを追加",
            "推奨配置: ① ファーストビュー ② 特徴/価格説明の直後 ③ フッター直前",
            "文言は「動詞 + ベネフィット」に統一（例: 「無料で試す」「資料をダウンロード」「30秒で見積もり」）",
            "競合のCTA文言を参考にA/Bテスト候補をリスト化",
        ],
    )


def _suggest_form(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.form_count >= 1:
        return None
    passed = sum(1 for c in valid if c.form_count >= 1)
    rate = passed / len(valid)
    return DetailedSuggestion(
        priority=_priority(rate),
        label="コンバージョンフォーム",
        own_value="0個",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社がフォーム設置済み",
        competitor_examples=[],
        gap_description="フォームがないとコンバージョン経路が外部ページに依存し離脱率が上がります。",
        action_steps=[
            "LP内に問い合わせ／資料請求／メルマガ登録のいずれかのフォームを埋め込み",
            "入力項目は3〜5個に絞る（名前・会社名・メール・電話あたりが標準）",
            "送信ボタンに動詞+ベネフィットを記載（「無料で資料を受け取る」など）",
        ],
    )


def _suggest_ogp(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.ogp_tag_count >= 3:
        return None
    passed = sum(1 for c in valid if c.ogp_tag_count >= 3)
    rate = passed / len(valid)
    counts = [c.ogp_tag_count for c in valid]
    return DetailedSuggestion(
        priority=_priority(rate),
        label="OGPタグ",
        own_value=f"{own.ogp_tag_count}個",
        competitor_summary=f"競合のOGPタグ数 平均 {sum(counts)/len(counts):.1f}個",
        competitor_examples=[],
        gap_description="SNSで共有された際にプレビューが表示されず、クリック率が大きく下がります。",
        action_steps=[
            "<meta property=\"og:title\"> を設定",
            "<meta property=\"og:description\"> を設定（meta descriptionと同じでOK）",
            "<meta property=\"og:image\"> に 1200x630px の専用画像を指定",
            "<meta property=\"og:url\"> と og:type=\"website\" も追加",
        ],
    )


def _suggest_twitter(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.has_twitter_card:
        return None
    passed = sum(1 for c in valid if c.has_twitter_card)
    rate = passed / len(valid)
    if rate < 0.5:
        return None
    return DetailedSuggestion(
        priority=_priority(rate),
        label="Twitter Card",
        own_value="なし",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が設定済み",
        competitor_examples=[],
        gap_description="X(旧Twitter)での共有時に大きなプレビューカードが表示されません。",
        action_steps=[
            "<meta name=\"twitter:card\" content=\"summary_large_image\"> を追加",
            "twitter:title / twitter:description / twitter:image も併せて設定",
        ],
    )


def _suggest_canonical(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.has_canonical:
        return None
    passed = sum(1 for c in valid if c.has_canonical)
    rate = passed / len(valid)
    if rate < 0.5:
        return None
    return DetailedSuggestion(
        priority=_priority(rate),
        label="canonical タグ",
        own_value="なし",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が設定済み",
        competitor_examples=[],
        gap_description="重複コンテンツ判定でSEO評価が分散するリスクがあります。",
        action_steps=[
            "<head>内に <link rel=\"canonical\" href=\"https://your-domain/lp\"> を追加",
            "URLは正規版（末尾スラッシュ統一、httpsなど）に揃える",
        ],
    )


def _suggest_json_ld(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.has_json_ld:
        return None
    passed = sum(1 for c in valid if c.has_json_ld)
    rate = passed / len(valid)
    if rate < 0.5:
        return None
    return DetailedSuggestion(
        priority=_priority(rate),
        label="構造化データ (JSON-LD)",
        own_value="なし",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が設定済み",
        competitor_examples=[],
        gap_description="リッチリザルト対象外となり、検索結果での視認性が劣ります。",
        action_steps=[
            "schema.org の Product / Organization / FAQ いずれかを JSON-LD で記述",
            "<script type=\"application/ld+json\"> ブロックを <head> 内に追加",
            "schema.org/FAQPage は FAQ セクションがあるLPで特に効果大",
        ],
    )


def _suggest_image_alt(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok and c.image_count > 0]
    if not valid or own.image_count == 0:
        return None
    own_rate = own.image_with_alt / own.image_count
    if own_rate >= 0.8:
        return None
    comp_rates = [c.image_with_alt / c.image_count for c in valid]
    avg = sum(comp_rates) / len(comp_rates)
    passed = sum(1 for r in comp_rates if r >= 0.8)
    rate = passed / len(valid)
    return DetailedSuggestion(
        priority=_priority(rate),
        label="画像 alt 属性",
        own_value=f"{own.image_with_alt}/{own.image_count} ({own_rate*100:.0f}%)",
        competitor_summary=f"競合平均 {avg*100:.0f}%（自社との差 {(avg-own_rate)*100:+.0f}pt）",
        competitor_examples=[],
        gap_description="alt属性の不足はSEO上の機会損失かつアクセシビリティ違反です。",
        action_steps=[
            f"alt属性が未設定の画像 {own.image_count - own.image_with_alt}枚に説明テキストを追加",
            "装飾画像には alt=\"\" を、意味のある画像には簡潔な説明を",
            "alt にはキーワードを自然に含める（詰め込みすぎ注意）",
        ],
    )


def _suggest_favicon(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.has_favicon:
        return None
    passed = sum(1 for c in valid if c.has_favicon)
    rate = passed / len(valid)
    if rate < 0.5:
        return None
    return DetailedSuggestion(
        priority=_priority(rate),
        label="favicon",
        own_value="なし",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が設定済み",
        competitor_examples=[],
        gap_description="ブラウザタブやブックマーク時にブランドが視認されず、リピート/再訪問につながりにくい。",
        action_steps=[
            "32x32 / 16x16 の .ico ファイルを `/favicon.ico` に設置",
            "<head>内に <link rel=\"icon\" href=\"/favicon.ico\"> を追加",
            "ブランドカラーで認識性の高いデザインに",
        ],
    )


def _suggest_apple_touch_icon(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.has_apple_touch_icon:
        return None
    passed = sum(1 for c in valid if c.has_apple_touch_icon)
    rate = passed / len(valid)
    if rate < 0.5:
        return None
    return DetailedSuggestion(
        priority=_priority(rate),
        label="apple-touch-icon",
        own_value="なし",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が設定済み",
        competitor_examples=[],
        gap_description="iPhone/iPad のホーム画面追加時に低解像度なフォールバックアイコンが使われます。",
        action_steps=[
            "180x180px のPNGを `/apple-touch-icon.png` に設置",
            "<link rel=\"apple-touch-icon\" sizes=\"180x180\" href=\"/apple-touch-icon.png\"> を追加",
        ],
    )


def _suggest_video(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.video_embed_count >= 1:
        return None
    counts = [c.video_embed_count for c in valid]
    passed = sum(1 for c in valid if c.video_embed_count >= 1)
    rate = passed / len(valid)
    if rate < 0.5:
        return None
    return DetailedSuggestion(
        priority=_priority(rate),
        label="動画埋め込み",
        own_value="0個",
        competitor_summary=(
            f"競合 {len(valid)}社中 {passed}社が動画を埋め込み。"
            f"平均 {sum(counts)/len(counts):.1f}個（max={max(counts)}）"
        ),
        competitor_examples=[],
        gap_description=(
            "動画は滞在時間と理解度を大幅に高める要素。テキストや画像だけでは伝わらない"
            "操作感・サービス価値を補完できます。"
        ),
        action_steps=[
            "30〜60秒の製品紹介動画をファーストビューに配置（YouTube埋め込み可）",
            "お客様インタビュー動画を1〜2本追加（信頼性UPに直結）",
            "操作デモGIF/動画を機能紹介セクションに配置",
        ],
    )


def _suggest_table(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.table_count >= 1:
        return None
    passed = sum(1 for c in valid if c.table_count >= 1)
    rate = passed / len(valid)
    if rate < 0.5:
        return None
    return DetailedSuggestion(
        priority=_priority(rate),
        label="比較表/料金表 (table)",
        own_value="0個",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が table を使用",
        competitor_examples=[],
        gap_description="情報量が多い場合に table がないと比較しづらく、ユーザーが判断を保留しやすい。",
        action_steps=[
            "プラン比較表を <table> で実装（Free / Standard / Enterprise など）",
            "他社比較表で自社の優位性を可視化",
            "機能一覧を表形式で網羅性をアピール",
        ],
    )


def _suggest_social_proof(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid:
        return None
    if own.social_proof_count >= 3:
        return None
    counts = [c.social_proof_count for c in valid]
    avg = sum(counts) / len(counts)
    if avg < 1:
        return None
    examples = []
    for c in valid:
        if c.social_proof_samples:
            sample = " / ".join(f'"{s.strip()}"' for s in c.social_proof_samples[:2])
            examples.append(f"{_domain(c.url)} ({c.social_proof_count}件): {sample}")
        if len(examples) >= 3:
            break
    gap_signal = min(1.0, (avg - own.social_proof_count) / max(avg, 1))
    return DetailedSuggestion(
        priority=_priority(0, gap_signal),
        label="ソーシャルプルーフ (数値訴求)",
        own_value=f"{own.social_proof_count}件",
        competitor_summary=f"競合平均 {avg:.1f}件（max={max(counts)}）。差は {avg - own.social_proof_count:+.1f}件",
        competitor_examples=examples,
        gap_description=(
            "「導入○○社」「○○%向上」など具体的な数値が不足しており、説得力で大きな差が出ています。"
        ),
        action_steps=[
            "ファーストビューに「導入○○社」「累計利用者○○人」など主要KPIを配置",
            "「○○%の業務時間削減」「コスト○○%カット」など効果系の数字を導入事例から抽出",
            "ロゴ並列で導入企業を10社以上掲載",
            "アワード受賞や認証取得（ISO、Pマーク等）も数字訴求要素として明記",
        ],
    )


def _suggest_privacy(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.has_privacy_link:
        return None
    passed = sum(1 for c in valid if c.has_privacy_link)
    rate = passed / len(valid)
    return DetailedSuggestion(
        priority=_priority(rate),
        label="プライバシーポリシー等のリンク",
        own_value="なし",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が設置",
        competitor_examples=[],
        gap_description=(
            "プライバシーポリシー / 特商法ページがないとフォーム入力時の信頼性を損なう、"
            "かつ法令遵守の観点でも問題があります。"
        ),
        action_steps=[
            "プライバシーポリシーページを作成しフッターからリンク",
            "BtoC で物販があれば特定商取引法に基づく表記も必須",
            "Cookie利用同意バナーも検討（GDPR/個人情報保護法対応）",
        ],
    )


def _suggest_contact(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.has_contact_link:
        return None
    passed = sum(1 for c in valid if c.has_contact_link)
    rate = passed / len(valid)
    if rate < 0.5:
        return None
    return DetailedSuggestion(
        priority=_priority(rate),
        label="お問い合わせリンク",
        own_value="なし",
        competitor_summary=f"競合 {len(valid)}社中 {passed}社が設置",
        competitor_examples=[],
        gap_description="問い合わせ導線がないと検討段階のユーザーが離脱します。",
        action_steps=[
            "ヘッダー右端とフッターに「お問い合わせ」リンクを設置",
            "問い合わせフォームページへ遷移、または直接フォーム埋め込み",
            "Chat / LINE / 電話など問い合わせ手段を複数提示するとCVR向上",
        ],
    )


def _suggest_text(own: LPMetrics, comps: List[LPMetrics]) -> Optional[DetailedSuggestion]:
    valid = [c for c in comps if c.fetched_ok]
    if not valid or own.text_length >= 500:
        return None
    lengths = [c.text_length for c in valid]
    avg = sum(lengths) / len(lengths)
    diff = avg - own.text_length
    gap_signal = min(1.0, diff / max(avg, 1))
    return DetailedSuggestion(
        priority=_priority(0, gap_signal),
        label="本文コンテンツ量",
        own_value=f"{own.text_length}文字",
        competitor_summary=f"競合平均 {avg:.0f}文字（自社より {diff:+.0f}文字）",
        competitor_examples=[
            f"{_domain(c.url)}: {c.text_length:,}文字" for c in valid[:3]
        ],
        gap_description="本文が短すぎてSEO評価が不利、かつ訴求情報も不足しています。",
        action_steps=[
            "「課題 → 解決策 → 機能 → ベネフィット → 事例 → FAQ → CTA」の構成で書き足す",
            "お客様の声・導入事例セクションを最低1つ追加",
            "FAQで想定質問に答え、長尾キーワードもカバー",
        ],
    )


SUGGESTION_GENERATORS = [
    _suggest_title,
    _suggest_meta_description,
    _suggest_h1,
    _suggest_cta,
    _suggest_form,
    _suggest_ogp,
    _suggest_twitter,
    _suggest_canonical,
    _suggest_json_ld,
    _suggest_image_alt,
    _suggest_text,
    _suggest_favicon,
    _suggest_apple_touch_icon,
    _suggest_video,
    _suggest_table,
    _suggest_social_proof,
    _suggest_privacy,
    _suggest_contact,
]


def generate_detailed_suggestions(
    own: LPMetrics,
    competitors: List[LPMetrics],
) -> List[DetailedSuggestion]:
    suggestions: List[DetailedSuggestion] = []
    for gen in SUGGESTION_GENERATORS:
        s = gen(own, competitors)
        if s is not None:
            suggestions.append(s)
    priority_order = {"高": 0, "中": 1, "低": 2}
    suggestions.sort(key=lambda s: priority_order.get(s.priority, 9))
    return suggestions


@dataclass
class SiteScore:
    base_url: str
    home_score: int
    home_max: int
    home_checks: List[CheckResult]
    category_stats: dict  # {category_key: {label, page_count, total_text, avg_text, avg_score_rate}}


def evaluate_site(site) -> SiteScore:
    home_score, home_max, home_checks = score_lp(site.home_metrics)
    category_stats: dict = {}
    for key, cp in site.categories.items():
        if not cp.pages:
            category_stats[key] = {
                "label": cp.label,
                "page_count": 0,
                "total_text": 0,
                "avg_text": 0,
                "avg_score_rate": 0.0,
                "page_samples": [],
            }
            continue
        scores = []
        for p in cp.pages:
            s, m, _ = score_lp(p)
            if m > 0:
                scores.append(s / m * 100)
        total_text = sum(p.text_length for p in cp.pages)
        category_stats[key] = {
            "label": cp.label,
            "page_count": len(cp.pages),
            "total_text": total_text,
            "avg_text": int(total_text / len(cp.pages)),
            "avg_score_rate": sum(scores) / len(scores) if scores else 0.0,
            "page_samples": [(p.url, p.title, p.text_length) for p in cp.pages[:5]],
        }
    return SiteScore(
        base_url=site.base_url,
        home_score=home_score,
        home_max=home_max,
        home_checks=home_checks,
        category_stats=category_stats,
    )


def generate_site_level_suggestions(
    own_site,
    competitor_sites: list,
) -> List[DetailedSuggestion]:
    suggestions: List[DetailedSuggestion] = []
    if not competitor_sites:
        return suggestions
    own_eval = evaluate_site(own_site)
    comp_evals = [evaluate_site(c) for c in competitor_sites]

    for cat_key, own_stat in own_eval.category_stats.items():
        label = own_stat["label"]
        comp_counts = [ce.category_stats[cat_key]["page_count"] for ce in comp_evals]
        if not comp_counts or max(comp_counts) == 0:
            continue
        avg_count = sum(comp_counts) / len(comp_counts)
        max_count = max(comp_counts)
        if own_stat["page_count"] < avg_count and avg_count >= 1:
            gap = avg_count - own_stat["page_count"]
            gap_signal = min(1.0, gap / max(avg_count, 1))
            examples = []
            for ce in comp_evals:
                stat = ce.category_stats[cat_key]
                if stat["page_count"] > own_stat["page_count"]:
                    examples.append(
                        f"{_domain(ce.base_url)}: {stat['page_count']}ページ "
                        f"(総 {stat['total_text']:,}文字)"
                    )
                if len(examples) >= 3:
                    break
            suggestions.append(DetailedSuggestion(
                priority=_priority(0, gap_signal),
                label=f"{label} ページ数",
                own_value=f"{own_stat['page_count']}ページ",
                competitor_summary=(
                    f"競合平均 {avg_count:.1f}ページ "
                    f"(min={min(comp_counts)}, max={max_count})。差は {gap:+.1f}"
                ),
                competitor_examples=examples,
                gap_description=(
                    f"競合は {label} のページを多く展開しており、"
                    f"コンテンツの充実度・信頼性で差をつけています。"
                ),
                action_steps=[
                    f"{label} のページを {max(1, int(gap))} 件以上追加",
                    "競合のカテゴリインデックスを開きトピック構成を棚卸し",
                    "既存資産（営業資料、ヘルプ記事、メルマガ等）から流用できるネタを抽出",
                    "公開順序は『主要顧客の事例 → 業種別 → 規模別』が一般的",
                ],
            ))

        if own_stat["page_count"] > 0:
            comp_totals = [
                ce.category_stats[cat_key]["total_text"]
                for ce in comp_evals
                if ce.category_stats[cat_key]["page_count"] > 0
            ]
            if comp_totals:
                avg_total = sum(comp_totals) / len(comp_totals)
                if own_stat["total_text"] * 2 < avg_total:
                    gap_signal = min(
                        1.0, (avg_total - own_stat["total_text"]) / max(avg_total, 1)
                    )
                    ratio = (
                        own_stat["total_text"] / avg_total * 100 if avg_total else 0
                    )
                    suggestions.append(DetailedSuggestion(
                        priority=_priority(0, gap_signal),
                        label=f"{label} コンテンツ総量",
                        own_value=f"{own_stat['total_text']:,}文字 ({own_stat['page_count']}ページ)",
                        competitor_summary=(
                            f"競合平均 {int(avg_total):,}文字。"
                            f"自社は競合の {ratio:.0f}% 程度のボリューム"
                        ),
                        competitor_examples=[],
                        gap_description=(
                            "ページ数だけでなく1ページあたりの内容も薄く、"
                            "SEO評価・ユーザー納得感の両面で不利です。"
                        ),
                        action_steps=[
                            "1ページあたり 1,500〜3,000文字を目安にリライト",
                            "『お客様の声』『FAQ』『関連事例』セクションを既存ページに追加",
                            "競合の上位ページ構成を参考にコンテンツの抜け漏れを補完",
                        ],
                    ))

    priority_order = {"高": 0, "中": 1, "低": 2}
    suggestions.sort(key=lambda s: priority_order.get(s.priority, 9))
    return suggestions
