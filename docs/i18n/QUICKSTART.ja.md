<!-- cns-i18n-source: QUICKSTART.md -->
<!-- cns-i18n-source-sha256: 40841380aa1fdc360a3f1b18f8272b27ee4391c794f9f9356a1aeab866fedc54 -->
# SwarmCNS™ クイックスタート（2分で完了 — `v2.5.1`）

> [!TIP]
> **🌐 フロントドア言語（8 言語）：** 🇺🇸 [English](../../QUICKSTART.md) · 🇨🇳 [简体中文](QUICKSTART.zh-CN.md) · 🇯🇵 **日本語** · 🇰🇷 [한국어](QUICKSTART.ko.md) · 🇪🇸 [Español](QUICKSTART.es.md) · 🇧🇷 [Português](QUICKSTART.pt-BR.md) · 🇩🇪 [Deutsch](QUICKSTART.de.md) · 🇫🇷 [Français](QUICKSTART.fr.md)
>
> *この 8 ページは素早く始めるための多言語フロントドアです — インタラクティブな **SwarmCNS ダッシュボード UI** 自体は、**設定 → 言語（Settings → Language）** から **14 言語**（アラビア語・ヘブライ語 RTL を含む）に対応しています。*

> **SwarmCNS（CNS）は AI エージェント・スウォームのための中枢神経系 — エージェント版 CMS のような存在です。**
> **どの IDE やチャットでも *「card this in your CNS」* と伝えるか、`cns` / `scns` / `swarmcns` を実行してください（`cns ui` でライブダッシュボードを起動）。**

**すでにお使いの AI コーディングエージェントを 2 分以内に超強化 — クラウドサーバー不要、データベース不要、必須 API キーもゼロです。** お使いのコーディングモデルと IDE が**頭脳**であり、**SwarmCNS（CNS）**（`pip install swarmcns`、CLI：`cns` / `scns` / `swarmcns`）はリポジトリ内のプレーンな Git ファイルでそれらを結び、チャット・IDE・マシンをまたいで孤立していたエージェントに共有メモリ、`$0` ローカル反射神経、衝突防止型の協調、そして安全ホメオスタシスをもたらします。**デフォルトは軽量コア — `cns init --profile light` または `full` から始め、クロスモデル検証（`Writer != Auditor`）、ペルソナ、チーム、コンポーザブルワークフロー、パネル、ゲート、モデルルーティングは必要時にのみオプトインしてください。** このガイドは、同梱ショーケースを試す初めての方から、SwarmCNS の各種ワークフローを構築するエンジニアまでを対象としています（`v2.5.1` のリリースノートは [CHANGELOG.md](../../CHANGELOG.md#251--2026-12-17) をご覧ください）。

> **前提条件：** プロジェクトが **Git リポジトリ**（`git init`）であり、macOS または Linux 上で **Python 3.10+** と `PyYAML` が動作している必要があります。
>
> **最新情報を受け取る（任意・テレメトリなし）：** [インストールを登録してメーリングリストに参加](https://updates.swarmcns.ai)（または[お知らせ Atom フィード](https://updates.swarmcns.ai/feed.atom)を購読）できます。ダッシュボードの **設定 → 一般** からいつでも登録できます。

## 目次

1. [方法 A：コーディングエージェントによる自動セットアップ（推奨）](#1-方法-aコーディングエージェントによる自動セットアップ推奨)
2. [方法 B：手動セットアップとインストールオプション](#2-方法-b手動セットアップとインストールオプション)
3. [1 日目の基本ワークフロー](#3-1-日目の基本ワークフロー)
4. [バンドル版ショーケースの体験と安全なアップグレード](#4-バンドル版ショーケースの体験と安全なアップグレード)
5. [クイックスタート・ランブック（全 8 主要ワークフロー）](#5-クイックスタートランブック全-8-主要ワークフロー)
6. [CLI チートシート](#6-cli-チートシート)

---

## 1. 方法 A：コーディングエージェントによる自動セットアップ（推奨）

自分のリポジトリの隔離コピーで試す **100% 元に戻せるドライラン** から、**新規**または**既存**リポジトリへの本格導入まで、安心できるレベルを選べます。Git リポジトリ内で**任意の** AI コーディングエージェント（**Antigravity、Claude Code、Codex、Grok Build（旧 Cursor）、Windsurf、Gemini CLI**）を開き、次の 1 行を貼り付けてください。

### 自分のリポジトリでのリスクゼロ・ドライラン *（100% 元に戻せます）*

リポジトリを隔離された兄弟フォルダ（`../<repo>-eos-trial`）へクローンし、その試行用コピー内に完全動作する `cns/` ランタイムとリポジトリローカルのエージェントルールを組み込み、*あなた自身の実際のコードベース*上でライブダッシュボードを起動します。**元のリポジトリ、`main` ブランチ、グローバル IDE ファイルには一切変更を加えません**（完全なプレイブック：**[instructions/DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**）。

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

試用が終わったら、1 ステップで本番リポジトリへ昇格させるか、`../<repo>-eos-trial` を削除して痕跡をゼロにできます。

### リポジトリへの導入 *（新規リポジトリ、既存リポジトリ、またはアップグレード）*

**[instructions/GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)** を読み込み、1 ファイルも変更する前にルール競合を監査（`check-rules` / `doctor`）し、カスタマイズされた導入計画への承認を求め、追記するルールを可逆な `<!-- cns:start --> ... <!-- cns:end -->` マーカーで囲み（1 コミットでクリーンに導入）、すべてを検証し、ダッシュボードサーバーの起動／再起動を案内して、対話式の 5 択ネクストステップメニューで完了します。

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

[↑ 目次へ戻る](#目次)

---

## 2. 方法 B：手動セットアップとインストールオプション

すべてのインストールでは、既存の `AGENTS.md` を上書きしたり SwarmCNS 自身の `specs/` や `examples/` をコピーしたりすることなく、**完全な SwarmCNS ランタイム**（`cns/`）、エージェントルール（`CNS_AGENT_RULES.md`、`EPIC_DEVELOPMENT_DISCIPLINE.md`）、テンプレート、ブループリント、ダッシュボードアセットがコピーされます。

| インストールコマンド | インストール内容 | 最適な用途 |
| :--- | :--- | :--- |
| プレーンインストール（`--destination <repo>`） | 完全な SwarmCNS ランタイム、ルール、テンプレート、ブループリント、ダッシュボード（サンプルカードなし） | 既存リポジトリ、または実際のエピックをすぐ作成するチーム |
| 10 秒 `cns init`（`uvx swarmcns init [--profile light\|full]`） | 安全な読み取り専用リポジトリ X-Ray（`--scan-todos` オプトイン、多言語プロファイラヒント）、`--profile light`（最小コア；可逆 `cns upgrade-profile`）または `--profile full`、Gemini CLI を含む 13 クライアント対応の可逆 `<!-- cns:start -->` マーカー、厳格な `[y/N]` オプトインのバックグラウンドサービス同意、`--trial`、`--uninstall` | PyPI / `uvx` からの最速ゼロ設定オンボーディング |
| スターターインストール（`--with-starter`） | 完全な SwarmCNS ランタイム + 4 枚のサンプル導入エピック（`specs/EPIC_000_CNS`）およびスターター `specs/CNS_HOME.md` | 初回の探索や新規のサンドボックスリポジトリ |
| ドメインモジュール（`--with-module <name>`） | 複数指定可能なオプトインモジュール：`autopilot`、`experiments`、`github_bridge`、`lean`、`ops`、`releases`、`theory`、`trackers` | 特化型の Autopilot ディスパッチ、研究、GitHub Issues/PR 同期、Jira/Linear/Trello/Notion/CRM/Sentry/CI ワーキングセット、証明、リリース、運用ワークフロー |
| グローバルトラスト CLI（`scripts/install_global.py`） | 読み取り専用 `~/.cns/trusted/` + `~/.cns/bin/cns` ランチャー | マルチリポジトリ・ポートフォリオモードおよび外部リポジトリのゼロトラスト検証 |
| PyPI CLI パッケージ（`pip install swarmcns`） | ゼロトラスト・インポート分離を備えた `PATH` 上のスタンドアロン `cns` および `cns-mcp`（デフォルトはコンパクトな `core` 20 ツールプロファイル；`--profile cos` または `full` を指定可能）コマンド | 即座に使える CLI、MCP サーバー（`uvx` / `cns-mcp`）、`$0` `cns sim-lab`、Hermes / MCP レジストリクライアント |
| IDE プラグインバンドル（`scripts/install_plugin.py`） | Antigravity プラグイン（`~/.gemini/config/plugins/cns/`）または Claude/Cursor/Codex/OpenCode/Cline/Roo/Zed/Goose/Amp スニペット（`--target all --upgrade` で導入済み IDE を一括更新） | 1 コマンド MCP（`cos` `83` ツール / `core` `20` ツール）、`17` 個のネイティブ `/cns*` スラッシュコマンド（`/cns-autopilot`、`/cns-panel`、`/cns-flow`、`/cns-govern` を追加）＋ `18` 個のスキル＆軽量ポインタルール |

```sh
# uvx を使った 10 秒オンボーディング（まず --dry-run で読み取り専用 X-Ray をプレビュー；最小コアは --profile light）
uvx swarmcns init --dry-run
uvx swarmcns init --profile light

# 後から light プロファイルを full へアップグレード（既定はドライラン；--apply で 0o600 バックアップを保存）
cns upgrade-profile full --apply

# プレーンインストール — 完全な SwarmCNS ランタイムのみ、サンプルエピックなし（既存リポジトリに推奨）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# スターターインストール — 完全な SwarmCNS ランタイム + 4枚の導入用サンプルエピック（specs/EPIC_000_CNS）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# オプションのドメインモジュール（複数指定可）
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# オプションのグローバルトラスト CLI（~/.cns/bin/cns）— ポートフォリオモードと外部リポジトリ検証用
python3 /path/to/swarmcns/scripts/install_global.py
```

一時的なボード状態がコミットに混入しないよう、SwarmCNS が生成するローカルディレクトリとロックファイルをリポジトリの `.gitignore` に追加します（または `python3 cns/epic.py doctor --fix-gitignore` を実行します）。

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

続いて、`cns/CNS_AGENT_RULES.md` 内の **Section 1（Localization Checklist）** に従い、`AGENTS.cns.example.md` をツールの指示ファイル（`AGENTS.md`、`CLAUDE.md`、または `.cursor/rules/cns.mdc`）へマージし、`python3 cns/epic.py check-rules --strict` を実行してルール競合がゼロであることを確認してください。スムーズな Allow/Deny ターミナルプリセット（および任意でローカル Grok Bot アクセス）の設定は [エージェント権限](../../docs/AGENT_PERMISSIONS.md) を、設定全体の詳細は [インストールガイド](../../docs/INSTALLATION.md) をご覧ください。

[↑ 目次へ戻る](#目次)

---

## 3. 1 日目の基本ワークフロー

低レベルな `claim`、`comment`、`release` コマンドを手入力する必要はありません。`CNS_AGENT_RULES.md` をツールに組み込めば、コーディングエージェントがそれらを自動実行します。人間の実際の 1 日目の流れはわずか 4 ステップです。

1. **SwarmCNS をインストールしエージェントルールを接続する：** 上記の **方法 A（1 プロンプト）** を使うか、セクション 2 の手動インストーラーを実行し、`.gitignore` の行を追加し、ツールの指示ファイル（`AGENTS.md`、`CLAUDE.md`、または `.cursor/rules/cns.mdc`）から `cns/CNS_AGENT_RULES.md` を参照させ、必要に応じて [エージェント権限ガイド](../../docs/AGENT_PERMISSIONS.md) からターミナル許可リストを設定します。*（重複ロック：同一ワーキングツリー上で `owns_paths` が重複する場合は**デフォルトで厳格に拒否**されます。別々の `git worktree` 間では CLI の `stderr`/`--json` と MCP の `cns_claim` JSON の両方に警告が出力されます。別々の worktree 間でも重複を厳格に拒否したい場合は、`cns/cns_repo_config.yaml` に `strict_path_locks: true` を設定するか `--strict-paths` を指定してください。）*
2. **既存リポジトリへ導入 — またはエージェントと新規プロジェクトを計画する：**
   - **既存リポジトリ：** コーディングエージェントに [instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) を貼り付けると、既存の PRD・ロードマップ・コードベースを読み取り、既存ドキュメントをリネームせずにアクティブな作業を SwarmCNS エピックへ整理します（[既存リポジトリ導入ハンドブック](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)）。
   - **新規プロジェクト：** 作りたいものを説明し、コーディングエージェントに最初のエピック・スペック・作業カードを書かせます。設計の重要度が高い場合は **Crucible**（並列スペシャリストによるアーキテクチャ／セキュリティレビュー）や組み込みの `hardened-epic` ブループリントを呼び出します（[ベストプラクティス & Crucible ハンドブック](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)）。
3. **ライブダッシュボードを開く：** ローカルの書き込み可能ダッシュボード（または `scripts/install_global.py` 実行後に `~/.cns/bin/cns` 経由でマルチリポジトリ・ポートフォリオモード）を起動し、計画のレビュー、カンバンキューのドラッグ優先順位付け、**設定（Settings）**での **14 言語（アラビア語・ヘブライ語の完全 RTL 対応含む）**の切り替え、**`↗ Pop Out`** による別モニターへのタブ切り離し、保留中の判断（Decisions）の承認を行います。

```sh
# 単一リポジトリのダッシュボード（ループバック 127.0.0.1 専用）
python3 cns/epic.py site serve --writable --port 8765

# マルチリポジトリ・ポートフォリオダッシュボード（scripts/install_global.py が必要）
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

4. **コーディングエージェントまたは並列エージェントを起動する：** コーディングエージェント — あるいは並列マルチエージェントタスク（Claude Code / Codex / Cursor のサブエージェント、Antigravity `/swarm`、マルチ IDE の Metaswarm など） — に、`specs/CNS_HOME.md` から着手可能な作業を実行するよう指示します。エージェントは裏側で自動的にカードをクレームし、ファイルスコープを宣言し、ボード更新を投稿し、証跡をハッシュ化し、厳格な検証を実行します — さらにいつでも `cns recall` で過去の作業を検索したり、`$0` の `cns sim-lab` でエンジンのスモークテストを実行したりできます。

エージェントが実行する正確な CLI コマンドを確認したい場合 — またはパワーユーザー制御を直接呼び出したい場合は、下の **[6. CLI チートシート](#6-cli-チートシート)** へお進みいただくか、[ユーザーガイド](../../docs/USER_GUIDE.md) および [SwarmCNS 用語集](../../docs/VOCABULARY.md) をお読みください。

[↑ 目次へ戻る](#目次)

---

## 4. バンドル版ショーケースの体験と安全なアップグレード

自分のリポジトリを変更する前に、SwarmCNS チェックアウト内で直接 SwarmCNS のテストスイートを実行し、16 エピックの合成 **Demo Project** を探索できます。ローカルダッシュボードは厳格にループバック（`127.0.0.1`）にバインドされ、デフォルトでは読み取り専用です。

```sh
# 1. 仮想環境を作成し、オフラインテストスイートを実行
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 2. Demo Project の証跡鮮度を検証し、読み取り専用ダッシュボードを起動
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# 任意: 書き込み可能な人間用コントロールプレーンを有効にして起動
python3 framework/epic.py site serve --writable --repo examples/showcase-demo --port 8766
```

`--writable` を追加すると、ドラッグによるカンバン並べ替え、ユニバーサルカードアクション、クレーム済みカードの不変性ロック（`HTTP 409`）が有効になります。画面ごとの手順ガイドと 30 秒間のマルチ IDE 衝突ラボについては、[デモプロジェクト & 衝突ラボハンドブック](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) をご覧ください。

既存のインストールを静穏時（どのエージェントも `_cns/` を変更していないタイミング）にアップグレードするには、最新の SwarmCNS を取得して高速なワンコマンド・アップグレーダーを実行します。

```sh
# 1. 最新の SwarmCNS リリースを取得（PyPI からインストールした場合は `pip install -U swarmcns` を実行）
git -C /path/to/swarmcns pull

# 2. フレームワークコード、アセット、ルール、クイックドクター、リポジトリ単位の直近 7 日間の FinOps テレメトリーをアップグレード
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. グローバル信頼済み CLI とインストール済みの IDE プラグインを更新
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. ローカルダッシュボードを再起動してアップグレード後の UI と 1 クリックの「IDE コストを取り込む」ボタンを読み込む
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

アップグレーダーは `cns/CNS_MANIFEST.json` をローカル変更やアクティブな `in_progress` クレームと照合し（`--force` を指定しない限り危険な上書きをブロック）、高速な `--no-epics` の**ポストアップグレード・ドクター（Post-Upgrade Doctor）**を実行し、リポジトリ単位の FinOps 使用テレメトリーを自動的に更新します（スキップするには `--no-ingest`。エピックごとの完全な検証は `python3 cns/epic.py doctor` をいつでも実行できます）。

| `--upgrade` で更新されるもの | `--upgrade` で厳格に保持されるもの |
| :--- | :--- |
| フレームワークランタイム（`cns/*.py`）およびテンプレート | `cns/cns_repo_config.yaml` および `cns/cns_local_streams.yaml` |
| ダッシュボード静的アセット（`cns/site_assets/`） | `cns/ENV_PREFIX` およびカスタム `cns/footers/` |
| `cns/CNS_AGENT_RULES.md` および `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` | 既存の `AGENTS.md`、`CLAUDE.md`、およびすべての `_cns/` カード・決定記録 |

[↑ 目次へ戻る](#目次)

---

## 5. クイックスタート・ランブック（全 8 主要ワークフロー）

現在の作業スタイルに合ったコピー＆ペースト可能なランブックをお選びください。すべてのワークフローは Python 3.10+ 標準ライブラリと `PyYAML` のみを使用し、Git 管理された Markdown と YAML 上で完全にオフライン動作します。

### 自律レベルを選ぶ（レベル 0〜5）

| レベル | モード | 主なコマンド / 入口 | 安全ガードレール |
| :--- | :--- | :--- | :--- |
| **0** | **ソロ Git メモリ** | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | 儀式ゼロ、POSIX `flock`、SHA-256 検証レシート |
| **1** | **ガイド付き次カードループ** | `/cns-next` | 依存関係チェック、`owns_paths` ロック、厳格な `verify` |
| **2** | **スウォーム・チーム・パネル・ワークフロー** | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | 排他的 `owns_paths` ロック、`can_edit_code: false` ペルソナ、`awaiting: human` シールド |
| **3** | **Autopilot カナリア** | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | 隔離 Git worktree、カナリア第 1 波ロック、`basic` プロファイル、`<= 5s` キルスイッチ |
| **4** | **上限付きマルチウェーブ Autopilot** | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red 予算上限、単調 `3A` 自己修復、クロスモデル `@verifier` |
| **5** | **Reflex 継続 Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` 憲法、3 択ポリシー・スタジオ、`DEC-*` ブロック、因果ロールバック |

### ランブック 1 — ソロコーディング（1 リポジトリ・儀式ゼロ）

ソロモードはセキュリティ手続き・招待・コンテナのオーバーヘッドがゼロのまま、POSIX `flock` ロック、追記専用決定記録、ハッシュ結合された証跡鮮度を強制します。

```sh
# 1. SwarmCNS + スターターエピックを一度インストール
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 2. ローカルの書き込み可能ダッシュボードを起動（ループバック 127.0.0.1 専用）
python3 cns/epic.py site serve --writable --port 8765

# 3. 次のカードを選び、クレームし、完了後にリリース、チェックポイント、鮮度検証を実行
python3 cns/epic.py ready --epic specs/EPIC_000_CNS
python3 cns/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_CNS
python3 cns/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_CNS
python3 cns/epic.py checkpoint --epic specs/EPIC_000_CNS
python3 cns/epic.py stale --strict
```

### ランブック 2 — ローカル・マルチ IDE スウォーム / Metaswarm（同一マシン・招待不要）

招待なしで Antigravity `/swarm`、Claude Code、Codex、Grok Build（Cursor）を 1 つのリポジトリに対して同時稼働させます。コーディネーターが隔離されたワーカーブランチや worktree を起動する*前に*プライマリチェックアウト上で `epic.py claim` を実行することで、ライブロックとダッシュボードのサブウェイマップがリアルタイムに更新され、オプションの対話型プログラムオーケストレーター（`--role program-lead`）がトークン消費ゼロのリアクティブ起動によりエピック単位でライブスウォームを直接誘導できます（[ローカル Metaswarm ハンドブック](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [プログラムオーケストレーターハンドブック](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)）。

```sh
# 1. ワーカーを起動する前に未作成パスをアトミック予約し、カードをクレーム
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. IDE／チャット間で協調、ライブエピックを直接誘導、リアクティブ監視、またはセンチネル通知
python3 cns/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth schema freeze"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py check-rules --strict
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
```

### ランブック 3 — 分散 / コミュニティチームスウォーム + 埋め込み可能ポータル

ソロリポジトリおよび `team.leader` では摩擦ゼロを維持します。外部の `multi_user` Metaswarm に参加する場合や外部のコミュニティコントリビューターを受け入れる場合、SwarmCNS はリポジトリ外の読み取り専用 CLI（`~/.cns/bin/cns`）からリポジトリ整合性を検証し、コンテナサンドボックスを強制し、日次支出に上限を設け、許可リスト限定の公開ステータスウィジェットをエクスポートします（[セキュリティモデル](../../SECURITY.md) · [コミュニティスウォームポータルハンドブック](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)）。

```sh
# 1. 公式 swarmcns/swarmcns からグローバルトラスト CLI（~/.cns/bin/cns）を一度インストール
python3 /path/to/swarmcns/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. AI IDE で開く「前」に任意の外部チェックアウトを検証
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. リーダーの招待で参加（require_sandbox: true と保守的な上限を有効化）し、サンドボックス内で作業
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
~/.cns/bin/cns usage show --repo /path/to/external-repo

# 4. コミュニティコントリビューター申請（オプトイン）と許可リスト限定・PII ゼロの埋め込みポータル
python3 cns/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 cns/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 cns/epic.py team applications --status pending
python3 cns/epic.py site export-public --out .cns-public --with-embed
```

ネイティブの **Cloud Agents**（Cognition Devin、OpenHands、Grok Build / Cursor Cloud、OpenAI Codex Cloud、GitHub Codespaces）および **Elastic Cloud Docker / GPU Metaswarm ワーカーノード** は、root 所有のコンテナマーカーによって自動検出されます（[クラウドワーカー & サンドボックスハンドブック](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [サンドボックス例](../../examples/zero-trust-sandbox/README.md)）。

### ランブック 4 — Lean 4 証明スウォーム（`--with-module lean`）

凍結された `*Defs.lean` および `*Stmt.lean` インターフェース、2 段階の証明／監査カード、自動 `#print axioms` 健全性チェックを用いて、Lean 4 形式化キャンペーン全体に 5〜100+ 体のエージェントをスケールさせます（[Lean 4 証明スウォームハンドブック](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [モジュール概要](../../modules/README.md)）。

```sh
# オプションの lean モジュールをインストール、キャンペーンブループリントを適用、証明カードを同期
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 cns/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 cns/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 cns/epic.py lean status --epic specs/EPIC_001_PRV
python3 cns/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### ランブック 5 — 汎用 AutoResearch / 評価ラチェット（`--with-module experiments`）

SHA-256 でロックされた評価スクリプト、非破壊な棄却復元、`_cns/experiments/ledger.jsonl` の追記専用リーダーボードを用いて、Karpathy 流の機械的オラクル最適化ループ（`greedy` または上位 $k$ 件の `beam`）を実行します（[実験 & AutoResearch ハンドブック](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)）。

```sh
# オプションの experiments モジュールをインストール、autoresearch ブループリントを適用、評価ウェーブを実行
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 cns/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 cns/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 cns/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### ランブック 6 — Metaswarm マスターオーケストレーター / 参謀長 & アラート連携

ローカル `stdio` JSON-RPC 2.0 経由で、**OpenClaw**、**Claude Desktop / Cowork**、**Antigravity**、**Claude Code**、**Codex**、**Gemini CLI**、**Grok Build（Cursor）**、**OpenCode**、**Cline**、**Roo Code**、**VS Code / GitHub Copilot**、**Windsurf**、**Zed**、**Block Goose**、**Sourcegraph Amp**、またはカスタム MCP エージェント（**Factory**、**Jules**、**LangGraph**、**CrewAI**、**Google ADK**、**OpenAI Agents SDK**、**PydanticAI** — [エージェントフレームワークレシピ](../../examples/integrations/agent-frameworks/README.md) を参照）を接続します（`16` 種類の `--client` プリセット）。ポートフォリオモードで複数リポジトリを監視し、単調ポリシー上限とリアルタイムアラートのもとでスウォームを誘導できます（[参謀長 MCP ハンドブック](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [マスターオーケストレーターハンドブック](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)）。

```sh
# 1. ユーザーレベルの MCP 設定を生成（リポジトリローカルの .mcp.json は絶対にコミットしないこと）
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode

# 2. アウターループ・マスターオーケストレーター（監視ティック、worktree 競合裁定、スケプティック QA）
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 cns/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --json

# 3. マルチリポジトリ・ポートフォリオダッシュボード + オプトインのブラウザデスクトップアラート（🔔 Alerts）
python3 cns/epic.py site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos /path/to/repo-a --port 8765
```

| MCP プロファイル | 工具数 / ツール数 | 機能と安全境界 |
| :--- | :--- | :--- |
| **`core`** *（cns-mcp デフォルト）* | `20` ツール | コンパクトなデフォルト `cns-mcp` プロファイル（読み取り `8` + 受信 `2` [`cns_intake_add`, `cns_intake_resolve`] + CoS 書き込み `8` [`cns_card_status`, `cns_card_archive`] + claim/release `2`）；完全なツールセットを使うには `--profile cos` または `--profile full` を指定してください。 |
| **`readonly`** | `43` ツール | ステータス、クロスエピック整合プリフライト（`cns_preflight_check`）、次バッチトリアージ（`cns_next_batch`）、バックグラウンドチェーン状態（`cns_chain_status`）、フォローオン台帳（`cns_followon_list`）、ローカル戦略ダイジェスト（`cns_strategy_digest`）、アンビエントピア状態（`cns_ambient_status`）、OpenAPI 仕様一覧（`cns_openapi_list`）、アップストリームドリフト・レーダー（`cns_upstream_status`）、ワンコール Autopilot 要約（`cns_autopilot_report`）、着手可能キュー、カード読み取り、`O(N)` GraphRAG メモリ検索（`cns_recall_related`）、バックログ整理・一括プレビュー＆セルフハウスキーピングのドライラン計画（`cns_backlog_hygiene`、`cns_bulk_preview`、`cns_housekeep_plan`）、ペルソナ／チーム／ワークフロー確認（`cns_personas_catalog`、`cns_teams_list`、`cns_workflows_list`、`cns_workflow_plan`）、モデルルーター＆スキルカタログ状態（`cns_models_status`、`cns_skills_catalog_search`）、クロスリポジトリ状態（`cns_cross_repo_status`）、`L0..L4` チェック（`cns_mandate_check_change`）、Autopilot／反応ツリー／スキル状態、PR 証明ゲート（`cns_check_pr_proof`）、リンクされた worktree 検査、FinOps リーダーボード、ダーティ worktree 差分、検索、ボードスナップショット、トラスト／使用量チェック、ルール／センチネル／オーケストレーターティック、Webhook ステータス、PII 編集済み `cns_ops_due`、および `8` つのプライバシーフィルタ済み `cns://` リソース。 |
| **`owner_readonly`** | `43` ツール | 同じ `43` 個の読み取り専用ツールに加え、ループバック HTTP MCP（`cns mcp serve --transport http`）経由のリモート個人アシスタント向けオーナー承認済みプライベートストリーム読み取りアクセスを提供。 |
| **`inbox_only`** | `2` ツール | ブラインド受信（`cns_intake_add`）と作成者限定の解決クローズ（`cns_intake_resolve`、`inbox_intake` 階層）。外部メールブリッジ、`support@swarmcns.ai` バックオフィス、Google Workspace Gemini、ソーシャル/Slack/Discord ボット向けで、すべての `read`・`cos_write`・`execution_claim`・`resources/list` を拒否します。 |
| **`cos`** *（プラグインプリセット）* | `84` ツール | 隔離受信とクローズ（`cns_intake_add`、`cns_intake_resolve`）、フォローオン登録・トリアージ（`cns_followon_add`、`cns_followon_resolve`）、カード状態更新（`cns_card_status`）、アンビエント競合のどこでも解決（`cns_ambient_conflict_resolve`）、ガバナンス付き OpenAPI 呼び出し（`cns_openapi_call`）、隔離された外部スキル提案（`cns_skills_propose_external`）、カード／バグ／コメント追加、アトミックなバックログ昇格（`cns_promote_card`）、オプトインの `$0` セルフハウスキーピング（`cns_housekeep_run`）、worktree GC（`cns_worktree_gc`）、リセット前アーカイブによるリワインド（`cns_rewind_card`）、可逆カードアーカイブ／ゴミ箱（`cns_card_archive`/`unarchive`/`trash`/`restore`）、`<= 5s` グローバルキルスイッチ（`cns_kill_switch_trigger`）、ポリシー提案、`DEC-*` 解決、`wait-human`、`$0` 返信ドラフト＆メールアクション、オーナー受信箱指示、ボード投稿、一時停止／再開、センチネル、競合裁定、スケプティック QA、チェックポイントを追加。 |
| **`full`** | `86` ツール | `cns_claim` と `cns_release` を追加。型付き `effect_class`・`outcome_state` メタデータを備え、すべての安全・憲法・クオータゲートを強制し、`HUMAN_ONLY_ESCAPE_TOOLS` を全 `6` プロファイルで拒否します。 |

- **厳格な非 Autopilot ゼロ税デフォルト + オプトイン・ガバナンス：** `/cns-govern` または `cns/mandates.yaml` で有効化するまで、SwarmCNS はガバナンス負荷や `DOC-19` 警告を一切発生させません（有効化後はエージェント不変の `Layer 0.5` デフォルト SwarmCNS AI 憲法、9 つのマンデートテンプレート、8 つの単調ダイヤル、因果意思決定ロールバックが保護します）。[自律プロジェクトライフサイクルハンドブック](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)をご覧ください。

> [!TIP]
> **スマート 3 層モデルルーティング（連続 Autopilot を有効化する前に）：** 常にあなたの選択です — アーキテクチャや検証品質を犠牲にすることなく連続無人実行を高速かつ低コストに保つため、3 つの層を組み合わせてください：
> 1. **`$0` 決定論的レイヤー：** ポーリング、トリアージ、イベントフィルタリングには `cns reflex` と `wake_on:` トリガーを使用します（`$0` LLM トークン）。
> 2. **連続ループ向けローカル／低コストホストモデル：** 長時間の無人 `cns dispatch` Autopilot ループは、高価なフロンティアモデルではなくローカルホストモデル（**Ollama**、**LM Studio**、**vLLM**）や低コストのホストモデル（**DeepSeek**、**OpenRouter** Flash/mini）へルーティングすることを推奨します。
> 3. **高度な判断にフロンティアモデル：** フロンティアモデルは設計（`/cns-design`）、複雑な複数ファイルデバッグ、独立したクロスモデル `@verifier` 監査（`Writer != Auditor`）に温存します。[Autopilot・反応ツリー・スキル & ACP ハンドブック](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)をご覧ください。

- **リアルタイムアラート：** ダッシュボードヘッダーの **`🔔 Alerts`** をクリックすると、新規判断依頼、センチネル、一時停止、100% エピック完了時にブラウザデスクトップ通知を受け取れます。OpenClaw のチャットリレー（Telegram、WhatsApp、Slack、Discord）や定期メールダイジェストと `cos_daily_briefing`・`cns_ops_due` を組み合わせることもできます。

### ランブック 7 — Demo Project、Advanced Test Lab & 30 秒衝突ラボ

16 エピックの **Demo Project** を探索したり、組み込みカードテンプレートやループブループリントを確認したり、`$0` の 8 スイート **Advanced Test Lab** と 20〜50 エージェント規模ベンチマーク（[examples/advanced-test-lab/](../../examples/advanced-test-lab/README.md)）を実行したり、30 秒の **Collision Lab** でライブマルチ IDE 協調のストレステストを行ったり、SwarmCNS の静的 AST・形式的検証チェックをローカルで実行したりできます（[検証レポート](../../docs/VERIFICATION.md) · [形式的検証ハンドブック](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)）。

```sh
# 1. 16 エピックの Demo Project を体験し、28 個のカードテンプレート / 9 個のガバナンステンプレート / 24 個のループブループリント（19 エンジニアリング + 5 業種別）/ 4 個のスターターワークフロー / 5 チーム / 13 個のオプションペルソナを確認
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py mandate templates --json
python3 framework/epic.py blueprint list
python3 framework/epic.py blueprint list --category vertical
python3 framework/epic.py workflow list
python3 framework/epic.py teams list
python3 framework/epic.py personas catalog
python3 framework/epic.py methodology list --json

# 2. 使い捨てのマルチ IDE Collision Lab、6 プロセス Metaswarm シミュレーター、または $0 Advanced Test Lab + 50 エージェント規模ハーネスを起動
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json

# 3. SwarmCNS リポジトリ内で <1s の静的 AST ラチェットおよび Lean/TLA+ 形式同期チェックを実行
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
```

### ランブック 8 — 安全な Autopilot 試行（`/cns-autopilot`・ステータス要約・`$0` Test Lab）

まず **レベル 3〜5** を `$0` で安全に試し、`cns autopilot report` でステータス要約を確認するか、必須の事前確認付きで `/cns-autopilot` を起動してください（[Autopilot & ACP ハンドブック](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [自律プロジェクトライフサイクルハンドブック](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)）：

```sh
# 1. 決定論的な Autopilot・ブレーカー・パネル・チーム・ワークフローの全スイートを $0 で安全に試行
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json

# 2. 自分のリポジトリで Autopilot 実行可否・権限上限・ステータス要約を事前プレビュー（$0）
python3 framework/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 framework/epic.py autopilot report --since 24h --history 10 --json

# 3. 必要時に 4 層オーケストレーションを有効化（13 ペルソナ、5 チーム、パネル、コンポーザブルワークフロー）
python3 framework/epic.py personas catalog
python3 framework/epic.py teams list
python3 framework/epic.py panel formats --json
python3 framework/epic.py workflow list
```

**次のステップ：** [FAQ](../../docs/FAQ.md)（`112` 問）に目を通すか、[47 の運用ハンドブック](../../docs/handbooks/README.md)（[アップストリームドリフト・レーダー & 自動メンテナンス](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)、[外部ボット & 自動化ストリーム](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)、[ワークフロー・チーム・ペルソナ & 弁証法パネル](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)、[品質ゲート・リモートリース & フォークモード](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)、[ブレイクスルー発見 & 弁証法パネル](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md)、[モデルルーティング & API キー](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)、[自律プロジェクトライフサイクル](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)、[コミュニティ＆サポートコントロールプレーン](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md)、[バックグラウンドサービス & 自動起動](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)、[Git ネイティブ・ナレッジファクトリー](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)、[受信箱トリアージ & メールブリッジ](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)、[ホットパス計測 & 高速化](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md)、[厳密設計（`/cns-design`）](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md)、[SRE & インシデント運用](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)、[Autopilot、反応ツリー、スキル & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)、[ハイブリッドリコール、`wake_on:` トリガー、ベイクオフ & Sim-Lab](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)、[PR Proof Packets & 信頼](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)、[クロスモデル検証 & Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)、[Worktree & `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)、[ターミナルコントロールルーム & FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)、[パワーワークフロー（`v1.5.0`）](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md)、[トラッカー & CRM ブリッジ](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)、[CRM と業務運営](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)、および[自律ボットフリート & 企業運用](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) を含む）を探索し、[エージェントターミナル権限](../../docs/AGENT_PERMISSIONS.md)、[セキュリティモデル](../../SECURITY.md)（プライベートサポート：`support@swarmcns.ai`）、[アーキテクチャガイド](../../docs/ARCHITECTURE.md) をご覧ください。必要に応じて `cns upstream init`（初期値 OFF）を有効化すれば、外部 CLI・MCP 仕様・SDK アダプターの更新をノイズなしで監視できます。

[↑ 目次へ戻る](#目次)

---

## 6. CLI チートシート

`cns/CNS_AGENT_RULES.md` を接続すれば、以下のカードライフサイクルコマンドのほとんどをコーディングエージェントが自動実行します。ダッシュボードの起動、作業の直接誘導、健全性／セキュリティチェックの実行、Metaswarm の協調、自動化スクリプトの作成時にこのセクションをご活用ください。

### ダッシュボード・マルチリポジトリポートフォリオ・公開エクスポート

```sh
# 読み取り専用または書き込み可能なローカルダッシュボードを起動（厳格にループバック 127.0.0.1）
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# 単一のマルチリポジトリ・ポートフォリオスイッチャーで複数リポジトリを提供
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# 静的単一ファイル HTML スナップショット、ゼロ CDN ビルドリプレイ + SVG カード、または許可リスト限定の公開進捗ポータルを生成
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### エピック & カードライフサイクル（エージェントが自動実行）

```sh
# 新しいエピックの初期化、関連履歴の検索、または今すぐ着手可能なカードの照会
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py ready --epic specs/EPIC_001_APP --score
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# 作業カード、`< 3s` ファストパスのプライベートカード、ファーストクラスバグの作成、またはオフライン重複 ID の採番し直し
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py new --private --auto-id --title "Capture partner idea" --scope "Draft notes" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene
python3 cns/epic.py bulk --all-epics
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# ファイル所有権宣言付きのアトミッククレーム（任意で兄弟 worktree を作成）、コメント、リワインド、リリース、バックログ昇格、チェックポイント
python3 cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 cns/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 cns/epic.py worktree list
python3 cns/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 cns/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

### テンプレート・ブループリント・オーナー受信箱

```sh
# 組み込みカードテンプレートの一覧表示と適用（crucible, formal-verify, cold-eye-align, visual-qa, ...）
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# アトミックなマルチカード・ループブループリントの一覧表示と展開（hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, solo-founder, research-desk, ...）
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint list --category vertical
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# _cns/OWNER_INBOX.md への人間からの指示のキューイングおよび確認応答
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1

# Stream #1 受信箱で隔離された INB-* 項目を投入・メール同期・トリアージ
python3 cns/epic.py intake add --title "Investigate retry spike" --body "Observed 502s on edge relay"
python3 cns/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --confirm

# 宣言的 cns_factory.yaml 設定のエクスポート・プラン・適用
python3 cns/epic.py factory export --output cns_factory.yaml
python3 cns/epic.py factory plan --file cns_factory.yaml
```

### Metaswarm ボード・予約・一時停止／再開・クラッシュリカバリ

```sh
# ライブプレゼンス確認、ボードスレッドの閲覧／検索、クロス IDE またはエピック直接メッセージ投稿
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300

# 未作成のエピック番号・カード ID・ファイルパスのアトミック予約
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# 緊急一時停止／再開、リアクティブな一時停止待機、非破壊ボードアーカイブ & Git 同期
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# 単一オーケストレーター・バックグラウンドスウォームチェーン＆永続フォローオン台帳
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
python3 cns/epic.py chain status
python3 cns/epic.py chain setup --dry-run
python3 cns/epic.py followon list
python3 cns/epic.py followon summary --json

# 停滞ロック検査（読み取り専用）、有界ダーティ worktree 差分の確認、またはクラッシュロックの一掃／回収
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### ヘルスチェック・検証・ルールリント・アップグレード

```sh
# ポストアップグレード・ドクター（`DOC-01`..`DOC-21`、デフォルトは読み取り専用; 任意で --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack）および非破壊 Shipped GC
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# 厳格エピック検証、PR 証明ゲート、オプトイン Plan/QA ゲート、レシート、証跡鮮度、バックログ整合性、プライバシーチェック、依存関係ハイジーン & ルールリンター
python3 cns/epic.py validate --strict --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --strict
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py plan-gate check S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py preflight --epic specs/EPIC_001_APP --json
python3 cns/epic.py today --json
python3 cns/epic.py find --since 24h
python3 cns/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate check S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate devcontainer S1-01 --epic specs/EPIC_001_APP --image python:3.12-slim -- pytest -q
python3 cns/epic.py knowledge coverage --json
python3 cns/epic.py deps list
python3 cns/epic.py deps check --scan-imports
python3 cns/epic.py digest --weekly --days 7
python3 cns/epic.py digest --strategy --days 7 --max-lines 120 --max-tokens 1500
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
python3 cns/epic.py sim-lab --json
python3 cns/cns_sim.py --suite extended --json
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py stale --backfill
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py privacy posture --json
python3 cns/epic.py audit-public --strict --json
python3 cns/epic.py privacy install-hook --pre-commit --pre-push
python3 cns/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 cns/epic.py check-rules --strict

# 10 秒リポジトリ導入、インストール／安全アップグレード、グローバルトラスト CLI（~/.cns/trusted/）の更新
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### ゼロトラストセキュリティ・デバイス予算・サンドボックス・チームガバナンス

```sh
# AI IDE で開く「前」に読み取り専用グローバルトラスト CLI から任意の外部リポジトリを検証
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# トラストポリシー、デバイスハードウェアプロファイル、ライブターミナルコントロールルーム、FinOps リーダーボード & 取り込み、Docker サンドボックスの確認
~/.cns/bin/cns trust status --repo /path/to/external-repo
~/.cns/bin/cns device detect
python3 cns/epic.py top --once --json
python3 cns/epic.py top --portfolio --once --plain
~/.cns/bin/cns usage show --repo /path/to/your-repo
~/.cns/bin/cns usage show --card S1-01 --repo /path/to/your-repo
python3 cns/epic.py usage ingest --tool all --since 48 --dry-run
python3 cns/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 cns/epic.py usage leaderboard --share-card
python3 cns/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.cns/bin/cns sandbox status --repo /path/to/external-repo
~/.cns/bin/cns sandbox reviewer --dry-run --repo /path/to/external-repo
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py lease acquire S1-01 --epic specs/EPIC_001_APP --holder agent-1

# マルチユーザー招待、コントリビューター申請、メンバー管理
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### ネイティブ MCP サーバー・マスターオーケストレーター・オプションモジュール

```sh
# Claude、Antigravity、Cursor、Codex、Devin、OpenCode、Cline、Roo Code、Zed、Goose、Amp、OpenClaw、VS Code 向け最小権限 MCP 設定出力または stdio 起動
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client amp
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# マスターオーケストレーターのアウターループ（ステータス、ポリシー上限、監視ティック、裁定、スケプティック QA）
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# オプションモジュール（--with-module で有効化時）、Autopilot/Reflex/Skills/ACP、署名付き Webhook、IDE プラグイン & UI ハイライトデッキ
python3 cns/epic.py autopilot status --json
python3 cns/epic.py autopilot report --since 24h --history 10 --json
python3 cns/epic.py autopilot unquarantine --all --json
python3 cns/epic.py autopilot budget --json
python3 cns/epic.py reflex eval --dry-run --json
python3 cns/epic.py skills list --json
python3 cns/epic.py kill-switch status --json
python3 cns/epic.py acp serve --mode readonly --exclude-private
python3 cns/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 cns/epic.py notify status
python3 cns/epic.py notify test --dry-run
python3 cns/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue.json --fork --dry-run
python3 cns/epic.py gh check-pr --strict
python3 cns/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json
python3 cns/epic.py sync plan --provider sentry --epic specs/EPIC_001_APP --from-file sentry-events.json
python3 cns/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity --dry-run
python3 cns/epic.py lean status --epic specs/EPIC_001_LEN
python3 cns/epic.py exp leaderboard --epic specs/EPIC_001_EXP
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate constitution --json
python3 cns/epic.py decide list --status pending --json
python3 cns/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 cns/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 cns/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"
python3 cns/epic.py guard check-cmd "pytest -q" --json
python3 cns/epic.py guard freeze src/ --reason "Focused debugging"
python3 cns/epic.py skills context-bill --json
python3 cns/epic.py skills catalog list
python3 cns/epic.py models status --json
python3 cns/epic.py personas list
python3 cns/epic.py personas catalog
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"
python3 cns/epic.py service render --json
python3 cns/epic.py ops due --days 14
python3 cns/epic.py showcase build --epic specs/EPIC_001_APP --images-dir docs/images
python3 cns/epic.py upstream init --dry-run
python3 cns/epic.py upstream status --json
python3 cns/epic.py upstream check --dry-run --json
```

[↑ 目次へ戻る](#目次)
