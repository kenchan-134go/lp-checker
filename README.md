# LP ヘルスチェッカー

自社LPと競合LPを比較し、SEO・コンバージョン要素のスコアと改善ポイントを表示するStreamlitアプリ。

## チェック項目

- **SEO**: title / meta description / h1 / canonical / JSON-LD
- **SNS**: OGPタグ / Twitter Card
- **基本要件**: HTTPS / viewport / 画像 alt 率
- **コンバージョン**: CTA要素数 / フォーム数
- **コンテンツ**: 本文文字数

## ローカル起動

```bash
cd /Users/ken.shinomiya/lp-checker
source venv/bin/activate
streamlit run app.py
```

ブラウザで http://localhost:8501 が開きます。

## Streamlit Community Cloud で無料公開する手順

### 1. GitHub にリポジトリを作成

GitHub で新規リポジトリ（例: `lp-checker`）を作成。

### 2. ローカルから push

```bash
cd /Users/ken.shinomiya/lp-checker
git init
git add app.py analyzer.py scoring.py requirements.txt README.md .gitignore
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<your-username>/lp-checker.git
git push -u origin main
```

### 3. Streamlit Community Cloud にデプロイ

1. https://share.streamlit.io にアクセスし GitHub でサインイン
2. 「New app」をクリック
3. Repository: 作成したリポジトリを選択
4. Branch: `main`
5. Main file path: `app.py`
6. 「Deploy!」をクリック

数分でビルドが完了し、`https://<your-app>.streamlit.app` のURLで公開されます。

## ファイル構成

```
lp-checker/
├── app.py            # Streamlit UI (画面)
├── analyzer.py       # LPのHTMLを取得・解析する
├── scoring.py        # 各指標をスコア化、競合と比較する
├── requirements.txt  # 依存パッケージ
├── README.md
└── .gitignore
```

## 注意事項

- JavaScriptで動的に描画されるLPは、サーバーから返るHTMLしか見ないため一部要素を取得できないことがあります。
- アクセスする際は対象サイトの利用規約・robots.txtを確認してください。
