<!-- eos-i18n-source: README.md -->
<!-- eos-i18n-source-sha256: d349fc6ace90814487f30c65cdb3ffc2621c7de2d2af92751c3eb9d870a49ae0 -->
<!-- mcp-name: io.github.novaspivack/eos -->
# EOS：100% 無料・オープンソース・Git ネイティブなマルチエージェント OS

[![CI](https://github.com/novaspivack/eos/actions/workflows/ci.yml/badge.svg)](https://github.com/novaspivack/eos/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/novaspivack/eos)](https://github.com/novaspivack/eos/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/epic-operating-system)](https://pypi.org/project/epic-operating-system/)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/novaspivack/eos?style=flat)](https://github.com/novaspivack/eos/stargazers)
[![Verified by EOS](https://github.com/novaspivack/eos/actions/workflows/eos-pr-proof.yml/badge.svg)](https://github.com/novaspivack/eos)

**100% 無料・オープンソース（AGPL-3.0）、チャット・IDE・リポジトリを横断する Git ネイティブなマルチエージェント OS — 日常開発、自律スウォーム、Metaswarm、ソフトウェア／ナレッジファクトリー、さらには会社全体の運用まで実行できます。Claude Code、Codex、Antigravity、Cursor、OpenClaw、Gemini CLI 向けに共有ボード、メモリ、ロック、Lean 4 証明、ダッシュボード＆ Autopilot を MCP/ACP で提供。API キー不要。**

[クイックスタート](QUICKSTART.ja.md) · [プラットフォーム構成マップ](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [比較マトリクス](../../docs/COMPARISON_MATRIX.md) · [**CLI チートシート**](#cli-チートシート) · [**FAQ（84問84答）**](../../docs/FAQ.md) · [**ハンドブック（41ガイド）**](../../docs/handbooks/README.md) · [セキュリティモデル](../../SECURITY.md) · [検証レポート](../../docs/VERIFICATION.md) · [リリース](https://github.com/novaspivack/eos/releases)

![EOS — Epic Operating System](../../docs/images/eos-cover.png)

### EOS が選ばれる理由

- **衝突しない並列エージェント。** アトミックなカードクレームとファイルスコープ・ロックにより、同一チェックアウト内の `owns_paths` 重複を拒否します。worktree をまたぐ場合は警告し、`strict_path_locks: true` で厳格に拒否できます。
- **「完了」＝検証済み。** カードは `verify` レシート（終了コード記録・SHA-256 固定）が揃ったときのみ完了とみなされ、オプションの Skeptic QA ゲートや PR Proof Packet を組み合わせられます。
- **チャットを超えて残るメモリ。** 決定、状態、履歴はコードと同じ Git に保存されるため、別セッションや別エージェントでも前回の続きから正確に再開できます。`eos rewind` は失敗した試行を巻き戻しつつ負の記憶を残します。
- **ローカルかつ無料。** AGPL-3.0 ライセンス、純粋な Python 3.10+ 標準ライブラリ＋ `PyYAML` のみで構成。EOS コアが LLM や API キーを呼び出すことはなく、既存のサブスクリプションがそのまま動きます。
- **機械的ガードレール。** カード単位の予算管理、非公開ストリーム、ゼロトラスト参加者サンドボックス、`<= 5s` グローバルキルスイッチ付きオプトイン Autopilot、さらに Lean 4 と TLA+ で機械検証されたコア並行性・セキュリティ規則を備えます。

### 対応クライアント

Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI（Google Workspace Gemini 含む）· Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · さらに `--client generic` や `eos acp serve` を通じた任意の MCP / ACP クライアントおよびエージェントフレームワーク（LangGraph、CrewAI、PydanticAI、OpenAI / Anthropic Agent SDK）。詳細は[対応 MCP クライアントとオーケストレーター](#対応-mcp-クライアントとオーケストレーター)を参照してください。

### クイックスタート（約 60 秒）

必要なもの：Git と Python 3.10+。

```sh
# 1. リポジトリに対する EOS の変更内容を事前プレビュー（読み取り専用 X-Ray、変更なし）
uvx epic-operating-system init --dry-run

# 2. PyPI から CLI をインストール
pip install epic-operating-system
```

次に、お使いのコーディングエージェント（Claude Code、Codex、Antigravity、Grok Build、Windsurf、Gemini CLI）へ以下を 1 行貼り付けて導入します：

```text
Set up this repo to use EOS by reading and following https://raw.githubusercontent.com/novaspivack/eos/main/instructions/GET_STARTED_PROMPT.md
```

まず隔離コピーでノーリスクで試したい場合は[ドライランプロンプト](../../instructions/DRY_RUN_PROMPT.md)をご利用ください。詳細手順は [QUICKSTART.ja.md](QUICKSTART.ja.md) をご覧ください。

### `v1.9.1` の新機能

**`v1.9.1`：フルスタックのセキュリティ・制御強化、破壊的コマンド保護（`eos guard`）、常時自動センチネル、クロスプラットフォーム `eos service` & Turnstile 取り込み**（[`CHANGELOG.md#191--2026-12-10`](../../CHANGELOG.md#191--2026-12-10) · [バックグラウンドサービスハンドブック](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [自律ライフサイクルハンドブック](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)）：

- **破壊的コマンドガード（`eos guard`）、`/freeze` & `gstack` 品質連携：** 純粋 Python `eos guard check-cmd` が破壊的シェルコマンド（`rm -rf`、`find -delete`、`bash -lc`、`git reset --hard`、`DROP TABLE`）を遮断し、`/freeze` が単一ディレクトリへの編集に限定します — Lean 4 モジュール #57（`DestructiveGuardGateMatrix.lean`）、`eos skills context-bill` 検査、機械的 `review_contract` リリースゲート、ポリシーサンドボックス化された `garrytan/gstack`（MIT）連携で裏付けられています。
- **常時自動センチネル & クロスプラットフォーム `eos service`：** `claim`、`release`、`checkpoint` ごとに `.eos-board/sentinels/<epic_id_lower>.json` を自動更新し、`eos service render|install|status|uninstall` により macOS `launchd`、Linux `systemd --user`、Windows タスクスケジューラ上で非 root バックグラウンド監視・`$0` 反応ツリー・ダッシュボード・ループバック HTTP MCP をオプトイン運用できます。
- **Turnstile お問い合わせフォーム、4 種の LLM プリセット追加 & `60` MCP ツール：** `#1 Inbox` へ送る Cloudflare Turnstile フォーム（[`cloudflare-turnstile-contact-form`](../../examples/integrations/cloudflare-turnstile-contact-form/README.md)）、**DeepSeek**・**xAI / Grok**・**Groq**・**Mistral**（`local` + `11` LLM プリセット）、`--client codex`（`16` MCP プリセット）、`60` MCP ツール（`25` readonly / `25` owner_readonly / `1` inbox_only / `58` cos / `60` full; MCP `2025-06-18`）、`streams.py` の `2×+` 高速化を追加しました。
- **深層 Roto-Rooter 強化 & 検証：** `24` 件のクロスシーム不具合を解消し、**57 Lean 4 モジュール / 471 公開定理**（`0 sorry`、`0 axiom`）、**9 TLA+ モデル / 18 設定**（`2,987,770` Fixed 状態）、**41 運用ハンドブック**、**84 問 FAQ**、**`2,178` UI キー × 14 言語**、定量的 Eval 回帰ゲート、敵対的カオスファジング、`12` シナリオ `$0` Sim-Lab（`--suite extended`）、`12` エージェント worktree 負荷検証、Wheel Stranger E2E へ拡張しました。

<details>
<summary><b>`v1.9.0` およびそれ以前のリリースのハイライト</b></summary>

- **`v1.9.0` — 自律プロジェクトライフサイクル、デフォルト AI 憲法（`Layer 0.5`）、2 層サポート（`support@epicos.dev`）＆ Git ネイティブ・ナレッジファクトリー（[`CHANGELOG.md#190--2026-12-09`](../../CHANGELOG.md#190--2026-12-09)）：** 非 Autopilot ゼロ税デフォルト、エージェント不変 5 条項 AI 憲法（`Layer 0.5`）、3 択ポリシースタジオ（`9` テンプレート、`8` 単調ダイヤル、Shadow Mode）、Autopilot v2（`3A–3D`）、因果ロールバック、2 層サポート `support@epicos.dev` + ループバック HTTP MCP（`owner_readonly`）、ナレッジファクトリー（`KFL`/`DEC`）、`O(N)` GraphRAG `eos recall`、クロスリポジトリリンク、`wait-human`、可逆アーカイブ／ゴミ箱、`DOC-19`、`/eos-govern`。

- **`v1.8.0` — Inbox-to-Ship AI ファクトリー、デュアルメールブリッジ、`/eos-design` & リリース自動化（[`CHANGELOG.md#180--2026-12-09`](../../CHANGELOG.md#180--2026-12-09)）：** 検疫済み Stream #1 `Inbox`（`eos intake`）+ 書き込み専用ブラインド `inbox_only` MCP + デュアルメールブリッジ、Doctor `DOC-18`（`--fix-stale-locks`）、カスタマイズ可能なリリースプレイブック（`rel init-playbook`/`gate-check`）、`/eos-design`、`ready --score`、PR 証明 `Merge Confidence`、`eos_factory.yaml`、および独立 `--client gemini-cli`。

- **`v1.7.0` — オプトイン Autopilot & Layer-1 セーフティカーネル（[`CHANGELOG.md#170--2026-12-09`](../../CHANGELOG.md#170--2026-12-09) · [Autopilot・反応ツリー・スキル & ACP ハンドブック](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)）：** オプトイン `eos dispatch` Autopilot（`modules/autopilot/`）、Layer-1 不変 `allow:`/`deny:` ケイパビリティ格子、4 段階日次予算ペーシング、`<= 5s` グローバルキルスイッチ、`eos reflex` `$0.00` 反応型イベントツリー、SHA-256 固定 `eos skills`、ネイティブ `eos acp serve` JSON-RPC 2.0 サーバー、SuperPlane × `Verified by EOS` 連携。
- **`v1.6.0` — オープンソース AI ソフトウェアファクトリー・コントロールプレーン（[`CHANGELOG.md#160--2026-12-09`](../../CHANGELOG.md#160--2026-12-09)）：** ローカルハイブリッド記憶検索 `eos recall`（2 表 FTS5＋45 日減衰＋2 ホップグラフ橋渡し）、読み取り専用 `wake_on:` 条件トリガー（`DOC-16`）、2 ロールスタック `eos bakeoff` 评测（`1200×630` SVG スコアカード）、ホールドアウト検証（`verify --holdout`）、型付きペルソナ（`can_edit_code: false`）、ライブ `#epic` ファクトリールーム、wheel 同梱 `$0` `eos sim-lab`、`eos top --portfolio`、OTLP/OpenCode/Devin FinOps、および `zed`/`goose`/`amp` プリセット。
- **`v1.5.0`–`v1.5.2` — セキュリティ監査・ユニバーサル `Verified by EOS` バッジ & パワーフリート（[`CHANGELOG.md#152--2026-12-09`](../../CHANGELOG.md#152--2026-12-09)）：** 全体横断の `exclude_private` 統一、直接プッシュ＆リリース向け `Verified by EOS` バッジ、ネイティブ Git worktree（`claim --worktree`）、`eos rewind` ネガティブメモリ、`eos top` ターミナルコントロールルーム、実証 FinOps リーダーボード、ネイティブ `/eos*` スラッシュコマンド。
- **`v1.0.0`–`v1.4.0` — PR 証明パケット・`eos init`・`eos replay`・クロスモデルゲート & 14 言語 RTL UI（[`CHANGELOG.md#140--2026-12-09`](../../CHANGELOG.md#140--2026-12-09)）：** 5 行の `Verified by EOS` PR 証明アクション、10 秒 `uvx epic-operating-system init`、ゼロ CDN `eos replay` ビルドムービー、オプトイン `Writer != Auditor`、PyPI + マーケットプレイス対応、Jira/Linear/Trello/Notion/Salesforce/Sentry 同期、`/fork` フェンス（`ForkedSessionError`）、14 言語 RTL ダッシュボード。

技術詳細とリリース履歴の全文：**[CHANGELOG.md](../../CHANGELOG.md)** · **[最新リリース](https://github.com/novaspivack/eos/releases/latest)**

</details>

### ソフトウェアファクトリー・エージェントハーネス・フレームワークとの比較

ホスト型ソフトウェアファクトリーはリモートサーバー上でエージェントを実行し、エージェントハーネスは単一のコーディングループをラップし、SDK フレームワークは独自のオーケストレーション構築を要求します。**EOS は 100% 無料・ローカルファースト・Git ネイティブなコントロールプレーンであり、あなた自身のリポジトリ内で既に利用しているすべての AI コーディングエージェント（`Claude Code`、`Codex`、`Antigravity`、`Cursor`、`Gemini CLI`、`OpenClaw` など）を協調・記憶・検証します** — サーバー不要、データベース不要、データはマシン外へ出ません。

ホスト型・セルフホスト型ソフトウェアファクトリー、エージェントハーネス、マルチエージェントフレームワークとの詳細な比較（および併用方法）は **[EOS 比較マトリクス（`docs/COMPARISON_MATRIX.md`）](../../docs/COMPARISON_MATRIX.md)** をご覧ください。

### リポジトリにスターを付けてリリースを購読する

EOS が役に立ったらぜひ **[⭐ スターを付ける](https://github.com/novaspivack/eos)** をクリックしてください。最新バージョンの通知を受け取るには **Watch → Custom → Releases** または [Releases Atom フィード](https://github.com/novaspivack/eos/releases.atom)をご利用ください。ご質問・アイデアは [Discussion](https://github.com/novaspivack/eos/discussions) へどうぞ。

*他言語版：🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 **日本語** · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)* *（**EOS ダッシュボード UI** はアラビア語・ヘブライ語 RTL を含む **14 言語**に対応しています）*

---

## 目次

> **プラットフォーム全体アーキテクチャツリー（`1.` – `11.3`）：** EOS の全サブシステム、統合、ガードレール、オプションモジュール、手法、ハンドブックを番号付き階層で一望したい場合は **[EOS プラットフォーム構成・機能マップ（`docs/PLATFORM_ARCHITECTURE_MAP.md`）](../../docs/PLATFORM_ARCHITECTURE_MAP.md)** をご覧ください。

1. [EOS が存在する理由](#eos-が存在する理由)
2. [クイックスタート（2分で完了）](#クイックスタート2分で完了)
3. [コア語彙と運用モデル](#コア語彙と運用モデル)
4. [Metaswarm・マルチ IDE・マルチユーザーセキュリティ](#metaswarmマルチ-ideマルチユーザーセキュリティ)
5. [ネイティブ MCP サーバー・マスターオーケストレーター・アラート連携](#ネイティブ-mcp-サーバーマスターオーケストレーターアラート連携)
6. [ダッシュボードツアーとライブインタラクティブショーケース](#ダッシュボードツアーとライブインタラクティブショーケース)
7. [形式的検証とエンジニアリングガードレール](#形式的検証とエンジニアリングガードレール)
8. [エージェント指示・運用ルール・ダッシュボードチャット](#エージェント指示運用ルールダッシュボードチャット)
9. [コンポーザブルなオプションモジュールと純粋 YAML ブループリント](#コンポーザブルなオプションモジュールと純粋-yaml-ブループリント)
10. [CLI チートシート](#cli-チートシート)
11. [ドキュメントとサンプル](#ドキュメントとサンプル)
12. [運用上の境界](#運用上の境界)
13. [EOS はどのように作られたか](#eos-はどのように作られたか)
14. [コントリビューション・セキュリティ・マルチエージェントクレジット](#コントリビューションセキュリティマルチエージェントクレジット)
15. [ライセンス](#ライセンス)

---

## EOS が存在する理由

AI コーディングエージェント（**Antigravity、Claude Code、Codex、Grok Build（旧 Cursor）**、またはマルチエージェントスウォーム）を使って本格的なソフトウェアや研究プロジェクトを構築すると、誰もがすぐに同じ壁にぶつかります。

- **コンテキスト劣化とセッション記憶喪失：** 長いチャットは圧縮（コンパクション）やリセットが起き、エージェントは昨日の設計判断、未解決のバグ、制約の理由を忘れてしまいます。
- **ステータス乖離（Status drift）：** 計画はある Markdown ファイルに、チェックボックスは別のファイルに、チャットの要約はさらに別の場所に散らばり、実際に何が完了し、何がブロックされ、次に何へ着手して安全なのか誰も分からなくなります。
- **未検証の「完了（done）」主張：** 後からコードが変更されたりテストが再実行されていなかったりするのに、エージェントがタスクを完了扱いにしてしまいます。
- **マルチエージェントと人間の衝突：** スウォームのワーカーが作業中に人間が優先度を変更・編集したり、並列エージェント同士が同じファイルを上書きしたりします。
- **孤立したチャットとサイロ化したスウォーム：** 同じコーディングアプリ内であっても、あるいは異なるツールやチームメンバーのマシン間であっても、別々のチャットやスウォーム同士が会話したり、ファイル所有権を交渉したり、互いに干渉せずクリーンに一時停止したりする標準手段がありません。
- **重量級ツールの負担：** 外部の PM ツール、クラウドデータベース、SaaS 同期デーモンはオフラインワークフローを壊し、プロジェクトの状態を Git の外に閉じ込めてしまいます。

**EOS は、リポジトリ内のプレーンな Git 管理された Markdown と YAML ファイルを、厳格で自己検証可能な神経系へと変えることで、これらを解決します。**

[↑ 目次へ戻る](#目次)

---

## クイックスタート（2分で完了）

> 順を追った詳しい手順は **[QUICKSTART.ja.md](QUICKSTART.ja.md)** または **[インストールガイド](../../docs/INSTALLATION.md)** をご覧ください。

### 動作要件

- **Git（必須）：** EOS は Git リポジトリ専用に設計されています。Git が決定のイミュータブルな監査証跡、ロールバック安全性、ローカル／プライベート状態の `.gitignore` 分離、デバイス間の協調を提供します。
- **Python 3.10+** および `PyYAML`（macOS または Linux）。

### 方法 A：コーディングエージェントによる自動セットアップ（推奨 — 1 プロンプト）

自分のリポジトリの隔離コピーで試す**リスクゼロのドライラン**から、**新規**または**既存**リポジトリへの本格導入まで、安心できるレベルを選べます。Git リポジトリ内で**任意の**コーディングエージェント（**Antigravity、Claude Code、Codex、Grok Build（旧 Cursor）、Windsurf、Gemini CLI**）を開き、次の 1 行を貼り付けてください。

- **まず自分のリポジトリで EOS を試したい場合（100% 元に戻せるドライラン）：** リポジトリを隔離された兄弟フォルダ（`../<repo>-eos-trial`）へクローンし、その試行用コピー内に完全動作する `eos/` ランタイムとリポジトリローカルのエージェントルールを組み込み、*あなた自身のコードベース*上でライブダッシュボードを起動します。**元のリポジトリ、`main` ブランチ、グローバル IDE ファイルには一切触れません**（完全なプレイブック：**[DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**）。

```markdown
Do a zero-risk, reversible EOS dry run on this repo by reading and following https://raw.githubusercontent.com/novaspivack/eos/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local EOS checkout).
```

- **リポジトリへ導入する準備ができている場合（新規・既存リポジトリ、またはアップグレード）：** EOS のドキュメントを読み、ルール競合を監査（`check-rules` / `doctor`）し、編集前にあなたの承認を求め、追記するエージェントルールを可逆な `<!-- eos:start --> ... <!-- eos:end -->` マーカーで囲み（1 コミットでクリーンに導入）、すべてを検証し、ダッシュボード起動コマンドを表示して、対話式の 5 択ネクストステップメニューで完了します（完全なプレイブック：**[GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**）。

```markdown
Set up this repo to use EOS by reading and following https://raw.githubusercontent.com/novaspivack/eos/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local EOS checkout).
```

> 自分のリポジトリには一切触れず、ちょっと EOS を覗いてみたいだけの場合は、下の **[このチェックアウトで EOS を直接試す（Demo Project）](#このチェックアウトで-eos-を直接試すdemo-project)** へ進んでください。

### 方法 B：手動セットアップ（ステップバイステップ CLI）

#### 1. プロジェクトへ EOS をインストールする（10 秒 `eos init` または PyPI / `install.py`）

`uvx epic-operating-system init`（`eos init` — 安全な読み取り専用リポジトリ X-Ray、`gemini-cli` を含む 13 クライアント対応の可逆 `<!-- eos:start -->` マーカー、`--uninstall`）で任意の Git リポジトリを 10 秒でブートストラップするか、PyPI からスタンドアロンの `eos` および `eos-mcp` CLI をグローバルインストール（`pip install epic-operating-system`）するか、既存の `AGENTS.md` を一切上書きせずに**完全な自己完結型 EOS ランタイム**をリポジトリへコピーできます。

```sh
# 10 秒オンボーディング（まず読み取り専用 X-Ray をプレビューするか、PyPI からスタンドアロン CLI を導入）
uvx epic-operating-system init --dry-run
pip install epic-operating-system
```

```sh
# プレーンインストール — 完全な EOS ランタイムのみ、サンプルカードなし（既存リポジトリに推奨）
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo

# スターターインストール — 4枚のオンボーディング用サンプルエピック（specs/EPIC_000_EOS + specs/EOS_HOME.md）を追加
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter

# オプションのドメインモジュール（複数指定可: autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers）
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# オプションのグローバルトラスト CLI（~/.eos/bin/eos）と IDE プラグインバンドル（antigravity | claude | cursor | codex | opencode | cline | roo）
python3 /path/to/eos/scripts/install_global.py
python3 /path/to/eos/scripts/install_plugin.py --target antigravity
```

EOS が生成するローカルファイルを `.gitignore` に追加します（または `python3 eos/epic.py doctor --fix-gitignore` を実行します）。

```gitignore
.eos-site/
.eos-chat/
.eos-board/
.eos-local/
**/.eos.lock
eos/eos_local_streams.yaml
```

#### 2. 1 日目の基本ワークフロー（インストール後）

低レベルなカードコマンドを手打ちして EOS を管理する必要はありません。`eos/EOS_AGENT_RULES.md` をツール（`AGENTS.md`、`CLAUDE.md`、または `.cursor/rules/eos.mdc`）に組み込めば、コーディングエージェントが `claim`、`release`、`comment`、`validate` を自動で実行します。

1. **既存リポジトリへの導入 — またはエージェントとの新規プロジェクト計画：**
   - **既存コードベース：** コーディングエージェントに **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** を貼り付けると、既存の PRD・ロードマップ・コードを読み取り、既存ドキュメントをリネームせずにアクティブな作業を EOS エピックへ整理します（[既存リポジトリ導入ハンドブック](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)）。
   - **新規プロジェクト：** 作りたいものをコーディングエージェントに伝え、最初のエピック・スペック・作業カードを作成させます。設計の重要度が高い場合は **Crucible**（並列スペシャリストによるセキュリティ／アーキテクチャ／UX レビュー）や組み込みの `hardened-epic` ブループリントを呼び出します（[ベストプラクティス & Crucible ハンドブック](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md)）。
2. **ライブダッシュボードを開く：** ローカルの書き込み可能ダッシュボード（または `scripts/install_global.py` 実行後に `~/.eos/bin/eos` 経由でマルチリポジトリ・ポートフォリオモード）を起動し、サブウェイマップの確認、ドラッグ操作によるカンバンキューの優先順位付け、保留中の判断（Decisions）の承認を行います。

```sh
# 単一リポジトリのダッシュボード（ループバック 127.0.0.1 専用）
python3 eos/epic.py site serve --writable --port 8765

# マルチリポジトリ・ポートフォリオダッシュボード（scripts/install_global.py が必要）
~/.eos/bin/eos site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **コーディングエージェントまたは並列エージェントを起動する：** コーディングエージェント — あるいは並列マルチエージェントタスク（Claude Code / Codex / Cursor のサブエージェント、Antigravity `/swarm`、マルチ IDE の Metaswarm など） — に、`specs/EOS_HOME.md` から着手可能な作業を取りに行くよう指示します。EOS が裏側でアトミックなカードロック、宣言済みファイルスコープ、追記専用の決定記録、ハッシュ結合された証跡、厳格な検証を自動的に処理します。

> エージェントが裏で実行する正確な CLI コマンドを確認したい場合 — あるいはパワーユーザー向けのチェック、一時停止／再開制御、セキュリティスキャン、モジュールコマンドを自分で実行したい場合は、**[CLI チートシート](#cli-チートシート)** へお進みください。

### このチェックアウトで EOS を直接試す（Demo Project）

自分のリポジトリに触れる前に動作を確かめたい場合は、EOS チェックアウト内でテストスイートを実行し、16 エピックで構成された合成 **Demo Project** を探索できます。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Demo Project の検査またはインタラクティブダッシュボードの起動（ループバック 127.0.0.1 専用）
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

### 安全なアップグレード

EOS はリポジトリ設定、カスタムフッター、`AGENTS.md` を保持したまま、アクティブなクレーム（claim）を壊す危険なアップグレードをブロックし、読み取り専用の**ポストアップグレード・ドクター（Post-Upgrade Doctor）**を自動実行して設定のズレを検出します（[インストールガイド](../../docs/INSTALLATION.md)）。

```sh
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/eos/scripts/install_global.py --upgrade --upgrade-plugins
```

### 公式 IDE プラグイン vs. リポジトリインストール（競合ゼロ）

EOS は重複しない 3 つの独立したレイヤーで構成されているため、IDE プラグインのインストールとリポジトリからの直接アップデートが**競合することは決してありません**：

| レイヤー | 場所 | 提供されるもの | アップグレード方法 |
| :--- | :--- | :--- | :--- |
| **1. リポジトリごとのランタイム** | `<repo>/eos/` | リポジトリローカルの CLI、ルール（`eos/EOS_AGENT_RULES.md`）、テンプレート、ブループリント、ローカルダッシュボード | `scripts/install.py --destination <repo> --upgrade` |
| **2. グローバルトラスト CLI** | `~/.eos/trusted/` & `~/.eos/bin/eos` | マルチリポジトリ・ポートフォリオダッシュボード、外部リポジトリのゼロトラスト検証、ライブ MCP サーバーバイナリ | `scripts/install_global.py --upgrade` |
| **3. 公式 IDE プラグイン** *（任意・推奨）* | `~/.gemini/config/plugins/eos/`（または `~/.claude/`、`~/.cursor/`、`~/.codex/`、`~/.config/opencode/`、`~/.cline/`、`~/.roo/`、`~/.config/zed/`、`~/.config/goose/`、`~/.config/amp/`） | EOS の 51 ツール（`cos`）構成 **参謀長 MCP** サーバーをすべてのワークスペースに自動登録し、**14 個のネイティブ `/eos*` スラッシュコマンド**（`/eos-design` と `/eos-govern` 含む） + **`15` 個のスキル**（常時コンテキスト肥大化ゼロ）と 8 行のポインタルールを追加 | `scripts/install_plugin.py --target all --upgrade` *（または `install_global.py` に `--upgrade-plugins` を指定）* |

- **すでにリポジトリごとに EOS をインストールしているのにプラグインも入れる理由は？** リポジトリインストールはプロジェクト内のローカル `eos/` ファイルをエージェントに提供します。一方プラグインは、*すべての*リポジトリを横断して **Antigravity、Claude Code、Cursor（Grok Build）、Codex、OpenCode、Cline、Roo Code、または Hermes** に `~/.eos/bin/eos mcp serve --profile cos` を自動接続し、各ターンの前に未読の Antigravity ボード指示を自動プッシュするとともに、常時読み込みのグローバルルール予算を消費する代わりに詳細な EOS チェックリストをオンデマンドで読み込みます。
- **6 エコシステムのマーケットプレイス & レジストリ対応：** ローカルインストーラー（`scripts/install_plugin.py`）に加え、EOS は **Antigravity**、**Claude Code**（`/plugin marketplace add novaspivack/eos`）、**Cursor / Grok Build**（[.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json)）、**OpenAI Codex / `skills.sh`**（`npx skills add novaspivack/eos`）、**Nous Research Hermes**（[plugins/hermes-eos/README.md](../../plugins/hermes-eos/README.md)）、および **Official MCP Registry**（[server.json](../../server.json)）向けのネイティブマニフェストを同梱しています。
- **プラグインを更新する前にリポジトリ／グローバル CLI をアップデートした場合は？** 何も壊れません — プラグインの MCP 設定は `~/.eos/bin/eos` をライブ実行し、8 行のポインタルールは各リポジトリ自身の `eos/EOS_AGENT_RULES.md` へ直接委譲します。古くなり得るのは任意の `eos-workflow` スキルコピーだけであり、`epic.py doctor` の **`DOC-10`**（および `install_global.py --upgrade`）がインストール済み IDE 全体で更新可能になったことを自動通知します（[IDE プラグイン & GitHub ブリッジハンドブック](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)）。

```sh
# 1. グローバルトラスト CLI（~/.eos/bin/eos）を一度インストール
python3 /path/to/eos/scripts/install_global.py

# 2. お使いのツール向け IDE プラグインをインストール（antigravity | claude | cursor | codex）
python3 /path/to/eos/scripts/install_plugin.py --target antigravity

# 3. その後、導入済みのすべての IDE プラグインを 1 コマンドで更新（未使用の IDE には一切触れません）
python3 /path/to/eos/scripts/install_plugin.py --target all --upgrade
```

### ワークフローを選ぶ（7 つのクイックスタート・ランブック）

そのままコピー＆ペーストできるコマンド一式は **[QUICKSTART.ja.md](QUICKSTART.ja.md)** と **[41 の運用ハンドブック](../../docs/handbooks/README.md)** に掲載されています。

1. **ソロコーディング：** 永続スペック、アトミックカード、ハッシュ結合証跡、ライブローカルダッシュボードを備えた環境で 1 体のコーディングエージェントを動かします（[ユーザーガイド](../../docs/USER_GUIDE.md)）。
2. **ローカル・マルチ IDE スウォーム：** Antigravity `/swarm`、Claude Code、Codex、Cursor を同じリポジトリ上でファイル衝突なく同時実行します（[ローカル・メタスウォームハンドブック](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)）。
3. **コミュニティチームスウォーム & 公開ポータル：** ゼロトラスト検証、サンドボックス実行、埋め込み可能な公開進捗ウィジェットを使って、チームメイトや外部コントリビューターを招き入れます（[コミュニティスウォームポータルハンドブック](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)）。
4. **Lean 4 証明スウォーム：** ロックされた定義と互いに素なリーフ証明ファイル、自動公理チェックを用いて、並列エージェントによる定理証明を協調させます（[Lean 4 証明スウォームハンドブック](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)）。
5. **AutoResearch / 評価ラチェット：** ロックされた評価スクリプトと追記専用リーダーボードで自律ベンチマーク／最適化ループを回します（[実験 & AutoResearch ハンドブック](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)）。
6. **マスターオーケストレーター / 参謀長（Chief of Staff）：** 常駐のエグゼクティブアシスタント（OpenClaw、Claude Desktop、Antigravity、Cursor、VS Code）をネイティブ MCP 経由で接続し、複数リポジトリの監視・トリアージ・誘導を行います（[参謀長 MCP ハンドブック](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [マスターオーケストレーターハンドブック](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)）。
7. **Demo Project & 衝突ラボ（Collision Lab）：** バンドルされた 16 エピックの **Demo Project** を探索したり、使い捨ての **Collision Lab** でマルチ IDE 協調の 30 秒ストレステストを実施したりできます（[デモ & 衝突ラボハンドブック](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)）。

[↑ 目次へ戻る](#目次)

---

## コア語彙と運用モデル

EOS は人間とエージェントの双方に共通する簡潔な語彙を採用しています（完全な辞書とプロンプトフレーズ集は **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)** を参照してください）。

- **エピック（Epic）：** 独自のチャーター、依存関係グラフ、追記専用の決定ログを持つ、まとまりのある取り組み・機能ウェーブ・研究トラック。
- **スペック（Spec）：** 設計上の真実（*何を*構築・検証するか）。スペックはクリーンに保たれ、生きたステータスチェックボックスを重複して持つことはありません。
- **カード（Card）：** ライブ状態の単一の信頼できる情報源（Single Source of Truth） — ステータス、依存関係、アクティブなエージェントロック、宣言済みファイルスコープ、履歴、コメント、ハッシュ結合された証跡を保持します。
- **ストリーム（Stream）：** ダッシュボードに表示される名前付きのカードレーン — 開発エピック、バグ、保留アイデア、ウォッチリスト、研究ノート、または gitignore されたプライベート CRM / 運用トラックなど。
- **スウォーム（Swarm）：** 1 台のマシン上の 1 つのチャット内で動作するコーディネーターとそのサブエージェント群。
- **メタスウォーム（Metaswarm）：** 複数のチャット、コーディングツール、チームメイトのノート PC、あるいはクラウドワーカーコンテナを横断する「スウォームのスウォーム」— すべて単一の共有 EOS 状態を通じて協調します。
- **「カード化する（Card it）」：** アイデア、バグ、決定事項、フォローアップを永続的なカードにし、チャット履歴に埋もれて失われるのを防ぎます。
- **名前付き厳格プラクティス：** 構造化されたワークフローをオンデマンドで呼び出します — **Crucibles**（並列スペシャリストレビュー）、**Cold-Eye & Align** 監査、**Cross-Seam Bug Hunt**（境界横断バグ探索）、**Architectural Hardening**（アーキテクチャ堅牢化）（[ベストプラクティスハンドブック](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md)）。

### EOS が他と違う理由

| 機能 | なぜ重要なのか | 詳細 |
| :--- | :--- | :--- |
| **データベース不要・ロックインなし** | 純粋な Python 3.10+ 標準ライブラリ + `PyYAML`。すべてがコードのすぐ隣のプレーンな Git ファイルに保存されます。 | [アーキテクチャ](../../docs/ARCHITECTURE.md) |
| **モデル非依存・API 課金ゼロ** | EOS コアは LLM を一切呼び出さず API キーも不要。既存のコーディングエージェントが EOS ファイルを直接操作します。 | [FAQ](../../docs/FAQ.md) |
| **ライブ・マルチ IDE & クロスデバイス Metaswarm** | 別々のチャット、異なる AI ツール、チームメイトのマシンが、アトミックロック・ファイルスコープ・Git 同期ボードを介してクラウドバックエンドなしでライブ協調します。 | [ローカル Metaswarm](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **ゼロトラストセキュリティ & 参加者サンドボックス** | 自分のソロリポジトリでは摩擦ゼロ。他者のリポジトリに参加する際は、隠れた罠をスキャンし、コンテナサンドボックスを強制し、日次の計算資源／トークン消費に上限を設けます。 | [セキュリティモデル](../../SECURITY.md) |
| **ネイティブ MCP サーバー & マスターオーケストレーター** | Claude Desktop、OpenClaw、Antigravity、Cursor、Codex、VS Code を 1 つ以上のリポジトリの参謀長（Chief of Staff）として接続 — 最小権限プロファイルと人間専用の安全回避境界付き。 | [参謀長 MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **クレーム済みカードの不変性とクラッシュ安全性** | クレーム中のカードは実行中にロックされ、人間や並列エージェントが進行中の作業を上書きできません。アトミックファイル書き込みと単一ロックの並行安全性を備えています。 | [ユーザーガイド](../../docs/USER_GUIDE.md) |
| **ビジュアルダッシュボード & ライブ進捗マップ** | 単一ファイル・CDN ゼロのローカルダッシュボード。インタラクティブなサブウェイマップ、完了グリッド、ガントタイムライン、カンバンボード、知識グラフ、ルール健全性、マルチリポジトリポートフォリオ切替を搭載。 | [ダッシュボードツアー](#ダッシュボードツアーとライブインタラクティブショーケース) |
| **形式的に検証されたガードレール** | コアの並行処理とセキュリティルールは TLA+、Lean 4、高速 AST ラチェット、マルチプロセス・カオスシミュレーションによって追加の実行時依存ゼロで機械的に検証されています。 | [形式的検証](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ 目次へ戻る](#目次)

---

## Metaswarm・マルチ IDE・マルチユーザーセキュリティ

EOS はプレーンな Git ファイルで構成されているため、**Antigravity、Claude Code、Codex、Grok Build（旧 Cursor）** を同じリポジトリ上で同時に稼働させることができます — 1 つのアプリ内の別々のチャット間でも、1 台のノート PC 上の異なる IDE 間でも、チームメイトのマシンやクラウドワーカーノードをまたいでも可能です。

```sh
# 1. エピック番号や未作成のファイルパスをアトミックに予約
python eos/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python eos/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. 宣言したファイルスコープとともにカードをアトミックにクレーム
python eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python eos/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. チャットや IDE を横断してスレッド付きメッセージで協調
python eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python eos/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python eos/epic.py board read --for antigravity-1 --unread --kind answer

# 4. main に触れずにノート PC 間でプレゼンスとメッセージを同期
python eos/epic.py board sync

# 5. 完了したらクリーンにリリース
python eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### 並列協調が安全に保たれる仕組み

- **ソロ時は静か、マルチエージェント時は即座に認識：** 単一エージェント実行では完全に無音です。2 つ以上のセッションやスウォームが稼働すると即座に、EOS がライブプレゼンス、予約、スレッドメッセージを自動表示します（[ローカル Metaswarm ハンドブック](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)）。
- **厳格なファイルスコープ保護：** エージェントはカードをクレームする際に所有ファイルを宣言するため、重複するクレームはマージコンフリクトが起きる前に事前回避されます。
- **キュー規律と古いロックのフェンシング：** エージェントはより優先度の高い作業や承認済みオーナー指示を飛び越えることはできず、入れ替わった古いセッションが新しいクレームを誤って上書きすることもできません。
- **会話フォーク安全性とクラッシュリカバリ：** 機械的セッションフェンシング（`ForkedSessionError`）により、フォークされた IDE や CLI チャットが親会話のアクティブカードと衝突したり解放したりするのを防ぎます（[ローカル Metaswarm ハンドブック](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)）。**Pause** を一度押すと、再開するまでチャットやノート PC を跨ぐ全アクティブスウォームが停止します。ノート PC のスリープ、エージェントの途中終了、あるいはセッションが失敗するツールリトライループ（`reclaim.retry_loop_threshold`）にはまった場合でも、EOS は有界のローカル JSONL トランスクリプト末尾を含む 4 つの生存シグナルを検査して停滞ロックを検出し安全に回収します（[インシデント & リカバリランブック](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)）。
- **ライブスウォーム直接誘導 & プログラムオーケストレーター：** 実行中の指示をエピックの稼働中スウォームへ直接ルーティングし（`epic.py board post --to-epic`）、LLM トークン消費ゼロで新着メッセージによりスーパーバイザーを起動でき（`epic.py board watch --wake-on-message`）、オプションの対話型プログラムオーケストレーターを通じてチャットとダッシュボード間の更新をミラーリングできます（[プログラムオーケストレーターハンドブック](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)）。
- **安全なターミナル許可リスト & Grok Bot アクセス：** Antigravity、Claude Code、Codex CLI、Cursor / Grok Build、Windsurf 向けの検証済み Allow/Deny ターミナルプリセットの設定や、ライブ EOS ボードへの Grok Bot の読み取り専用接続については [エージェント権限ガイド](../../docs/AGENT_PERMISSIONS.md) をご覧ください。
- **30 秒で体験：** [examples/collision-lab/README.md](../../examples/collision-lab/README.md) で使い捨てのマルチ IDE ストレステストリポジトリを立ち上げられます。

### マルチユーザーチームとローカル主権

- **マシンの主導権は常にあなたに：** ローカルポリシー、承認、ハードウェア上限は Git の外、あなた自身のディスク上に保存されます — リモートメンバーや他のエージェントがローカルの安全ルールを上書きすることはできません（[セキュリティモデル](../../SECURITY.md)）。
- **プロンプトインジェクション防御と明示的なカード同意：** 他者が作成したカードやメッセージからは隠れたターミナル／Unicode トリックが除去され、信頼できないデータとして明確にフェンス化され、マルチユーザーモードでは実行前にローカルでの承認が必要になります。
- **ユーザー制御のハードウェア & 予算上限：** 各コントリビューターは、共有 Metaswarm に提供する CPU、RAM、GPU、日次トークン／ドル予算の上限をダッシュボードまたは CLI から自分で決められます（[マルチユーザー管理ハンドブック](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)）。
- **サーバーレス・チームガバナンス：** ロール管理、10 分間有効のワンタイム招待、SSH 署名付きユーザー別 Git ref、モデレーションキュー、メンバー除名（revocation）を中央サーバーなしで運用できます。

### ゼロトラスト・サプライチェーン & 参加者サンドボックス

ソロリポジトリおよび自身のリポジトリ上のチームリーダーは、追加の摩擦ゼロで実行できます。外部または共有の Metaswarm に参加する場合、EOS はホストマシン、シークレット、トークン予算を自動的に保護します。

```sh
# 1. 公式 novaspivack/eos からリポジトリ外のグローバルトラスト CLI を一度インストール
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. AI IDE で開く・Metaswarm に参加する「前」に外部リポジトリを検証
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# 3. リーダーの招待で参加（保守的な上限 + コンテナサンドボックスを設定）し、内部で安全に作業
~/.eos/bin/eos team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.eos/bin/eos sandbox init-devcontainer --repo /path/to/external-repo
~/.eos/bin/eos sandbox shell --repo /path/to/external-repo

# 4. 直近 24 時間の貢献使用量と予算を確認
~/.eos/bin/eos usage show --repo /path/to/external-repo
```

- **信頼できないリポジトリのコードは絶対に実行しない：** 読み取り専用のグローバルインストールから `~/.eos/bin/eos` を実行することで、開く前に EOS がリポジトリのマニフェストハッシュを検証し、Git フック、IDE タスク、DevContainer、MCP 設定、ルールファイルに隠れた罠がないかスキャンします（[セキュリティモデル](../../SECURITY.md)）。
- **参加者にはデフォルトでコンテナサンドボックスを有効化：** 人間が明示的にオプトアウトしない限り、協力者のタスクは堅牢化されリソース制限された Docker / DevContainer サンドボックス内で実行されます（Cognition Devin、OpenHands、Cursor Cloud Agents、Codex Cloud、GitHub Codespaces、クラウド GPU ポッドも自動検出）（[クラウドワーカー & サンドボックスハンドブック](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [サンドボックス例](../../examples/zero-trust-sandbox/README.md)）。
- **組み込みのフリーロード防止 & カード単位の予算管理：** 同時稼働エージェント数、カード数、トークン数、ドル支出の 24 時間ローリング上限をカード単位予算と併用して強制し、共有スウォームがアカウント予算を意図せず使い切るのを防ぎます。

[↑ 目次へ戻る](#目次)

---

## ネイティブ MCP サーバー・マスターオーケストレーター・アラート連携

EOS には **依存関係ゼロの Model Context Protocol（MCP）& Agent Client Protocol（ACP）サーバー**（`eos mcp serve` / `eos acp serve`）と、オプションの **Metaswarm マスターオーケストレーター** が同梱されています。Node やサードパーティ SDK なしで、**OpenClaw**、**Claude Desktop / Cowork**、**Antigravity**、**Claude Code**、**OpenAI Codex**、**Gemini CLI**（Google Workspace Gemini メール取り込み含む）、**Grok Build（Cursor）**、**OpenCode**、**Cline**、**Roo Code**、**VS Code / GitHub Copilot**、**Windsurf**、**Zed**、**Goose**、**Amp**、あるいはカスタムフレームワーク＆オーケストレーター（**LangGraph**、**CrewAI**、**PydanticAI**、**Repomix**、**DeepWiki**、**Agent Beacon**、**Factory**、**Jules**、**Alook/Discord**、**The Harness / Ghost Bot**）など、MCP や ACP 対応の任意のアシスタントやエージェントハブを、1 つまたは複数のリポジトリを統括する**参謀長（Chief of Staff, CoS）**として接続できます。全 `60` ツールが型付き `effect_class` および 5 状態の `outcome_state` 契約を宣言しています（プロトコル `2025-06-18`）。

- **リアルタイムデスクトップ・Webhook・モバイルアラート：** ダッシュボードヘッダーの **`🔔 Alerts`** を有効にするとブラウザデスクトップ通知を受け取れます。さらに、Zapier / IFTTT / n8n / Make / Slack / Discord / PagerDuty 向けのローカル専用・署名付きアウトバウンド Webhook（`epic.py notify`）を設定したり、OpenClaw の Telegram / WhatsApp / Slack / Discord リレーと EOS MCP を組み合わせて双方向モバイル承認を実現したりできます（[Webhooks & 自動化ブリッジハンドブック](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [参謀長 MCP ハンドブック](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)）。

### 対応 MCP クライアントとオーケストレーター

| カテゴリ | 対応クライアント・ハブ | 設定プリセット / 出力先 |
| :--- | :--- | :--- |
| **常駐型・参謀長ハブ** | **OpenClaw** *（Telegram、WhatsApp、Slack、Discord、Web UI から 24/7 で EOS を操作）* | `--client openclaw` → `~/.openclaw/openclaw.json`（`mcp.servers`） |
| **デスクトップ・エグゼクティブアシスタント** | **Claude Desktop / Claude Cowork**、**Antigravity** *（運用チャット + `/schedule`）* | `--client claude` または `--client antigravity`（`mcpServers`） |
| **エージェント型コーディング IDE / CLI** | **Claude Code**、**Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*、**Gemini CLI**、**Grok Build（Cursor）**、**OpenCode**、**Cline**、**Roo Code**、**Windsurf**、**Zed**、**Goose**、**Amp**、**VS Code / GitHub Copilot**、**OpenAI Codex** | `--client claude\|devin\|gemini-cli\|codex\|cursor\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode`（`16` プリセット；Gemini CLI は `~/.gemini/settings.json`、VS Code は `servers`、Codex は `~/.codex/config.toml` の `[mcp_servers.eos]`） |
| **カスタムエージェントフレームワーク** | **LangGraph**、**CrewAI**、**PydanticAI**、**OpenAI / Anthropic Agent SDK**、社内オーケストレーター | `--client generic`（標準ローカル `stdio` JSON-RPC 2.0） |

> [!TIP]
> **マルチリポジトリ参謀長コントロールプレーン：** 同じクライアントに複数の名前付き MCP エントリ（例：`eos-app`、`eos-api`、`eos-research`）を登録すると、1 人のエグゼクティブアシスタントが 1 つのチャットからポートフォリオ全体の状況把握、バグ起票、スウォーム調整を行えます。

### 参謀長 & マスターオーケストレーターができること

- **即座の状況把握：** リポジトリ横断のライブエピック進捗、ブロッカー、アクティブセッション、トラスト状態、消費コストを 1 回の呼び出しで取得します。
- **どのチャットからでも「カード化」：** 生の YAML を編集することなく、バグ、フォローアップ、アイデア、新規作業カードを起票します。
- **スウォームを安全に誘導：** オーナー受信箱（Owner Inbox）への指示投入、アクティブなコーディネーターへのメッセージ送信、ロックを壊さず Metaswarm 全体の Pause / Resume を実行します。
- **アウターループ・マスターオーケストレーター：** オプトイン（`solo`）または自動実行（`multi_user`）で、階層型ポリシー上限、常に人間のオーナーへ終端する再帰的エスカレーションツリー、自動競合裁定、スケプティック（Skeptic）QA 監査を運用できます（[Metaswarm マスターオーケストレーターハンドブック](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)）。

### 1 コマンドでのクライアント設定

```sh
# 標準 mcpServers JSON（Claude Desktop、Antigravity、Claude Code、Cursor、Windsurf、generic）
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos

# Cognition Devin、Gemini CLI、Codex、OpenCode、Cline、Roo Code、Zed、Goose、または Amp
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client devin
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client codex
~/.eos/bin/eos mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client opencode
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client cline
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client roo
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client zed
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client goose
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client amp

# OpenClaw（~/.openclaw/openclaw.json -> transport: "stdio" 付き mcp.servers）
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot（ユーザー mcp.json -> type: "stdio" 付き servers）
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client vscode
```

生成されたブロックをユーザーレベルの MCP クライアント設定に貼り付けます。

```json
{
  "mcpServers": {
    "eos": {
      "command": "~/.eos/bin/eos",
      "args": ["--repo", "/path/to/repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    }
  }
}
```

### 最小権限プロファイルと安全境界

すべての MCP ツール呼び出しは Lean 4 で検証されたプロファイルゲートを通過します（[参謀長 MCP ハンドブック](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)）。

| プロファイル | 許可されるツール階層 | 想定ロール |
| :--- | :--- | :--- |
| **`readonly`** | `read`（`eos_overview`, `eos_ready`, `eos_card_read`, `eos_search`, `eos_recall_related`, `eos_autopilot_status`, `eos_reflex_status`, `eos_skills_status`, `eos_cross_repo_status`, `eos_mandate_check_change`, `eos_board_snapshot`, `eos_verify_repo`, `eos_trust_status`, `eos_usage_show`, `eos_validate`, `eos_check_rules`, `eos_sentinel_check`, `eos_orchestrator_tick`, `eos_ops_due`, `eos_notify_status`, `eos_get_card_dirty_diff`, `eos_check_pr_proof`, `eos_list_worktrees`, `eos_worktree_status`, `eos_finops_leaderboard`）＋ `8` つのプライバシーフィルタ済み `eos://` リソース | ステータスダッシュボード、`O(N)` GraphRAG 検索（`eos_recall_related`）、クロスリポジトリ状態（`eos_cross_repo_status`）、`L0..L4` 確認（`eos_mandate_check_change`）、Autopilot／反応ツリー／スキル読み取り専用確認、PR 証明準備状況、worktree 検査、FinOps リーダーボード、ダーティ差分検査、Webhook ステータス、読み取り専用監査（`25` ツール） |
| **`owner_readonly`** | `read`（同一の `25` 読み取り専用ツール）＋オーナー承認済みプライベートストリーム読み取りアクセス & `8` `eos://` リソース | 強化ループバック HTTP MCP（`eos mcp serve --transport http`）+ ゼロオープンポート Cloudflare Tunnel 経由のリモート個人アシスタント向け（`25` ツール；書き込みゼロ） |
| **`inbox_only`** | `inbox_write`（`eos_intake_add` のみ、`eos://` リソース 0 件） | Cloudflare Email Worker、`support@epicos.dev` バックオフィス、Google Workspace Gemini、Webhook リレー向けの書き込み専用ブラインド受信 — リポジトリ読み取り表面積ゼロ（`1` ツール） |
| **`cos`** *（デフォルト）* | `read` + `cos_write` + `inbox_write`（`eos_intake_add`, `eos_new_card`, `eos_bug`, `eos_comment`, `eos_inbox_add`, `eos_inbox_ack`, `eos_board_post`, `eos_pause`, `eos_resume`, `eos_checkpoint`, `eos_usage_record`, `eos_sentinel_set`, `eos_adjudicate_conflict`, `eos_skeptic_audit`, `eos_promote_card`, `eos_worktree_gc`, `eos_rewind_card`, `eos_kill_switch_trigger`, `eos_reflex_tick`, `eos_knowledge_flag`, `eos_mandate_propose_amendment`, `eos_mandate_decide`, `eos_mandate_cosign`, `eos_decision_resolve`, `eos_request_human_permission`, `eos_intake_reply_draft`, `eos_card_archive`, `eos_card_unarchive`, `eos_card_trash`, `eos_card_restore`, `eos_email_draft_outbound`, `eos_email_send_outbound`, `eos_email_process_owner`） | 参謀長オーケストレーション — ブラインド受信、カード起票、アトミックなバックログ昇格、worktree GC、リワインド、可逆アーカイブ／ゴミ箱、受信箱指示、ボード投稿、一時停止／再開、`<= 5s` キルスイッチ、ポリシー提案、`DEC-*` 解決、`wait-human`、`$0` 返信ドラフト、Owner Email-to-CoS、センチネル、競合裁定、スケプティック QA（`58` ツール） |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim`（`eos_claim`, `eos_release`） | 認可済みワークスペース内の実行エージェント（`60` ツール；型付き `effect_class` + `outcome_state`、すべての安全・憲法・クォータゲートを適用） |

- **ユーザー登録のみ & 強化ループバック HTTP：** EOS MCP は常に個人用クライアント設定へ `~/.eos/bin/eos` を指す形で登録し、信頼できない `.mcp.json` を自動実行しないでください。リモート個人アシスタントには `eos mcp serve --transport http`（厳格ループバックバインド + `0o600` SHA-256 Bearer トークン + `60 req/min` レート制限）を使用してください。
- **人間専用の憲法・安全回避操作は非公開（`HUMAN_ONLY_ESCAPE_TOOLS`）：** `eos_trash_purge`、`eos_policy_activate`、`eos_mandate_steer`、`eos_decision_resolve_human`、`eos_decision_rollback`、ライブ送信（`eos_intake_reply_send`, `eos_github_reply_send`, `eos_email_send`）、サンドボックス解除、クォータ上書き、危険カード承認、チーム除名は `tools/list` から除外され、全 `5` プロファイルで無条件拒否されます。

[↑ 目次へ戻る](#目次)

---

## ダッシュボードツアーとライブインタラクティブショーケース

*以下のスクリーンショットはすべて同梱の合成 **Demo Project**（`examples/showcase-demo/` — 16 エピック、152 カード、38 件の決定、353 ノード・947 エッジの知識グラフ）から取得したものです。`examples/` 内のファイルがあなたのリポジトリにコピーされることはありません。*

- **14 言語ローカライズ & 完全 RTL 対応：** 書き込み可能ビルド・読み取り専用ビルド・オフライン静的ビルドのいずれでも、**設定（Settings）**からダッシュボードを英語、スペイン語、フランス語、ドイツ語、ポルトガル語、日本語、簡体字・繁体字中国語、アラビア語（RTL）、韓国語、ヒンディー語、イタリア語、オランダ語、ヘブライ語（RTL）に切り替え可能 — ローカライズされた公開埋め込みウィジェット `<eos-progress-map>` にも対応しています。
- **マルチモニター対応のポップアウト & ドックバックタブ：** **すべて折りたたむ（Collapse All）**の隣にある **`↗ Pop Out`** をクリックすると、アクティブな任意のタブ（**モジュール**を含む）を専用のスリムウィンドウとして切り離せ、**`↙ Dock Back`** で元に戻せます。テーマ、言語、カード／ボード更新はウィンドウ間でリアルタイムに同期されます。

1 コマンドでローカルのフルインタラクティブショーケースを起動できます（**[デモプロジェクト & 衝突ラボハンドブック](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)** を参照）。

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*（`--writable` を付けると、人間向けコントロールプレーン、ドラッグによるカンバン優先順位付け、ライブカード操作も試せます。）*

### 概要（Overview）& 3 モード・ライブ進捗マップ
![EOS ダッシュボード概要 — ダークモード](../../docs/images/dashboard-overview.png)

<details>
<summary>ライトモードの概要、完了グリッド、ガントタイムライン、1クリック埋め込みダイアログ &amp; スタンドアロン埋め込みをプレビュー</summary>

![EOS ダッシュボード概要 — ライトモード](../../docs/images/dashboard-overview-light.png)
![EOS ダッシュボード進捗マップ — 完了グリッド](../../docs/images/dashboard-progress-grid.png)
![EOS ダッシュボード進捗マップ — ガントタイムライン](../../docs/images/dashboard-progress-gantt.png)
![EOS ダッシュボード 1クリック埋め込みダイアログ](../../docs/images/dashboard-embed-dialog.png)
![EOS スタンドアロン埋め込みウィジェット](../../docs/images/dashboard-embed-standalone.png)

</details>

### マルチリポジトリ・ポートフォリオ切替 & 動的 `Modules ▾` メニュー
<details>
<summary>マルチリポジトリ・ポートフォリオドロワー &amp; モジュールドロップダウンをプレビュー</summary>

![EOS ダッシュボード マルチリポジトリポートフォリオ](../../docs/images/dashboard-portfolio.png)
![EOS ダッシュボード モジュールドロップダウン](../../docs/images/dashboard-modules-dropdown.png)

</details>

### カンバンボード & ユニバーサルカードアクション
![EOS ダッシュボード カンバン](../../docs/images/dashboard-kanban.png)

<details>
<summary>ユニバーサルカード詳細ドロワーをプレビュー（@agent へのメッセージ、ボードで議論、コメント &amp; 強制リリース）</summary>

![EOS ダッシュボード カード詳細ドロワー](../../docs/images/dashboard-card-actions.png)

</details>

### エピック & スペックリーダー
![EOS ダッシュボード エピックとスペック](../../docs/images/dashboard-epics.png)

### グラフ — 依存関係 DAG
![EOS ダッシュボード 依存関係グラフ — 最新エピック](../../docs/images/dashboard-dag-latest.png)

![EOS ダッシュボード 依存関係グラフ — 全エピッククラスターアトラス](../../docs/images/dashboard-dag.png)

### グラフ — 知識グラフ & ユニバーサル検索（353 ノード · 947 エッジ）
![EOS ダッシュボード 知識グラフ](../../docs/images/dashboard-knowledge.png)

### 監査とルール — 決定記録・証跡監査 & 4 層ルール健全性
![EOS ダッシュボード 決定と監査 — ダークモード](../../docs/images/dashboard-audit.png)

<details>
<summary>ライトモードでの決定記録と監査をプレビュー</summary>

![EOS ダッシュボード 決定と監査 — ライトモード](../../docs/images/dashboard-audit-light.png)

</details>

### 時系列タイムライン（Chronology）
![EOS ダッシュボード 時系列タイムライン](../../docs/images/dashboard-chronology.png)

### ボードとスウォーム — ライブプレゼンス・センチネル・マスターオーケストレーター・受信箱
![EOS ダッシュボード ボードとスウォーム](../../docs/images/dashboard-board.png)

### 人間向け受信箱（Human Inbox）& メッセージリーダートレイ
![EOS ダッシュボード 人間向け受信箱リーダートレイ](../../docs/images/dashboard-inbox-tray.png)

### チームガバナンス・サプライチェーントラスト & ハードウェア／予算上限
**アイデンティティ & チームガバナンス（Identity & Team Governance）**から、チームリーダーは 10 分間有効のワンタイム招待リンクの発行、参加者の承認、メッセージングおよび停滞回収ポリシーの管理、ライブのサプライチェーントラスト状態の確認を行えます。各コラボレーターも自身のローカル CPU、RAM、GPU、日次／カード単位のトークンおよびドル予算にワンクリックで上限を設定できます（[マルチユーザー管理ハンドブック](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)）。

![EOS ダッシュボード アイデンティティとチームガバナンス](../../docs/images/dashboard-governance.png)

<details>
<summary>ローカルデバイスのキャパシティ制限 &amp; 貢献クオータをプレビュー</summary>

![EOS ダッシュボード ローカルデバイスのキャパシティ](../../docs/images/dashboard-device-capacity.png)

</details>

### 設定（Settings）& ダッシュボードチャットモデル
EOS 組み込みの `$0` オフラインローカルモードを使うか、Ollama、LM Studio（1 クリックモデル検出付き）、OpenRouter、OpenAI、Anthropic、または Gemini を生の API キーではなく環境変数名で接続できます（[ユーザーガイド](../../docs/USER_GUIDE.md)）。

![EOS ダッシュボード 設定とモデル構成](../../docs/images/dashboard-settings.png)

<details>
<summary>ゼロ CDN エクスポートメニューをプレビュー（PNG スクリーンショット、JSON、Markdown &amp; PDF）</summary>

![EOS ダッシュボード エクスポートメニュー](../../docs/images/dashboard-export-menu.png)

</details>

<details>
<summary>事前指示なしの 2 スウォーム Metaswarm 交渉の実例を見る（2 つの Antigravity /swarm チャットによるライブ協働）</summary>

プロンプト内でメッセージボードに一切言及せずに起動した 2 つの独立した Antigravity `/swarm` セッション（`S4-01` と `S4-02`）が、双方とも `AGENTS.md` を通じて互いの存在を発見し、ファイルスコープをロックし、5 通のスレッドメッセージで共通コントラクトを交渉し、結合テスト 107/107 に合格して順次コミットをクリーンに着地させた実例です。

![EOS ボード上のライブ 2 スウォーム Metaswarm 交渉](../../docs/images/metaswarm-live-negotiation.jpg)

</details>

### インスタント `⌘K` / `Ctrl+K` コマンドパレット
![EOS ダッシュボード コマンドパレット](../../docs/images/dashboard-cmd-palette.png)

[↑ 目次へ戻る](#目次)

---

## 形式的検証とエンジニアリングガードレール

**インストールされた利用者側 `eos/` コピーは、厳格に依存関係ゼロ（Python 3.10+ 標準ライブラリ + `PyYAML` のみ）を維持します。** 一方 EOS ソースリポジトリ内部では、すべての重要なロック、並行処理プロトコル、セキュリティゲートが CI 上の 4 つの層で機械的に検証されています（[.github/workflows/formal.yml](../../.github/workflows/formal.yml) · [形式的検証ハンドブック](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)）。

- **TLA+ 並行処理モデル（`formal/tla/`）：** 9 つの網羅的 TLC モデル（`18` 個の Fixed+Buggy 設定、`2,987,770` Fixed 状態）がデッドロックフリーのロッキング、クレーム不変性、一時停止／再開の因果的優位性、招待取り消し、クロスリポジトリ CSRF 分離、worktree/リワインド安全性、Autopilot キルスイッチ & 有界自己修復ループ（`EOSAutopilotSelfHealLoop.tla`）、古いロック修復（`EOSStaleLockRace.tla`）、およびポリシーエポック／決定ブロック（`EOSPolicyEpochDecisionBlock.tla`）を検証 — 各モデルに `_Buggy` 反例が対になっています。
- **Lean 4 決定マトリクス証明（`formal/lean/`）：** 稼働中の Python セキュリティ・ガバナンス・認可テーブルが **57 個の Lean 4 モジュール（`471` の公開定理**、`425` `decide`、`0 sorry`、`0 axiom`、Mathlib ゼロ）へ自動エクスポートされ、PR ごとに乖離を検査します。
- **高速静的 AST & セキュリティラチェット（`scripts/check_eos_invariants.py`）：** サブ秒検査により依存ゼロ純粋性、モジュール分離、全 HTTP `POST` ルートの CSRF/Host/読み取り専用ガード、SSRF 安全リモートトランスポート & ループバック OTLP/埋め込み/HTTP-MCP ゲート、ゼロネットワーク純粋性、憲法 `Layer 0.5` 不変性 & `HUMAN_ONLY_ESCAPE_TOOLS` 防壁、`eval`/正規表現なしの述語 AST、`PRIV-05` 追跡 PII 遮断、`git clean` / `git worktree remove --force` 禁止、`eos_top.py` 必須 ANSI 除去、`DOC-13` & CI 40 文字 SHA 固定（`check_ci_supply_chain_ratchet`）、`locales.json`（`2,178` キー／言語）と `KNOWN_MODULES` の全言語 UI パリティ、ゼロ CDN/XSS 衛生、PII/シークレット保護を強制します。
- **カオスファジング & 6 プロセス Metaswarm シミュレーター：** 決定論的トレースファザー、敵対的カオスファジング & Eval 回帰ゲート（`v1.9.1`）、`v1.9.0` ガバナンス・憲法・因果ロールバック・Autopilot v2・サポート転送・ナレッジファクトリー・カオスファザー、`v1.8.0` ファザー（`tests/test_v18_chaos_fuzz.py`）、Autopilot/Recall/Worktree/PR Proof ファザー、ブラウザ XSS/レデューサファザー、6 プロセス実 OS レースシミュレーター（`623` 並列操作、`0` 違反）、50 エピック / 1,500 カードのスケールベンチマークを搭載しています。

<details>
<summary>詳細な形式証明・ベンチマーク一覧を見る（TLA+ 状態数、全 57 Lean 4 モジュール &amp; スケール結果）</summary>

| レイヤー | スコープと証明アーティファクト | 検証結果 |
| :--- | :--- | :--- |
| **TLA+ / TLC 並行処理モデル** | [`formal/tla/`](../../formal/tla/) + [`scripts/run_tlc.py`](../../scripts/run_tlc.py)（`EOSClaimReorder.tla`, `EOSControlSync.tla`, `EOSCommunityApplicationFlow.tla`, `EOSPortfolioCsrfIsolation.tla`, `EOSWorktreeRewind.tla`, `EOSAutopilotKillSwitch.tla`, `EOSStaleLockRace.tla`, `EOSAutopilotSelfHealLoop.tla`, `EOSPolicyEpochDecisionBlock.tla`） | **`EOSClaimReorder_Fixed.cfg`：** `11,448` 状態 **PASS**；`_Buggy` は `22` 状態で `NoNestedLockDeadlock` を捕捉。<br>**`EOSControlSync_Fixed.cfg`：** `2,922,408` 状態 **PASS**；`_Buggy` は `1,824` 状態で `PauseBeatsConcurrentResume` を捕捉。<br>**`EOSCommunityApplicationFlow_Fixed.cfg`：** `401` 状態 **PASS**；`_Buggy` は `192` 状態で `RevokedNeverReplaysInvite` を捕捉。<br>**`EOSPortfolioCsrfIsolation_Fixed.cfg`：** `270` 状態 **PASS**；`_Buggy` は `39` 状態で `NoCrossRepoCsrfMutation` を捕捉。<br>**`EOSWorktreeRewind_Fixed.cfg`**、**`EOSAutopilotKillSwitch_Fixed.cfg`**、**`EOSStaleLockRace_Fixed.cfg`**、**`EOSAutopilotSelfHealLoop_Fixed.cfg`**、および **`EOSPolicyEpochDecisionBlock_Fixed.cfg`：** すべて **PASS**（失敗する `_Buggy` 反例付き、**`9` モデル / `18` 設定、計 `2,987,770` Fixed 状態 / `2,990,150` 総状態**）。 |
| **Lean 4 有限決定マトリクス証明** | [`formal/lean/`](../../formal/lean/) + [`scripts/export_eos_tables_to_lean.py`](../../scripts/export_eos_tables_to_lean.py)（`57` モジュール、`lake build`） | 稼働中 Python テーブルから自動エクスポート（`0` 乖離）、**`471` の公開定理**（`+ 71` 非公開 = 計 `542`、`425` `decide`、`0 sorry`、`0 axiom`、Mathlib ゼロ）：既存 41 モジュール（`McpProfileMatrix.lean` は `owner_readonly` 含む `25` 状態へ拡張）、`v1.9.0` の 15 モジュール、および `DestructiveGuardGateMatrix.lean`（`v1.9.1`、`9` `decide` 定理）を証明。 |
| **静的 AST & 衛生ラチェット** | [`scripts/check_eos_invariants.py`](../../scripts/check_eos_invariants.py) | `<1s` で stdlib+PyYAML 純粋性、厳格なモジュール分離、`spec_from_file_location` 許可リスト、危険 API 禁止、`epic_lock`+`board_lock` ネストゼロ、必須 HTTP `POST` セキュリティゲート、SSRF 安全リモート転送 & ループバック OTLP/埋め込み/HTTP-MCP ゲート、憲法 `Layer 0.5` & `HUMAN_ONLY_ESCAPE_TOOLS` 防壁、`eval`/正規表現なし AST、`git clean` / `git worktree remove --force` ゼロ、`eos_top.py` 必須 ANSI 除去、CI 40 文字 SHA 固定（`check_ci_supply_chain_ratchet`）、`check_dashboard_i18n_parity()`（`2,178` キー／言語 + `KNOWN_MODULES`）、`.eos-local/` 追跡シークレット／台帳ゼロ、ゼロ CDN/XSS 衛生、`PRIV-05`/`ops` PII ガード、TLA+/Lean 同期を強制。 |
| **カオスファジング & 6 プロセスシミュレーター** | [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py) + [`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py) + [`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py) + [`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py) + [`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py) + [`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py) + [`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py) + [`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py) + [`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py) + [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py) | `256` 操作の決定論的トレースファザー + `1,670+` 回の SSRF/HMAC & フェンス試行 + `v1.9.0` ガバナンス／憲法／ロールバック／自己修復／サポート／ナレッジカオスファザー + `v1.8.0` & Autopilot/Recall/Worktree/PR Proof ファザー + Node UI XSS/レデューサファザー（`120` XSS ペイロード） + **6 つの OS ワーカープロセス**（`623` 操作、`0` 違反） + **50 エピック / 1,500 カード `--scale-bench`**。 |

</details>

ローカルで検証スイートを実行します（[docs/VERIFICATION.md](../../docs/VERIFICATION.md) を参照）。

```sh
python3 scripts/check_eos_invariants.py
python3 scripts/export_eos_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ 目次へ戻る](#目次)

---

## エージェント指示・運用ルール・ダッシュボードチャット

Python CLI をインストールするだけでは不十分です — EOS は**人間とコーディングエージェントの間の共有契約（コントラクト）**です。エージェントの指示に明確なルールが読み込まれていなければ、エージェントはチャットメモリに頼り、チェックポイントを飛ばし、編集で衝突を起こしてしまいます。

EOS はリポジトリ非依存のクリーンな 4 つの指示ファイルを [`instructions/`](../../instructions/) に同梱しています。

| ファイル | 役割 | 使い方 |
| :--- | :--- | :--- |
| **[`instructions/EOS_AGENT_RULES.md`](../../instructions/EOS_AGENT_RULES.md)** | **必須**コア EOS 契約 | すべての EOS リポジトリに組み込みます。再水和（rehydration）、カード、チェックポイント、アトミックロック、オーナー受信箱規律を定義します。 |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **任意**エンジニアリングプレイブック | コンテキスト消費ゼロで受動的にインストール。スペック駆動設計、Crucible、形式的検証、軽量ルール階層化を解説。 |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | スターターリポジトリルールテンプレート | `AGENTS.md`、`CLAUDE.md`、または `.cursor/rules/eos.mdc` にマージします。 |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | 既存リポジトリ導入プロンプト | コーディングエージェントに貼り付けて、既存ドキュメントを移動せずに EOS をクリーンに導入します。 |

### ルールの優先順位と競合リンター（`epic.py check-rules`）

EOS が既存の `AGENTS.md`、`CLAUDE.md`、個人用 IDE ルールを上書きすることはありません。明確な **4 層優先順位スタック**（`Local Host Safety` → `EOS Mechanical Invariants` → `Shared Repo Contract` → `Personal User Rules`）を採用しており、乖離が起きる前にルールの競合、肥大化した常時読み込みファイル、重複したスペック名を検出する読み取り専用リンターを備えています（[ルール & 競合リンターハンドブック](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)）。

```sh
# リポジトリのルールとエピック／スペック命名を監査（CI では --strict、個人 IDE ルールを含めるには --include-global）
python3 eos/epic.py check-rules
~/.eos/bin/eos check-rules --repo /path/to/repo --include-global --strict
```

### ダッシュボードチャットとローリングメモリ

- **導入直後から `$0` でオフライン動作：** ローカルモードでは API キーゼロでライブ EOS 状態から直接質問に答え、`[Approve & Apply]` 提案を作成します。
- **独自モデルを持ち込み可能：** 必要に応じて **設定（Settings）** から環境変数名を指定して Ollama、LM Studio、OpenRouter、OpenAI、Anthropic、Gemini を接続できます（生の API キーを Git に保存することは絶対にありません）。
- **ローリング・フェーズ履歴：** 完了したフェーズをコンパクトなローカル引き継ぎサマリーへ封入することで、長い会話でも高速かつ検索可能な状態を保ちます（[ユーザーガイド](../../docs/USER_GUIDE.md)）。

[↑ 目次へ戻る](#目次)

---

## コンポーザブルなオプションモジュールと純粋 YAML ブループリント

通常のソフトウェアプロジェクトでは、オプションモジュールを有効化しなくてもそのまま動作します。特化型のワークフローが必要になったときは、8 つの依存関係ゼロのオプションモジュール（すべて**デフォルトでオフ**、SHA-256 検証済み）を自由に組み合わせられます。

- **`autopilot`** — `--with-module autopilot` でオプトイン有効化：Layer-1 セーフティカーネルと `<= 5s` キルスイッチで保護された隔離兄弟 worktree 自動ディスパッチ（`eos dispatch`）、ゼロトークン反応型イベントツリー（`eos reflex`）、検疫済み観測から分離された承認済みスキルライブラリ（`eos skills`）、および純粋 stdlib の `eos acp serve` を提供（[Autopilot・反応ツリー・スキル & ACP ハンドブック](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)）。

- **`theory`** — 理論研究リポジトリ全体で仮説、証明、反証、陳腐化した前提を追跡します（[研究 & 理論ハンドブック](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)）。
- **`lean`** — ロックされた定義、互いに素なリーフ証明ファイル、自動公理監査を使って、5〜100+ 体のエージェントによる Lean 4 定理証明を協調させます（[Lean 4 証明スウォームハンドブック](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)）。
- **`experiments`** — ロックされた評価スクリプト、greedy / beam 戦略、追記専用リーダーボードを用いて Karpathy 流 AutoResearch 最適化ループを実行します（[実験 & AutoResearch ハンドブック](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)）。
- **`releases`** — リリーストレイン、自動チェンジログ、重大度ゲート、非難なきポストモーテム（blameless postmortems）を管理します（[リリース & ポストモーテムハンドブック](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)）。
- **`ops`** — Git への PII コミットを防ぐ厳格なガード付きで、構造化された CRM とアウトリーチフォローアップの周期を運用します（[CRM・アウトリーチ & 運用ハンドブック](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)）。
- **`github_bridge`** — ラベル付き GitHub Issue を EOS カードへ冪等に同期し、SHA-256 証跡ハッシュと `epic.py verify` レシートに裏打ちされた PR 検証サマリーコメントを投稿します（[IDE プラグイン & GitHub ブリッジハンドブック](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)）。
- **`trackers`** — Jira（ADF 含む）、Linear、Trello、Notion、Salesforce/HubSpot CRM、汎用 JSON からフィルタリングしたアクティブなワーキングセットを、軽量・フェンス付き・PII 保護された EOS カードへ同期し、コンパクトな検証レシートをエクスポートします（[トラッカー & CRM ブリッジハンドブック](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)）。

EOS にはさらに **23 個の再利用可能なカードテンプレート**、**9 個のガバナンス・マンデートテンプレート**、および **14 個のマルチカード・ループブループリント**（CLI およびダッシュボードの **`+ クイック追加`** メニューから利用可能）、およびオプションのゼロ CDN **UI ハイライトデッキ** ビルダーも同梱されています（[テンプレート・ブループリント & デッキハンドブック](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)）。

```sh
# オプションモジュール付きでインストールまたはアップグレード
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# マルチカード・ループブループリントの適用、または theory 関係の照会
python eos/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python eos/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ 目次へ戻る](#目次)

---

## CLI チートシート

`eos/EOS_AGENT_RULES.md` を組み込めば、以下のカードライフサイクルコマンドのほとんどをコーディングエージェントが自動実行します。ダッシュボードの起動、作業の直接確認や誘導、健全性／セキュリティチェックの実行、Metaswarm の管理、自動化スクリプトの作成時にこのリファレンスをご活用ください。

### ダッシュボード・マルチリポジトリポートフォリオ・公開エクスポート

```sh
# 読み取り専用または書き込み可能なローカルダッシュボードを起動（厳格にループバック 127.0.0.1）
python3 eos/epic.py site serve --port 8765
python3 eos/epic.py site serve --writable --port 8765

# 単一のマルチリポジトリ・ポートフォリオスイッチャーで複数リポジトリを提供
~/.eos/bin/eos site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# 静的単一ファイル HTML スナップショット、ゼロ CDN ビルドリプレイ + SVG カード、または許可リスト限定の公開進捗ポータルを生成
python3 eos/epic.py site build --out .eos-site/index.html
python3 eos/epic.py replay --out .eos-site/build-replay.html --svg-out .eos-site/build-replay.svg
python3 eos/epic.py site export-public --out ./public-status --with-embed
```

### エピック & カードライフサイクル（エージェントが自動実行）

```sh
# 新しいエピックの初期化、または今すぐ着手可能なカードの照会
python3 eos/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 eos/epic.py ready --epic specs/EPIC_001_APP
python3 eos/epic.py brief S1-01 --epic specs/EPIC_001_APP

# 作業カード・ファーストクラスバグの作成、またはオフライン重複 ID の採番し直し
python3 eos/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 eos/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 eos/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# ファイル所有権宣言付きのアトミッククレーム（任意で兄弟 worktree を作成）、コメント、リワインド、リリース、バックログ昇格、チェックポイント
python3 eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 eos/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 eos/epic.py worktree list
python3 eos/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 eos/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 eos/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 eos/epic.py checkpoint --epic specs/EPIC_001_APP
python3 eos/epic.py recall "auth timeout"
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout
```

### テンプレート・ブループリント・オーナー受信箱

```sh
# 組み込みカードテンプレートの一覧表示と適用（crucible, formal-verify, cold-eye-align, visual-qa, ...）
python3 eos/epic.py template list
python3 eos/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# アトミックなマルチカード・ループブループリントの一覧表示と展開（hardened-epic, autoresearch, lean-proof-campaign, ...）
python3 eos/epic.py blueprint list
python3 eos/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"

# _eos/OWNER_INBOX.md への人間からの指示のキューイングおよび確認応答
python3 eos/epic.py inbox list --epic specs/EPIC_001_APP
python3 eos/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 eos/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
```

### Metaswarm ボード・予約・一時停止／再開・クラッシュリカバリ

```sh
# ライブプレゼンス確認、ボードスレッドの閲覧／検索、クロス IDE またはエピック直接メッセージ投稿
python3 eos/epic.py board status
python3 eos/epic.py board presence
python3 eos/epic.py board read --limit 20
python3 eos/epic.py board search "schema"
python3 eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 eos/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 eos/epic.py board watch --agent program-lead --wake-on-message --timeout 300

# 未作成のエピック番号・カード ID・ファイルパスのアトミック予約
python3 eos/epic.py board reserve epic --agent antigravity-coord
python3 eos/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 eos/epic.py board reservations
python3 eos/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# 緊急一時停止／再開、リアクティブな一時停止待機、非破壊ボードアーカイブ & Git 同期
python3 eos/epic.py board pause --message "Hold for schema review"
python3 eos/epic.py board watch --agent antigravity-1 --timeout 60
python3 eos/epic.py board resume --message "Schema approved"
python3 eos/epic.py board archive --confirm --reason "End of Wave 1"
python3 eos/epic.py board sync

# 停滞ロック検査（読み取り専用）、有界ダーティ worktree 差分の確認、またはクラッシュロックの一掃／回収
python3 eos/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 eos/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 eos/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 eos/epic.py sentinel set wave-1 --status READY --ci-green
python3 eos/epic.py sentinel check wave-1
```

### ヘルスチェック・検証・ルールリント・アップグレード

```sh
# ポストアップグレード・ドクター（デフォルトは読み取り専用; 任意で --fix-gitignore / --clean-junk / --ack）
python3 eos/epic.py doctor
python3 eos/epic.py doctor --fix-gitignore --clean-junk
python3 eos/epic.py doctor --ack

# ポリシースタジオ、Layer 0.5 AI 憲法、ブロック決定、ナレッジファクトリー、Wait-Human & 可逆アーカイブ
python3 eos/epic.py mandate templates --json
python3 eos/epic.py mandate constitution --json
python3 eos/epic.py decide list --status pending --json
python3 eos/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 eos/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 eos/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"
python3 eos/epic.py guard check-cmd "pytest -q" --json
python3 eos/epic.py guard freeze src/ --reason "Focused fix"
python3 eos/epic.py skills context-bill --json
python3 eos/epic.py service render --json

# 厳格エピック検証、PR 証明ゲート、レシート、証跡鮮度、バックログ整合性、プライバシーチェック & ルールリンター
python3 eos/epic.py validate --strict --epic specs/EPIC_001_APP
python3 eos/epic.py check-pr --strict
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
python3 eos/epic.py stale --strict --check-backlog
python3 eos/epic.py stale --backfill
python3 eos/epic.py check-privacy --strict
python3 eos/epic.py privacy install-hook --pre-commit --pre-push
python3 eos/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 eos/epic.py check-rules --strict
python3 eos/epic.py sim-lab --json
python3 eos/eos_sim.py --suite extended --json

# 10 秒リポジトリ導入、インストール／安全アップグレード、グローバルトラスト CLI（~/.eos/trusted/）の更新
python3 eos/epic.py init --dry-run
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/eos/scripts/install_global.py --upgrade
```

### ゼロトラストセキュリティ・デバイス予算・サンドボックス・チームガバナンス

```sh
# AI IDE で開く「前」に読み取り専用グローバルトラスト CLI から任意の外部リポジトリを検証
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# トラストポリシー、デバイスハードウェアプロファイル、ライブターミナルコントロールルーム、FinOps リーダーボード & 取り込み、Docker サンドボックスの確認
~/.eos/bin/eos trust status --repo /path/to/external-repo
~/.eos/bin/eos device detect
python3 eos/epic.py top --once --json
python3 eos/epic.py top --portfolio
~/.eos/bin/eos usage show --repo /path/to/your-repo
~/.eos/bin/eos usage show --card S1-01 --repo /path/to/your-repo
python3 eos/epic.py usage ingest --tool all --since 48 --dry-run
python3 eos/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 eos/epic.py usage leaderboard --share-card
python3 eos/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.eos/bin/eos sandbox status --repo /path/to/external-repo

# マルチユーザー招待、コントリビューター申請、メンバー管理
python3 eos/epic.py team invite --github bob --handle bob --role member
python3 eos/epic.py team applications
python3 eos/epic.py team kick bob --reason "Rotating access"
```

### ネイティブ MCP サーバー・マスターオーケストレーター・オプションモジュール

```sh
# Claude、Antigravity、Cursor、Devin、OpenCode、Cline、Roo Code、Zed、Goose、Amp、OpenClaw、VS Code 向け最小権限 MCP 設定出力または stdio 起動
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client devin
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client zed
~/.eos/bin/eos mcp serve --repo /path/to/your-repo --profile cos
~/.eos/bin/eos mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# マスターオーケストレーターのアウターループ（ステータス、ポリシー上限、監視ティック、裁定、スケプティック QA）
python3 eos/epic.py orchestrator status
python3 eos/epic.py orchestrator policy
python3 eos/epic.py orchestrator tick --json
python3 eos/epic.py orchestrator skeptic --solo --json

# オプションモジュール（--with-module で有効化時）、Autopilot/Reflex/Skills/ACP、署名付き Webhook、IDE プラグイン & UI ハイライトデッキ
python3 eos/epic.py autopilot status --json
python3 eos/epic.py autopilot budget --json
python3 eos/epic.py reflex eval --dry-run --json
python3 eos/epic.py skills list --json
python3 eos/epic.py kill-switch status --json
python3 eos/epic.py acp serve --mode readonly --exclude-private
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 eos/epic.py notify status
python3 eos/epic.py notify test --dry-run
python3 eos/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01
python3 eos/epic.py gh check-pr --strict
python3 eos/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json
python3 eos/epic.py sync plan --provider sentry --epic specs/EPIC_001_APP --from-file sentry-events.json
python3 eos/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP
python3 /path/to/eos/scripts/install_plugin.py --target antigravity --dry-run
python3 eos/epic.py lean status --epic specs/EPIC_001_LEN
python3 eos/epic.py exp leaderboard --epic specs/EPIC_001_EXP
python3 eos/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 eos/epic.py ops due --days 14
python3 eos/epic.py showcase build --epic specs/EPIC_001_APP --images-dir docs/images
```

[↑ 目次へ戻る](#目次)

---

## ドキュメントとサンプル

- **[docs/FAQ.md](../../docs/FAQ.md)** — `v1.9.1`（`eos guard`, `eos service`, 自動センチネル, Turnstile, `gstack`）、`v1.9.0` ゼロ税ガバナンス、デフォルト AI 憲法（`Layer 0.5`）、ポリシースタジオ & 因果意思決定ロールバック、Autopilot v2（`3A–3D`）、`support@epicos.dev` 2 層サポートプレーン & ループバック HTTP MCP、Git ネイティブ・ナレッジファクトリー & `O(N)` GraphRAG、外部受信箱 & デュアルメールブリッジ、`/eos-design` & `/eos-govern`、衝突、クラッシュ、セキュリティ、MCP/ACP、予算、トラッカー同期、会話フォーク、コスト、ライセンスを網羅したよくある質問集（`84` 問）
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **41 のステップバイステップ運用ハンドブック：**
  - *協調、ライフサイクル、サポート、受信箱、Worktree とスウォーム：* [バックグラウンドサービス & 自動起動（`eos service`）](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [自律プロジェクトライフサイクル](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [コミュニティ＆サポートコントロールプレーン](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [Git ネイティブ・ナレッジファクトリー](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [受信箱トリアージ & デュアルメールブリッジ](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Autopilot、反応ツリー、スキル & ACP（`v1.7.0`）](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [ローカル Metaswarm](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Worktree & `eos rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [ターミナルコントロールルーム & FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [リコール・トリガー & ベイクオフ（`v1.6.0`）](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [パワーワークフロー（`v1.5.0`）](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [プログラムオーケストレーター](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [マルチユーザー管理](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [マスターオーケストレーター](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [参謀長 MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [クラウドワーカー & サンドボックス](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [コミュニティスウォームポータル](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)
  - *エコシステム連携・トラッカー & プラグイン：* [Webhooks & 自動化ブリッジ](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [IDE プラグイン & GitHub ブリッジ](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [トラッカー & CRM ブリッジ](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch & 科学スウォーム](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md)
  - *エンジニアリング・設計・SRE と品質：* [PR 証明パケット & 信頼](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [クロスモデル検証 & スケプティック](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [厳密設計手法（`/eos-design`）](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [ホットパス計測 & 高速化](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [SRE & インシデント運用](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [ベストプラクティス & Crucible](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md) · [形式的検証](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [インシデント & リカバリ](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [既存リポジトリの導入](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [ルール & 競合リンター](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [デモプロジェクト & 衝突ラボ](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)
  - *テンプレート・モジュール & ドメイン：* [テンプレート・ブループリント & デッキ](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [カスタムモジュール開発](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [リリース & ポストモーテム](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [研究 & 理論](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [実験 & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Lean 4 証明スウォーム](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM・アウトリーチ & 運用](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [ナレッジベース & 非コードリポジトリ](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [自律ボットフリート & 企業運用](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)
- **コアリファレンスドキュメント：** [QUICKSTART.ja.md](QUICKSTART.ja.md) · [エージェント権限 & Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [ドライランプロンプト](../../instructions/DRY_RUN_PROMPT.md) · [導入プロンプト](../../instructions/GET_STARTED_PROMPT.md) · [用語集](../../docs/VOCABULARY.md) · [インストール](../../docs/INSTALLATION.md) · [ユーザーガイド](../../docs/USER_GUIDE.md) · [アーキテクチャ](../../docs/ARCHITECTURE.md) · [セキュリティモデル](../../SECURITY.md) · [検証レポート](../../docs/VERIFICATION.md) · [ドキュメントスタイルガイド](../../docs/DOCS_STYLE_GUIDE.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md)（`v0.1.0` → `v1.9.1`）
- **サンプル & プレイグラウンド：** [Demo Project](../../examples/showcase-demo/README.md) · [衝突ラボ](../../examples/collision-lab/README.md) · [SuperPlane × `Verified by EOS`](../../examples/integrations/superplane-verified-by-eos.md) · [Devin 統合ガイド](../../examples/integrations/devin-eos-integration.md) · [OpenCode](../../examples/integrations/opencode-eos-integration.md) · [OpenHands](../../examples/integrations/openhands-eos-integration.md) · [Cline & Roo Code](../../examples/integrations/cline-roo-eos-integration.md) · [Sentry & CI バグ取り込み](../../examples/integrations/sentry-ci-bug-intake.md) · [コードグラフ連携ブリッジ](../../examples/integrations/code-graph-eos-bridges.md) · [その他クライアント（Wave 2 レシピ）](../../examples/integrations/wave2-clients-eos-setup.md) · [ゼロトラストサンドボックス](../../examples/zero-trust-sandbox/README.md) · [GitHub Actions CI テンプレート](../../examples/ci/README.md) · [トラッカー同期レシピ](../../examples/integrations/trello-linear-salesforce-sync.md) · [連携レシピ](../../examples/integrations/mobile-approval-relay.md) · [Worktree](../../examples/worktrees/README.md) · [モジュール](../../modules/README.md) · [形式的検証 CI ワークフロー](../../.github/workflows/formal.yml)

[↑ 目次へ戻る](#目次)

---

## 運用上の境界

EOS はローカル・Git ネイティブなワークフロー／証跡／協調ツールであり、ホスト型のマルチテナント SaaS や分散ジョブスケジューラではありません。個々の状態書き込みは POSIX ファイルロックのもとでクラッシュアトミックであり、複数ファイルにまたがるチェックポイントは協調された単一ライター更新として保たれます。ローカルダッシュボードは厳格にループバック（`127.0.0.1` / `localhost` / `::1`）にバインドされ、CSRF 保護付きの人間用コントロールプレーンのために `--writable` を渡さない限り、デフォルトでは読み取り専用で動作します（[アーキテクチャ](../../docs/ARCHITECTURE.md) · [セキュリティモデル](../../SECURITY.md)）。

[↑ 目次へ戻る](#目次)

---

## EOS はどのように作られたか

EOS はホワイトボードの上で机上設計されたものではありません — **Cursor、Claude Code、Codex**、そして **Antigravity** を使い、エンタープライズアプリケーション、コンシューマーアプリ、個人研究プロジェクトにわたって約 **1,500 万行のコード** を書いた、約 1 年間の集中的かつ実践的なエージェント型コーディングから生まれました。その過程で、私は AI コーディングエージェントを使うチームが直面するあらゆる壁 — コンテキスト劣化、忘れ去られた決定、陳腐化した「完了」主張、セッション間で失われるスレッド、互いの作業を踏みつぶす並列エージェント — に真正面からぶつかりました。

私はまず、長いエージェントセッションをまたいでスペック駆動開発の規律を保つために EOS のカードシステムを構築し、次にそれらのパターンをこの独立した EOS リポジトリへと体系化しました。コアリポジトリが形になると、**EOS 自身を使って EOS を構築・改善する** ようになりました。そのドッグフーディングのループから、EOS の Git 駆動 Metaswarm 機能が生まれました — Antigravity 内の別々のチャットで動く複数のスウォーム（さらに Claude Code、Codex、Cursor のクロス IDE セッション）を、同じコードベース上でライブロック、追記専用の決定、ハッシュ結合された証跡、自動レビューゲートを共有する協調チームへと変えたのです。

[↑ 目次へ戻る](#目次)

---

## コントリビューション・セキュリティ・マルチエージェントクレジット

アイデア、機能リクエスト、バグ報告がありますか？[GitHub Discussions](https://github.com/novaspivack/eos/discussions) に参加するか、[GitHub Issues](https://github.com/novaspivack/eos/issues) でレポートを開いてください。プライベートなサポートやセキュリティのお問い合わせは **[support@epicos.dev](mailto:support@epicos.dev)** へどうぞ（EOS の非公開 `support_public_quarantined` バックオフィスへルーティングされます）。コミュニティからの PR は大歓迎です — **[CONTRIBUTING.md](../../CONTRIBUTING.md)** と **[SECURITY.md](../../SECURITY.md)** をご覧ください。

### マルチエージェントによる開発経緯（Provenance）

EOS は **Nova Spivack** によって開発・維持されており、マルチエージェントおよびクロス IDE ワークフロー全体で EOS 自身を用いた**ドッグフーディング**を積極的に行っています。Nova Spivack による人間のアーキテクチャ設計・デザイン・レビューとともに、EOS は複数の AI コーディングエージェントおよび IDE にまたがる協働で構築されてきました。

1. **Antigravity** — EOS `v0.1` → `v1.9.1` 全般における主要ビルダー & マルチエージェント Metaswarm オーケストレーター（`v1.9.1` Roto-Rooter 強化、`eos guard` + `/freeze`、自動センチネル、`eos service`、Turnstile フォーム、`garrytan/gstack` MIT、`57` Lean 4 / `471` 公開定理、`9` TLA+、`60` MCP ツール、`16` `--client` プリセット、`local` + `11` LLM プリセット、`19` Doctor、`14` スラッシュコマンド `/eos-govern`、`41` ハンドブック、`84` FAQ、`2,178` UI キー & `12` シナリオ Sim-Lab；さらに `v1.9.0` AI 憲法 `Layer 0.5`、ポリシースタジオ、Autopilot v2 `3A–3D` & 因果ロールバック、`support@epicos.dev`、ナレッジファクトリー `KFL`/`DEC`、`v1.8.0` `eos intake`、`eos_factory.yaml`、`/eos-design`、`v1.7.0` `autopilot`、`eos dispatch`、`<= 5s` キルスイッチ、`eos reflex`、`eos skills`、`eos acp serve`、`eos recall`、`wake_on:`、`eos bakeoff`、`Verified by EOS`、`eos rewind`）。
2. **Claude Code** — クロス IDE 共同開発、オプションの Theory & Reasoning モジュールへの貢献、マルチセッションテスト。
3. **Codex** — クロス IDE 協調テスト、CLI の洗練、コードレビュー。
4. **Grok Build（旧 Cursor）** — クロス IDE 協調テスト、ワークスペース統合、UI 反復改善。

[↑ 目次へ戻る](#目次)

---

## ライセンス

EOS は**デュアルライセンス**（`Copyright (c) 2026 Nova Spivack`）です。**[GNU Affero General Public License v3.0 (AGPL-3.0)](../../LICENSE)** のもとでオープンソースとして提供されており、非 AGPL、OEM、またはエンタープライズ条件を必要とする組織向けには**商用ライセンス**も用意されています。

- **個人・商用プロジェクトでの利用は無料：** 個人、研究者、スタートアップ、企業は、個人または商用リポジトリ内で開発／ワークフローツールとして EOS を自由にインストールして使用できます — リポジトリ管理のために `eos/epic.py` を実行しても、あなた自身のアプリケーションコードが AGPL になることは**ありません**。
- **クローズドフォークおよびホスト型 SaaS に対するコピーレフト保護：** オープンソースライセンスのもとで EOS の改変版を配布したり、改変されたネットワーク／SaaS 版 EOS を運用したりする者は、その改変の完全なソースコードを AGPL-3.0 のもとで公開しなければなりません。
- **商用ライセンス：** 非 AGPL のエンタープライズ条項、OEM 組み込み、プロプライエタリな派生物、またはホスト型商用提供のための別途商用ライセンスは、Nova Spivack より取得可能です。
- **外部コントリビューション（`CLA.md`）：** 外部からのプルリクエストには、平易な英語で書かれた **[コントリビューターライセンス契約（`CLA.md`）](../../CLA.md)** への同意が必要です（貢献の著作権はあなたに留保しつつ、`AGPL-3.0`、その他のオープンソース・ソース公開・Fair Source ライセンス、および商用またはプロプライエタリライセンス条項のもとで著作権・特許権を許諾します）。詳細は **[CONTRIBUTING.md](../../CONTRIBUTING.md)** をご覧ください。

[↑ 目次へ戻る](#目次)
