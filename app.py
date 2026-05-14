from __future__ import annotations

from typing import List, Tuple

import pandas as pd
import streamlit as st

from analyzer import LPMetrics
from crawler import CATEGORY_DEFS, SiteEvaluation, build_site_from_urls
from scoring import (
    CheckResult,
    DetailedSuggestion,
    evaluate_site,
    generate_detailed_suggestions,
    generate_site_level_suggestions,
    score_lp,
)


st.set_page_config(
    page_title="LP / サイト ヘルスチェッカー",
    page_icon="🩺",
    layout="wide",
)


MAX_COMPETITORS = 3


def _checks_to_df(checks: List[CheckResult]) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "項目": c.label,
            "判定": "✅" if c.passed else "❌",
            "点数": f"{c.score}/{c.max_score}",
            "実測値": c.actual,
        }
        for c in checks
    ])


_PRIORITY_COLOR = {"高": "🔴", "中": "🟡", "低": "🟢"}


def _render_suggestion(index: int, sug: DetailedSuggestion) -> None:
    badge = _PRIORITY_COLOR.get(sug.priority, "⚪️")
    with st.expander(
        f"{badge} **#{index} [{sug.priority}] {sug.label}**　— 自社: {sug.own_value}",
        expanded=(sug.priority == "高"),
    ):
        col1, col2 = st.columns([1, 2])
        with col1:
            st.markdown("**自社の現状**")
            st.code(sug.own_value, language=None)
        with col2:
            st.markdown("**競合との比較**")
            st.write(sug.competitor_summary)

        if sug.gap_description:
            st.markdown("**ギャップの影響**")
            st.warning(sug.gap_description)

        if sug.competitor_examples:
            st.markdown("**競合の実例**")
            for ex in sug.competitor_examples:
                st.markdown(f"> {ex}")

        st.markdown("**具体的なアクション**")
        for step in sug.action_steps:
            st.markdown(f"- {step}")


def _comparison_table(
    own_checks: List[CheckResult],
    competitor_metrics: List[LPMetrics],
    competitor_checks_list: List[List[CheckResult]],
    competitor_labels: List[str],
) -> pd.DataFrame:
    rows = []
    for own_check in own_checks:
        row = {"項目": own_check.label, "自社": own_check.actual}
        for label, _cm, cc_list in zip(competitor_labels, competitor_metrics, competitor_checks_list):
            comp_check = next((cc for cc in cc_list if cc.key == own_check.key), None)
            row[label] = comp_check.actual if comp_check else "-"
        rows.append(row)
    return pd.DataFrame(rows)


def _site_summary_table(
    own_site: SiteEvaluation,
    competitor_sites: List[SiteEvaluation],
    competitor_labels: List[str],
) -> pd.DataFrame:
    own_eval = evaluate_site(own_site)
    comp_evals = [evaluate_site(c) for c in competitor_sites]

    rows = []
    for cat_key, cfg in CATEGORY_DEFS.items():
        own_stat = own_eval.category_stats[cat_key]
        row = {
            "カテゴリ": cfg["label"],
            "自社 ページ数": own_stat["page_count"],
            "自社 総文字数": f"{own_stat['total_text']:,}",
        }
        for label, ce in zip(competitor_labels, comp_evals):
            stat = ce.category_stats[cat_key]
            row[f"{label} ページ数"] = stat["page_count"]
            row[f"{label} 総文字数"] = f"{stat['total_text']:,}"
        rows.append(row)
    return pd.DataFrame(rows)


def _site_inputs_sidebar() -> Tuple[str, List[str], List[Tuple[str, str, List[str]]], bool]:
    with st.sidebar:
        st.header("📌 自社サイト")
        own_lp = st.text_input("LP URL（必須）", key="own_lp", placeholder="https://example.com/lp")
        own_others_raw = st.text_area(
            "その他比較対象URL（1行に1つ、任意）",
            key="own_others",
            placeholder="https://example.com/cases/abc\nhttps://example.com/features",
            height=120,
        )

        st.divider()
        st.header("🥊 競合サイト")
        competitors = []
        for i in range(1, MAX_COMPETITORS + 1):
            with st.expander(f"競合{i}", expanded=(i == 1)):
                name = st.text_input("呼び名（任意）", value=f"競合{i}", key=f"comp{i}_name")
                lp = st.text_input("LP URL", key=f"comp{i}_lp")
                others = st.text_area(
                    "その他比較対象URL（1行に1つ、任意）",
                    key=f"comp{i}_others",
                    height=100,
                )
                competitors.append((name, lp, others))

        st.divider()
        run = st.button("分析開始", type="primary", use_container_width=True, key="run_btn")

    own_others = [u.strip() for u in own_others_raw.splitlines() if u.strip()]
    competitor_configs = []
    for name, lp, others in competitors:
        lp = lp.strip()
        if not lp:
            continue
        other_urls = [u.strip() for u in others.splitlines() if u.strip()]
        competitor_configs.append((name.strip() or lp, lp, other_urls))

    return own_lp.strip(), own_others, competitor_configs, run


def _build_sites_with_progress(
    own_lp: str,
    own_others: List[str],
    competitor_configs: List[Tuple[str, str, List[str]]],
) -> Tuple[SiteEvaluation, List[SiteEvaluation], List[str]]:
    total = 1 + len(competitor_configs)
    progress = st.progress(0.0)
    status_area = st.empty()
    logs: List[str] = []

    def make_cb(prefix: str):
        def cb(msg: str):
            logs.append(f"[{prefix}] {msg}")
            status_area.markdown("  \n".join(f"　{l}" for l in logs[-8:]))
        return cb

    status_area.markdown(f"**(1/{total})** 自社サイトを分析中")
    own_site = build_site_from_urls(own_lp, own_others, progress_callback=make_cb("自社"))
    progress.progress(1 / total)

    competitor_sites: List[SiteEvaluation] = []
    competitor_labels: List[str] = []
    for i, (name, lp, others) in enumerate(competitor_configs, start=2):
        status_area.markdown(f"**({i}/{total})** {name} を分析中")
        site = build_site_from_urls(lp, others, progress_callback=make_cb(name))
        competitor_sites.append(site)
        competitor_labels.append(name)
        progress.progress(i / total)

    status_area.success(f"✅ {total}サイトの分析完了")
    progress.empty()
    return own_site, competitor_sites, competitor_labels


def main():
    st.title("🩺 LP / サイト ヘルスチェッカー")
    st.caption(
        "自社と競合の比較対象ページを指定して、LP単体 + サイト全体（特徴/事例/料金/コンテンツ）を分析します。"
    )

    own_lp, own_others, competitor_configs, run = _site_inputs_sidebar()

    if not run:
        st.info("👈 サイドバーにURLを入力して「分析開始」を押してください。")
        with st.expander("📚 使い方"):
            st.markdown(
                """
                #### 入力のコツ
                - **LP URL（必須）**: 評価対象のメインLP。ホームページや特定の製品紹介ページなど。
                - **その他比較対象URL（任意）**: 事例ページ・特徴ページ・料金ページ・ブログ記事など、比較したいページのURLを 1行に1つずつ。
                - URLパス（`/cases/`, `/pricing/` など）から自動でカテゴリ判定します。判定できないURLは「未分類」として扱われます。

                #### 分析内容
                - **LP単体**: SEO・SNS・CV要素・コンテンツ量の13項目をチェック
                - **サイト全体**: カテゴリ別のページ数・コンテンツ総量を競合と比較
                - **改善提案**: 競合との数値ギャップ・実例・具体アクションを優先度順で表示
                """
            )
        return

    if not own_lp:
        st.error("自社サイトのLP URLを入力してください。")
        return

    own_site, competitor_sites_all, competitor_labels_all = _build_sites_with_progress(
        own_lp, own_others, competitor_configs
    )

    if not own_site.home_metrics.fetched_ok:
        st.error(f"自社LPの取得に失敗しました: {own_site.home_metrics.error}")
        return

    competitor_sites = []
    competitor_labels = []
    for site, label in zip(competitor_sites_all, competitor_labels_all):
        if site.home_metrics.fetched_ok:
            competitor_sites.append(site)
            competitor_labels.append(label)
        else:
            st.warning(f"{label} の取得失敗: {site.base_url} ({site.home_metrics.error})")

    own_metrics = own_site.home_metrics
    competitor_metrics = [s.home_metrics for s in competitor_sites]

    own_score, own_max, own_checks = score_lp(own_metrics)
    competitor_results = []
    for cm in competitor_metrics:
        cs, cmax, cchecks = score_lp(cm)
        competitor_results.append((cm, cs, cmax, cchecks))
    competitor_checks_list = [r[3] for r in competitor_results]

    tab1, tab2, tab3, tab4 = st.tabs(
        ["📊 ヘルスチェック", "🗺️ サイト全体", "⚔️ 競合比較", "💡 改善提案"]
    )

    with tab1:
        st.subheader("自社LP ヘルスチェック")
        col1, col2, col3 = st.columns(3)
        with col1:
            score_rate = own_score / own_max * 100 if own_max > 0 else 0
            st.metric("総合スコア", f"{own_score} / {own_max}", f"{score_rate:.0f}点")
        with col2:
            passed = sum(1 for c in own_checks if c.passed)
            st.metric("合格項目", f"{passed} / {len(own_checks)}")
        with col3:
            st.metric("ステータス", f"HTTP {own_metrics.status_code}")
        st.divider()
        st.dataframe(_checks_to_df(own_checks), use_container_width=True, hide_index=True)
        with st.expander("取得した基本情報"):
            st.write({
                "URL": own_metrics.url,
                "title": own_metrics.title,
                "meta description": own_metrics.meta_description,
                "ページサイズ": f"{own_metrics.page_bytes:,} bytes",
                "本文文字数": f"{own_metrics.text_length:,} 文字",
            })

    with tab2:
        st.subheader("サイト全体: カテゴリ別ボリューム比較")
        if competitor_sites:
            st.dataframe(
                _site_summary_table(own_site, competitor_sites, competitor_labels),
                use_container_width=True, hide_index=True,
            )
            st.divider()

        st.markdown("#### 自社サイトのページ内訳")
        own_eval = evaluate_site(own_site)
        for cat_key, cfg in CATEGORY_DEFS.items():
            stat = own_eval.category_stats[cat_key]
            with st.expander(
                f"{cfg['label']}: {stat['page_count']}ページ / 総 {stat['total_text']:,}文字",
                expanded=(stat['page_count'] > 0),
            ):
                if not stat["page_samples"]:
                    st.info("URLが指定されていない、または取得失敗です。")
                else:
                    df = pd.DataFrame([
                        {"URL": url, "title": title or "-", "本文文字数": f"{tl:,}"}
                        for url, title, tl in stat["page_samples"]
                    ])
                    st.dataframe(df, use_container_width=True, hide_index=True)

        if own_site.unclassified_input_urls:
            with st.expander(
                f"⚠️ 未分類のURL: {len(own_site.unclassified_input_urls)}件",
                expanded=False,
            ):
                st.caption(
                    "URLパスからカテゴリを判定できなかったため、サイト全体評価には含まれません。"
                    "判定対象のパターン例: `/cases/`, `/pricing/`, `/features/`, `/blog/` など"
                )
                for u in own_site.unclassified_input_urls:
                    st.markdown(f"- `{u}`")

        if competitor_sites:
            st.divider()
            st.markdown("#### 競合サイトのページ内訳")
            for label, ce_site in zip(competitor_labels, competitor_sites):
                with st.expander(f"📍 {label}（{ce_site.base_url}）", expanded=False):
                    ce_eval = evaluate_site(ce_site)
                    any_pages = False
                    for cat_key, cfg in CATEGORY_DEFS.items():
                        stat = ce_eval.category_stats[cat_key]
                        if stat["page_count"] == 0:
                            continue
                        any_pages = True
                        st.markdown(
                            f"**{cfg['label']}**: {stat['page_count']}ページ / "
                            f"総 {stat['total_text']:,}文字"
                        )
                        for url, title, tl in stat["page_samples"]:
                            st.markdown(f"- [{title or url}]({url}) （{tl:,}文字）")
                    if not any_pages:
                        st.info("LPのみ。サイト全体比較するには、その他比較対象URLを追加してください。")

    with tab3:
        st.subheader("LP単体の競合比較")
        if not competitor_results:
            st.info("競合サイトが分析できませんでした。")
        else:
            score_rows = [{
                "サイト": "自社",
                "URL": own_metrics.url,
                "スコア": own_score,
                "満点": own_max,
                "達成率": f"{own_score/own_max*100:.0f}%" if own_max else "-",
            }]
            for label, (cm, cs, cmax, _) in zip(competitor_labels, competitor_results):
                score_rows.append({
                    "サイト": label,
                    "URL": cm.url,
                    "スコア": cs,
                    "満点": cmax,
                    "達成率": f"{cs/cmax*100:.0f}%" if cmax else "-",
                })
            st.dataframe(pd.DataFrame(score_rows), use_container_width=True, hide_index=True)
            st.divider()
            st.markdown("**項目別の比較**")
            comp_df = _comparison_table(
                own_checks,
                [r[0] for r in competitor_results],
                competitor_checks_list,
                competitor_labels,
            )
            st.dataframe(comp_df, use_container_width=True, hide_index=True)

    with tab4:
        st.subheader("改善提案")
        lp_suggestions = (
            generate_detailed_suggestions(own_metrics, competitor_metrics)
            if competitor_metrics else []
        )
        site_suggestions = (
            generate_site_level_suggestions(own_site, competitor_sites)
            if competitor_sites else []
        )

        if not lp_suggestions and not site_suggestions:
            if competitor_sites:
                st.success("競合と比較しても致命的な差は見つかりませんでした。 🎉")
            else:
                st.info("競合サイトが分析できなかったため、競合比較ベースの提案は生成できません。")

        if lp_suggestions:
            st.markdown("### 🎯 LP単体の改善提案")
            st.caption(
                f"競合 {len(competitor_metrics)}社のLPと比較し {len(lp_suggestions)}件を抽出。"
            )
            for i, sug in enumerate(lp_suggestions, start=1):
                _render_suggestion(i, sug)
            st.divider()

        if site_suggestions:
            st.markdown("### 🗺️ サイト全体の改善提案")
            st.caption(
                f"カテゴリ別のページ数・コンテンツ量を競合と比較し {len(site_suggestions)}件を抽出。"
            )
            for i, sug in enumerate(site_suggestions, start=1):
                _render_suggestion(i, sug)


if __name__ == "__main__":
    main()
