<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 9263d140bda8c86e5fa53ba9f3bfefc81afca5f96827f28c917c99cd81f8e17d -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
![SwarmCNS (CNS) — AI コーディングエージェントの中枢神経系](../../docs/images/swarmcns-cover.png)

# SwarmCNS™ (CNS): Fair Source・Git ネイティブの AI エージェント中枢神経系

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

どのコーディングエージェントでも *「card this in your CNS」* と伝えるだけ — **SwarmCNS™ (`CNS`)**（`pip install swarmcns`、CLI: `cns` / `swarmcns`）は、チャットや IDE、マシンをまたいで既に利用中の AI コーディングエージェントをプレーンな Git ファイルで接続します。モデルと IDE が**脳**なら、SwarmCNS はそれらをつなぐ**中枢神経系（CNS）**——永続**メモリ**、リアルタイムの**神経・感覚**、`$0` **安全反射**、そしてオプトインの**高次オーケストレーション**をクラウドサーバーなし・DB なし・API キー不要で実現します。

[クイックスタート](QUICKSTART.ja.md) · [インストールとプラグイン](../../docs/INSTALLATION.md) · [CLI リファレンス](../../docs/CLI_REFERENCE.md) · [ダッシュボードツアー](../../docs/DASHBOARD_TOUR.md) · [プラットフォーム構成図](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [比較マトリクス](../../docs/COMPARISON_MATRIX.md) · [ハンドブック（47 ガイド）](../../docs/handbooks/README.md) · [FAQ（112 問答）](../../docs/FAQ.md) · [セキュリティ](../../SECURITY.md) · [検証記録](../../docs/VERIFICATION.md)

**X でフォロー:** **[@swarmcns](https://x.com/swarmcns)** · **[@novaspivack](https://x.com/novaspivack)** | **Star・登録・最新情報:** **[GitHub で Star](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai](https://updates.swarmcns.ai)**（[お知らせ Atom](https://updates.swarmcns.ai/feed.atom) · [リリース Atom](https://github.com/swarmcns/swarmcns/releases.atom) · [Discussions](https://github.com/swarmcns/swarmcns/discussions)）

*言語: 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 **日本語** · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)* *（ダッシュボード UI はアラビア語・ヘブライ語 RTL を含む **14 言語**に対応）*

*AI コーディングエージェント向け: [`llms.txt`](../../llms.txt) で全体マップを一括参照できます。*

---

## ライブダッシュボード & ビジュアルツアー

ゼロ CDN のローカルダッシュボードを起動（`cns ui`、または 16 エピック収録の **Demo Project** 用に `python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766`）：

![SwarmCNS ライブダッシュボード概要](../../docs/images/dashboard-overview.png)

<table>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-kanban.png" alt="カンバンとカード操作">
      <br><b>カンバンとカード操作</b> — ドラッグ優先順位付け、ファイルスコープロック、ライブ操作。
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-board.png" alt="IDE 横断 Metaswarm ボードとプレゼンス">
      <br><b>IDE 横断 Metaswarm ボードとプレゼンス</b> — 複数 IDE セッション、予約、スレッド連携。
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-autopilot.png" alt="オプトイン Autopilot v2 とキルスイッチ">
      <br><b>オプトイン Autopilot v2 とキルスイッチ</b> — 境界付き自律ウェーブ、予算帯、<code>&lt;= 5s</code> 緊急停止。
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-knowledge.png" alt="ナレッジグラフと GraphRAG リコール">
      <br><b>ナレッジグラフと GraphRAG リコール</b> — 決定・仕様・コードを結ぶ 353 ノードの対話型グラフ。
    </td>
  </tr>
</table>

20 枚以上のスクリーンショットと詳細は **[ダッシュボードツアー（`docs/DASHBOARD_TOUR.md`）](../../docs/DASHBOARD_TOUR.md)** をご覧ください。

---

## なぜ SwarmCNS が必要なのか

Antigravity、Claude Code、Codex、Cursor の内蔵スウォームは一時的で単一チャット内に閉じ込められています。生体の**中枢神経系**のように、SwarmCNS は 4 つの層ですべてのエージェントを接続します：**メモリ**（チャットリセット後も残る Git ネイティブのエピック・カード・決定記録・ローカル GraphRAG）、**神経・感覚**（IDE 横断 Metaswarm ボード、アトミックロック、X・メール・CRM・サポートを監視する外部ボット）、**`$0` 安全反射**（決定論的リフレックス、Layer 0.5 AI 憲法、停滞/ループ遮断、毒カード隔離、`<= 5s` キルスイッチ、オプトイン `$0` セルフハウスキーピング）、そして**オプトイン高次オーケストレーション**（Autopilot v2、専門チーム＆ペルソナ、合成可能ワークフロー、弁証法パネル / Crucibles、純 YAML ブループリント、FinOps — 有効化するまで儀式ゼロの軽量コア）。

これらがマルチエージェント開発の 7 つの実課題を根本解決します：

- **コンテキスト腐敗とセッション記憶喪失：** リセットや圧縮で設計判断や制約が消失 — `DECISIONS.md`、GraphRAG `cns recall`、`cns rewind` 負の記憶を Git に永続化します。
- **エージェント衝突とブランチ/ワークツリー漂流：** 並列セッションのファイル上書きを、アトミックなカード取得、同一作業ツリー内 `owns_paths` の標準厳格拒否（さらに `strict_path_locks: true` / `--strict-paths` で別ワークツリー間の重複も厳格拒否）、連携ワークツリー、`ForkedSessionError` フェンスで事前に阻止します。
- **未検証の「完了」宣言：** 編集後にテストを再実行せず完了主張 — `Owned Files SHA-256` 検証レシート、ブラインド Holdout、`Writer != Auditor` クロスモデル監査を必須化します。
- **暴走コストと無言スタックループ：** 無限リトライや途中停止でのトークン浪費を、再試行ブレーカー、予算上限、毒カード隔離、停滞ウォッチドッグで自動停止します。
- **クラウド DB と単一ベンダー IDE ロックイン：** SaaS や単一ツールに閉じ込めず、サーバー・DB・API キー不要のプレーン Git ファイルで 100% 完結します。
- **記憶を共有しない孤立した外部ボット：** X・メール・CRM・サポートボットの入力を、隔離されたインテークストリームと構造化ハンドオフに統合します。
- **人間管理の安全ガードレール欠如：** エージェント改変不可の `Layer 0.5` AI 憲法、`<= 5s` グローバルキルスイッチ、フェイルクローズな `PRIV-06` ローカルプライバシーを強制します。

ホステッドファクトリーや他フレームワークとの比較は **[比較マトリクス（`docs/COMPARISON_MATRIX.md`）](../../docs/COMPARISON_MATRIX.md)** をご覧ください。

---

## 画期的な機能

- **プレーン Git での IDE 横断 Metaswarm とアンビエント発見：** Claude Code、Codex、Antigravity、Cursor（Grok Build）、Gemini CLI、OpenClaw を同一リポジトリで安全に協調し、**アンビエント横断発見**・編集前重複調停・単一スポークスパーソン仲裁（`cns ambient`）を提供 — サーバー・DB・API キー不要（[ローカル Metaswarm ハンドブック](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)）。
- **形式検証とライブテストラボによる実証：** 20〜50 エージェントを同時に投入し、意図的に停滞・ロック競合・毒カード・ウェーブ途中キルスイッチを注入しても、**クレーム損失ゼロ・状態破損ゼロ・`<= 5s` 強制停止・`<40ms` p95 遅延**を維持しました（Autopilot テストラボ `8/8` スイート、`cns sim-lab`）。背後にはプロンプト任せではない数学的証明があります：**`78` 個の `sorry` ゼロ Lean 4 モジュール（`863` 定理）**、**`13` 個の TLA+ モデル（`26` 構成・`299万+` 状態）**、`<1s` AST ラチェット（[docs/VERIFICATION.md](../../docs/VERIFICATION.md)）。
- **単一オーケストレーター・チェーン、永続フォローオン台帳＆オプトイン・オーケストレーション：** ソロ開発は儀式ゼロのまま、単一オーケストレーターチャットから複数ストリームの**バックグラウンド・スウォームチェーン**（`cns chain`）を実行し、チャット・14 言語ダッシュボード・**Autopilot v2** を横断する取りこぼしゼロの**フォローオン台帳**（`cns followon`）を追跡可能。**`13` 専門ペルソナ**、**`5` チーム**、**合成可能ワークフロー**（`/cns-flow`）、**弁証法パネル**（`/cns-panel`）、**純 YAML ブループリント**（`24` ループ：`19` エンジニアリング + `5` 業種別 / `28` テンプレート）、**Layer 0.5 AI 憲法**、リモート Git CAS リース、`$0` **セルフハウスキーピング**（`cns housekeep`）も備えています（[自律ライフサイクルハンドブック](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)）。
- **ローカル GraphRAG リコール、`<100ms` 検索＆ローカル戦略ブリーフ：** ローカル SQLite FTS5 + Personalized PageRank（`cns recall`）、高速カード検索（`cns find`）、およびプル型のローカル専用**戦略ダイジェスト**（`cns digest --strategy`）で過去の修正・決定・矛盾を即座に検索できます（[ナレッジファクトリーハンドブック](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)）。
- **コード領域を超える外部ボット・マルチストリーム＆OpenAPI 3.x ハブ：** `cns_routing.yaml`、`cns_intake_add` / `cns_intake_resolve`、標準ドライランの**ガバナンス付き OpenAPI 3.x ブリッジ**（`cns openapi`）、署名付き Webhook で X・メール・CRM・サポートを隔離ワークフローへ統合（[外部ボットハンドブック](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)）。
- **14 言語オフラインダッシュボード・FinOps・精鋭 MCP/ACP：** ゼロ CDN UI（`2,731` UI キー × `14` ロケール［アラビア語/ヘブライ語 RTL 対応］、路線図、チェーン＆フォローオン・コックピット、ナレッジグラフ＆網羅率レポート、アンビエント競合リゾルバ、アップストリームドリフト・レーダー）、実測カード単価 FinOps、`cns_extensions` SPI、`cns acp serve`、**`86` MCP ツール**（標準 `core` `20` ツール）（[Chief of Staff MCP ハンドブック](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)）。
- **ゼロトラストプライバシー（`PRIV-06`）と Fair Source の自由：** 4 つのリポジトリプライバシー姿勢、OCI サンドボックス、`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge — **個人・研究・社内商用利用は 100% 無料**（[SECURITY.md](../../SECURITY.md) · [docs/LICENSING.md](../../docs/LICENSING.md)）。

---

## クイックスタート（60 秒）

macOS または Linux の **Git** と **Python 3.10+**（`PyYAML`）が必要です。

```sh
# 1. PyPI から SwarmCNS CLI と MCP サーバーをインストール
pip install swarmcns

# 2. Git リポジトリを初期化（安全・可逆セットアップ；標準は --profile light、必要に応じて --profile full）
cns init --repo .

# 3. カードの作成・取得・テスト検証・完了リリース
cns new S1-01 --epic specs/EPIC_001_APP --title "Implement auth"
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py
cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
cns release S1-01 --agent agent-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP

# 4. ローカルダッシュボードを起動（127.0.0.1 ループバック専用）
cns ui
```

または **[導入プロンプト](../../instructions/GET_STARTED_PROMPT.md)** をエージェントに貼り付けてください（事前検証には **[ドライランプロンプト](../../instructions/DRY_RUN_PROMPT.md)**）。詳細は **[QUICKSTART](QUICKSTART.ja.md)** と **[docs/INSTALLATION.md](../../docs/INSTALLATION.md)** を参照してください。

**対応ツール:** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · Nous Research Hermes · LangGraph · CrewAI · Google ADK · OpenAI Agents SDK · PydanticAI · あらゆる MCP / ACP クライアント。

---

## SwarmCNS の活用スタイル

**標準は軽量コア** —— Level 0 のプレーン Git カード（`new` → `claim` → `verify` → `release`）から始め、チーム・ワークフロー・パネル・Autopilot・ハウスキーピングはすべて 100% オプトインです：

- **ソロ開発者:** 儀式ゼロの Git カード、永続 `DECISIONS.md`、ワークツリー、`cns rewind` 負の記憶でリセット時も文脈を保持（[ユーザーガイド](../../docs/USER_GUIDE.md) · [ワークツリー＆`cns rewind` ハンドブック](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)）。
- **マルチ IDE Metaswarm:** Antigravity `/swarm`、Claude Code、Codex、Cursor、Gemini CLI、OpenClaw を同一リポジトリで並列実行（[ローカル Metaswarm ハンドブック](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [セキュリティ](../../SECURITY.md)）。
- **チーム・ワークフロー・弁証法パネル・ブループリント（オプトイン）：** `5` チーム（`core_delivery`、`research_lab`、`product_discovery`、`program_governance`、`design_studio`）、`13` ペルソナ、有界再帰ワークフロー（`/cns-flow`）、ハイブリッド弁証法パネル（`/cns-panel`）、`24` 個の純 YAML ブループリント（`19` エンジニアリング + `5` 業種別スターターループ）を自在に組み合わせ（[ワークフロー＆パネルハンドブック](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)）。
- **外部ボットハブ（コード以外も対応）:** 書き込み専用 `inbox_only` MCP（`cns_intake_add` / `cns_intake_resolve`）で X・メール・CRM・サポートを隔離ストリームへ集約（[外部ボットハンドブック](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [インボックス＆メールブリッジ](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)）。
- **オプトイン Autopilot v2 & `$0` セルフハウスキーピング:** 自律レベル 0–5 で `cns dispatch`（`/cns-autopilot`、`cns autopilot report`、`cns_autopilot_report`）を稼働し、`Layer 0.5` 憲法・`<= 5s` 停止・`$0` `cns housekeep` で統制。**[Advanced Test Lab](../../examples/advanced-test-lab/README.md)**（`python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json`）で `$0` 安全試行が可能（[自律ライフサイクルハンドブック](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)）。

### 自律レベルを選択（Levels 0–5）

| レベル | モード | 主なエントリーポイント | 主なガードレール |
| :--- | :--- | :--- | :--- |
| **0–1** | **ソロ Git メモリ & ガイド付きキュー** | `cns new` → `claim` → `verify` → `release`、`/cns-next` | 儀式ゼロ、POSIX `flock`、SHA-256 レシート |
| **2** | **協調スウォーム・チーム & パネル** | `/swarm`、`/cns-flow`、`/cns-panel`、`cns teams` | 重複なし `owns_paths`、`13` ペルソナ（`can_edit_code: false`）、`awaiting: human` |
| **3–4** | **Autopilot カナリア & 境界付き多ウェーブ** | `/cns-autopilot dry-run` → `start --once` / `--profile engineer` | 分離ワークツリー、予算上限、`Writer != Auditor`、`<= 5s` 緊急停止 |
| **5** | **リフレックス駆動の連続 Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` 憲法、`DEC-*` ブロック、因果ロールバック、`L4` 人間専用壁 |

---

## プラットフォーム機能一覧

| 機能領域 | SwarmCNS が提供する価値 | 詳細 |
| :--- | :--- | :--- |
| **形式検証とライブテストラボ** | **78 Lean 4 モジュール**（`683` 公開 / `863` 総定理、`0 sorry`）、**13 TLA+ モデル**（`26` 構成、`299万+` 状態）、`<1s` AST ラチェット、`$0` **Autopilot テストラボ**（`8/8` スイート、`36/36` チェック、`cns sim-lab`）、**20–50 エージェント規模テスト**（二重取得 `0`、破損 `0`、欠損 `0`、`p95 <= 36ms`）。 | [docs/VERIFICATION.md](../../docs/VERIFICATION.md) · [形式検証ハンドブック](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |
| **ネイティブ MCP & ACP サーバー** | ゼロ依存 `stdio` / ループバック HTTP MCP（**`6` 権限プロファイル・`86` ツール**: 標準 `core` `20`、`readonly` `43`、`owner_readonly` `43`、`inbox_only` `2`、`cos` `84`、`full` `86`）、`16` `--client` プリセット、エージェントフレームワークレシピ（`LangGraph`、`CrewAI`、`Google ADK`、`OpenAI Agents SDK`）、ネイティブ `cns acp serve`。 | [Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [MCP プロファイル](../../docs/CLI_REFERENCE.md#least-privilege-mcp-profiles--tool-tiers) |
| **公式 IDE プラグインと安全アップグレード** | **10 IDE エコシステム**＆**6 マーケットプレイス**対応の非競合 **3 層構成**（`17` `/cns*` コマンド、`18` スキル、常駐コンテキスト消費ゼロ）と `<5s` `--upgrade`。 | [docs/INSTALLATION.md](../../docs/INSTALLATION.md) · [IDE プラグインハンドブック](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| **ローカル GraphRAG リコール＆高速検索** | `0o600` SQLite FTS5 + 2 ホップグラフ検索（`cns recall`）と `cns find`、`<100ms` 遅延増分更新と `PRIV-06` プライバシー分離。 | [ナレッジファクトリー](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [リコールハンドブック](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) |
| **モジュール・ブループリント & SPI** | 軽量コア（`PyYAML` + 標準ライブラリのみ）＋ `8` オプトインモジュール、`28` テンプレート、`24` ブループリント（`19` エンジニアリング + `5` 業種別）、`13` ペルソナ、`5` チーム、`4` ワークフロー、`47` 冊の運用ハンドブック。 | [構成図](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [47 ハンドブック](../../docs/handbooks/README.md) |

---

## `v2.5.2` の新機能

- **プライベート参照チェックの強化と、より安全なプライバシー／監査ゲート（`v2.5.2`）：** カードのすべての関連フィールドでプライベートなカードやエピックへの参照を検査し、プライベート ID を正確に照合し、CI ログではプライベート ID の代わりに短い `private-ref:` コードを表示します。読み取れない設定ファイルや切り詰められた・浅い Git 履歴はブロックされ、Git フックはコミット／プッシュする内容そのものを検査します。さらに `age` 鍵のマスキング強化、未知の公開範囲値の厳格な扱い、信頼できるシステムパス（NixOS・Linuxbrew を含む）のみからの `ssh-keygen` 解決を行います（[`CHANGELOG.md#252--2026-12-18`](../../CHANGELOG.md#252--2026-12-18)）。

### 最近のリリース

- **ネイティブ OpenCode ライフサイクルフック、FinOps キャッシュヒット率＆自動帰属、オプトイン自動取り込み＆常駐ダッシュボードサービス（`v2.5.1`）：** ゼロ依存 TypeScript OpenCode プラグイン（`plugins/opencode-swarmcns/cns.ts`、`scripts/install_plugin.py --target opencode` で導入、`tool.execute.before` カードガード・リアルタイム `.cns-board/` 指令＆フォローオン注入・`cns doctor` `DOC-10`・`cns verify-repo` 監査）を追加。Antigravity・Claude Code・Codex 向けの正確なプロンプトキャッシュヒット率（`cns usage leaderboard --json`＋14 言語ダッシュボード KPI／列、`2,731` キー）、IDE セッション自動帰属、`gemini-4-hydrogen-tiered-high` 等の階層 Gemini 4 単価、初期値 OFF の **Auto-Import IDE Costs** 設定、ループバック限定 `cns site service install|uninstall|status|restart`（`launchd`/`systemd --user`、`~/.cns` 更新時の自動再起動）およびリモート転送 IP 固定・モバイルヘッダー改善を搭載しました（[`CHANGELOG.md#251--2026-12-17`](../../CHANGELOG.md#251--2026-12-17)）。

- **オプトイン・ゼロノイズのアップストリームドリフト・レーダー＆段階的自動メンテナンス（`v2.5.0`）：** ゼロ依存の外部 CLI・MCP 仕様・IDE 統合・SDK アダプターをオプトイン（初期値 OFF）で監視し、通常のリリースノイズを除去して破壊的変更・プロトコル・セキュリティ上のドリフトのみを重複排除されたインボックスアラートとして起票します。利用リポジトリを厳格なコア境界および Lean 4（`78` モジュール / `683` 公開 / `863` 総定理）ゲートで保護しつつ、`report_only`・`approve_pr`・オプトイン `autopilot_patch` モードを提供し、週次分離 Live-SDK Canary CI（`LangGraph`・`CrewAI`・`Google ADK`・`OpenAI Agents SDK`）、読み取り専用 `cns_upstream_status` MCP ツール（全 `86` ツール、`core=20` 維持）、14 言語ダッシュボードのレーダー制御を追加、Ubuntu CI の信頼性も向上させました（[`CHANGELOG.md#250--2026-12-16`](../../CHANGELOG.md#250--2026-12-16) · [アップストリームドリフト・レーダーハンドブック](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)）。

- **コミュニティ改善 — MCP `cns_claim` 重複警告、`strict_path_locks` ドキュメント強化 & 出力 `source_id` スタンプ（`v2.4.1`）：** 別 worktree 間のパス重複や共有追記パスの警告を MCP `cns_claim` および CLI `cns claim --json` 応答に直接表示し、`strict_path_locks: true` を明記、出力アーティファクトへの `PRIV-06` 安全な `source_id` スタンプ付与と macOS CI 高速化を実施しました（[`CHANGELOG.md#241--2026-12-16`](../../CHANGELOG.md#241--2026-12-16)）。

- **二段階プリフライト整合ゲート・軽量導入・スウォーム使い勝手・エージェント相互運用・ローカル Devcontainer QA（`v2.4.0`）：** `<200ms` のクロスエピック整合性チェック（`cns preflight` / MCP `cns_preflight_check`、全 `85` MCP ツール、`core=20` 維持）、軽量/フル導入プロファイル（`cns init --profile light|full`、`cns upgrade-profile`、静かで非表示にできる `cns hints`）、日次活動・来歴ツール（`cns today`、`cns find --since`、`cns knowledge coverage`、来歴重み付けリコール、リクレーム差分トリアージ、`reads_paths` + オプトイン `cns stale --rerun`、CoW ワークツリーシード、`shared_additive_paths` + マージドライバーフック、リベース中ウェイクガード）、ゼロコア依存の **LangGraph・CrewAI・Google ADK・OpenAI Agents SDK** レシピ（[examples/integrations/agent-frameworks/](../../examples/integrations/agent-frameworks/README.md)）、一時的なローカル Docker/Colima Devcontainer QA（`cns qa-gate devcontainer`）、および `4` つの新 Lean 4 証明行列（`77` モジュール / `674` 公開 / `854` 総定理、`0 sorry`）を追加（[`CHANGELOG.md#240--2026-12-16`](../../CHANGELOG.md#240--2026-12-16)）。
- **実用確認型 Hebbian GraphRAG トラバーサル強化（`v2.3.3`）：** 検索結果だけの自己強化エコーチェンバーを廃止し、真の共活性化と実利用確認へ刷新。クエリ時の強化は直接ヒットしたアンカー間ブリッジのみに限定し、未訪問ネイバーは 15 分間の `PRIV-06` 分離露出ウィンドウで待機して実際に開かれたとき（`cns brief`、MCP `cns_card_read`、Dashboard `/api/doc`）やリリース時に引用されたとき（`cns release --status done`）のみ確定強化します。内部アンカー専用ヘルパーには `reinforce=False` を渡し、64 状態の信号ゲートを Lean 4 で形式検証済み（[`CHANGELOG.md#233--2026-12-16`](../../CHANGELOG.md#233--2026-12-16)）。
- **統合 Next-Batch 監査、下書き vs レビュー済み作業ノート＆ダッシュボード更新バナー（`v2.3.2`）：** `cns next`（または `cns_next_batch` MCP）を実行し、隔離インテーク・簡易登録カード・未完了フォローオン・クローズアウト・下書き・実行可能タスクを横断する `$0` リポジトリ全体のトリアージバッチ（`tier1`/`tier2`/`tier3` Autopilot ポリシー階層対応）を取得。`cns new --draft`、`cns review`、`cns recall --reviewed-only` で未レビューのエージェント作業ノートを識別し、全 14 言語ダッシュボード（`2,634` キー）でオフライン対応の非表示可能な **What's New** バナーと **Experiments** ハードウェアプラットフォームフィルタを表示（[`CHANGELOG.md#232--2026-12-15`](../../CHANGELOG.md#232--2026-12-15)）。

- **待機・計画中 vs 実行中の明確化、自動フォローオン収集＆モバイル改善（`v2.3.1`）：** アンビエントピアを `[running:<card>]` / `[editing:<paths>]` / `[idle]` と `(R running, E editing)` 件数で分類し、CLI・`cns top`・14 言語ダッシュボードにエピックの `execution_state`（`planned | idle | running | blocked | complete`）を表示。`$0` の `Stop` フック＋`<50ms` `PreInvocation` スイーパー＋`cns release --followon` で対話チャットのフォローオンを機械収集し、モバイル表示時の `#boardChainsFollowonsPanel` 下部余白を調整（[`CHANGELOG.md#231--2026-12-15`](../../CHANGELOG.md#231--2026-12-15)）。
- **単一オーケストレーター・バックグラウンド・スウォームチェーン、永続フォローオン台帳＆Hebbian GraphRAG（`v2.3.0`）：** 単一オーケストレーターチャットから宣言型マルチストリーム・チェーン（`cns chain`）を実行し、チャット・14 言語ダッシュボード・Autopilot v2 全体で取りこぼしゼロの `cns followon` 記録を追跡。プライバシー分離された Hebbian 学習と `0.20` 減衰下限により頻繁に辿る GraphRAG 経路を強化（`cns recall`）し、`5` 種の業種別ブループリントで非エンジニアリング・リポジトリを立ち上げ、ローカル専用 `$0` 戦略ブリーフ（`cns digest --strategy`）を取得し、`70` Lean 4 モジュール / `13` TLA+ モデルで検証（[`CHANGELOG.md#230--2026-12-14`](../../CHANGELOG.md#230--2026-12-14)）。
- **ドッグフーディング強化・アトミック自動 ID・`core` MCP への `cns_card_status` 追加・`cns status --reopen`（`v2.2.4`）：** 同時実行対応 `--auto-id` ロック、非プライベートストリーム向けのプライバシー専用ピンハッシュ、統一 `--epic` 解決、`cns find --stream` v3 インデックス、`20` ツール `core` MCP への `cns_card_status` 追加、1 コマンド再開 `cns status <ID> todo --reopen`（[`CHANGELOG.md#224--2026-12-14`](../../CHANGELOG.md#224--2026-12-14)）。
- **アンビエント横断発見＆ガバナンス付き OpenAPI 3.x ブリッジ（`v2.2.3`）：** ソロ時は無音、複数 IDE 間の重複編集調停（`cns_edit_guard.py`）、単一スポークスパーソン選出（`cns ambient`）、14 言語ダッシュボード回答 UI、標準ドライラン REST 連携（`cns openapi`）（[`CHANGELOG.md#223--2026-12-14`](../../CHANGELOG.md#223--2026-12-14)）。
- **ゼロロス `README.md` 再設計 & `llms.txt`（`v2.2.2`）：** `docs/CLI_REFERENCE.md`、`docs/DASHBOARD_TOUR.md`、統合版 `docs/INSTALLATION.md`、ルート [`llms.txt`](../../llms.txt)、7 言語 `docs/i18n/README.*.md` 同期を整備（[`CHANGELOG.md#222--2026-12-13`](../../CHANGELOG.md#222--2026-12-13)）。
- **オプトイン `$0` セルフハウスキーピング＆Autopilot v2.2（`v2.2.0`–`v2.2.1`）：** `576` 状態の Lean 4 ゲート付き自動整理（`cns housekeep`）、`$0` 定期ダイジェスト（`cns autopilot report`）、4 段階エスカレーション、リモート Git CAS リース、自律レベル 0–5（[`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)）。
- **最新情報を受け取る（`updates.swarmcns.ai`）：** **[https://updates.swarmcns.ai](https://updates.swarmcns.ai)** で登録・Atom 購読、または **[CHANGELOG.md](../../CHANGELOG.md)** で全履歴を確認できます。

---

## 基本 CLI（日常の 6 コマンド）

| コマンド | 目的 |
| :--- | :--- |
| `cns ready --epic specs/EPIC_001_APP` | 依存関係がすべて完了した待機カードを表示 |
| `cns claim S1-01 --agent a1 --epic specs/EPIC_001_APP --owns-paths src/a.py` | カードをアトミックにロックし担当パスを宣言 |
| `cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` | 改ざん検知可能な SHA-256 検証レシートを記録 |
| `cns release S1-01 --agent a1 --status done --note "Tests green" --epic specs/EPIC_001_APP` | ロックを解放して完了を確定 |
| `cns recall "auth token" --limit 8` / `cns digest --strategy` | ローカル GraphRAG メモリ検索またはローカル専用戦略ブリーフ生成 |
| `cns chain status` / `cns followon list` / `cns doctor` | バックグラウンドチェーン、フォローオン台帳、または `DOC-01`..`DOC-21` 診断 |
| `cns upstream status` / `cns upstream check --dry-run` | オプトインの外部エコシステム監視をノイズなしで点検 |

```sh
# 4 コマンドの日次エージェントループ（ライブ UI は `cns ui`）
cns ready --epic specs/EPIC_001_APP
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
cns release S1-01 --agent agent-1 --status done --note "Tests green" --epic specs/EPIC_001_APP
cns checkpoint --epic specs/EPIC_001_APP

# 単一オーケストレーターチェーン・永続フォローオン・ローカル戦略ブリーフ・任意アップストリームレーダー
cns chain status
cns followon list
cns digest --strategy
cns upstream status
```

全サブコマンド、Metaswarm ボード、サンドボックス、MCP オプションは **[CLI リファレンス（`docs/CLI_REFERENCE.md`）](../../docs/CLI_REFERENCE.md)** を参照してください。

---

## Fair Source ライセンス・開発の経緯・コミュニティ

### Fair Source ライセンス（`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge）

- **個人・学術・研究・企業内利用は 100% 無料：** 個人・スタートアップ・エンタープライズを問わず、社内や個人リポジトリで自由に利用可能（`FSL-1.1-Apache-2.0`、`Copyright (c) 2026 Nova Spivack`）。2 年後に自動で **`Apache-2.0`** へ移行します（[LICENSE](../../LICENSE) · [ライセンスガイド（`docs/LICENSING.md`）](../../docs/LICENSING.md)）。
- **`Apache-2.0` エッジコンポーネント：** CI Action（`actions/cns-proof-check/`）、IDE プラグイン（`plugins/`）、スキル、CI テンプレート（`examples/ci/`）は **`Apache-2.0`** です。*（旧称 `novaspivack/eos` の `<= v1.10.x` リリースは `AGPL-3.0-only` のままです。商用 OEM/ホステッドライセンスは **[support@swarmcns.ai](mailto:support@swarmcns.ai)** までご相談ください。）*
- **運用境界：** ローカル Git ネイティブの制御プレーンであり、単一ファイル書き込みは POSIX `flock` + `fsync` によりクラッシュ耐性があり、マルチファイルチェックポイントは協調シングルライター更新です。ローカルダッシュボードはループバック（`127.0.0.1` / `localhost` / `::1`）のみにバインドし、`--writable` 指定時以外は読み取り専用で動作します（[Architecture](../../docs/ARCHITECTURE.md) · [Security Model](../../SECURITY.md)）。

### 開発の経緯とマルチエージェント開発実績

SwarmCNS は Cursor、Claude Code、Codex、Antigravity を横断して約 **1,500 万行のエージェントコード**を書いた実践から生まれ、その後 SwarmCNS 自身を用いたマルチ IDE Metaswarm で開発されています。**Nova Spivack** によって創設・維持され、以下のエージェントと協働して構築されました：

1. **Antigravity** — `v0.1` から `v2.5.2` までコア Git-native CLI、MCP サーバー、ダッシュボード、モジュール、形式検証群を牽引した主構築エージェント兼 Metaswarm オーケストレーター。
2. **Claude Code** — IDE 横断共同開発、Theory & Reasoning モジュール、マルチセッション検証。
3. **Codex** — IDE 横断協調テスト、CLI 洗練、コードレビュー。
4. **Grok Build（旧 Cursor）** — IDE 横断協調テスト、ワークスペース統合、UI 改善。

### 貢献・セキュリティ・コミュニティ

- **貢献とセキュリティ報告：** PR は **[CONTRIBUTING.md](../../CONTRIBUTING.md)** と **[CLA.md](../../CLA.md)** に沿って歓迎します。脆弱性や個別サポートは **[support@swarmcns.ai](mailto:support@swarmcns.ai)** へご連絡ください（[SECURITY.md](../../SECURITY.md)）。
- **Star・登録・ディスカッション：** **[リポジトリに Star](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai で登録](https://updates.swarmcns.ai)** · **[GitHub Discussions に参加](https://github.com/swarmcns/swarmcns/discussions)**。
