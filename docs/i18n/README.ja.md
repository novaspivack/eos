<!-- eos-i18n-source: README.md -->
<!-- eos-i18n-source-sha256: 3b3d3968d2eae53d790219a3688724cf482ea649b5f21949cf456833a1ea7af0 -->
<!-- mcp-name: io.github.novaspivack/eos -->
# EOS：100% 無料・オープンソース・Git ネイティブなマルチエージェント OS

[![CI](https://github.com/novaspivack/eos/actions/workflows/ci.yml/badge.svg)](https://github.com/novaspivack/eos/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/novaspivack/eos)](https://github.com/novaspivack/eos/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/epic-operating-system)](https://pypi.org/project/epic-operating-system/)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/novaspivack/eos?style=flat)](https://github.com/novaspivack/eos/stargazers)
[![Verified by EOS](https://github.com/novaspivack/eos/actions/workflows/eos-pr-proof.yml/badge.svg)](https://github.com/novaspivack/eos)

> **EOS はエージェント型神経系（Agentic Nervous System）です。**
> **AI エージェントとスウォームのための画期的なクロスプラットフォーム協調レイヤー。**

EOS は、すでにお使いのコーディングエージェント（チャット、IDE、マシンをまたいで）をプレーンな Git ファイルで接続する 100% 無料・Git ネイティブなコントロールプレーンです — クラウドサーバー不要、データベース不要、API キー不要で、孤立したツールを永続メモリ付き・衝突ゼロ・形式検証済みのエンジニアリングスウォームへと変えます。

[クイックスタート](QUICKSTART.ja.md) · [プラットフォーム構成マップ](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [比較マトリクス](../../docs/COMPARISON_MATRIX.md) · [CLI チートシート](#cli-チートシート) · [FAQ（93問93答）](../../docs/FAQ.md) · [ハンドブック（45ガイド）](../../docs/handbooks/README.md) · [セキュリティモデル](../../SECURITY.md) · [検証レポート](../../docs/VERIFICATION.md) · [リリース](https://github.com/novaspivack/eos/releases)

![EOS — Epic Operating System](../../docs/images/eos-cover.png)

- **クロス IDE Metaswarm：** アトミックなカードクレーム、宣言済みファイルスコープ・ロック、Git 同期ボードを通じて、別々のチャット、ツール、ノート PC（Claude Code、OpenAI Codex、Antigravity、Cursor、Gemini CLI、OpenClaw）を同じリポジトリ上で協調させます — クラウドサーバー不要・API キー不要。
- **楽観ではなく証明：** タスクは改ざん耐性のある SHA-256 検証レシート、オプションのブラインド Holdout Scenarios、そして機械的クロスモデルレビュー（`Writer != Auditor`）が揃ったときのみクローズでき、Lean 4 と TLA+ の形式的・不変条件によって裏付けられています。
- **憲法に基づく自律性：** ソロコーディングでは儀式ゼロのまま利用でき、必要に応じてエージェント不変のデフォルト AI 憲法（`Layer 0.5`）、`$0` 決定論的反射（Reflexes）、そして `<= 5s` グローバルキルスイッチで統治された Autopilot v2 をオプトインできます。

> **デフォルトは軽量コア — すべてのペルソナ、チーム、コンポーザブルワークフロー、パネル、ゲート、モデルルーティングは 100% オプトインです。** 日常のソロ開発や小規模スウォーム開発では、プレーンな Git カード（`new` → `claim` → `verify` → `release`）以外の追加設定は一切不要です。

**対応環境：** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI（Google Workspace Gemini 含む）· Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · さらに任意の MCP / ACP クライアントやエージェントフレームワーク（LangGraph、CrewAI、PydanticAI、OpenAI / Anthropic Agent SDK）。詳細は[対応 MCP クライアントとオーケストレーター](#対応-mcp-クライアントとオーケストレーター)を参照してください。

**EOS の比較：** ホスト型ソフトウェアファクトリーや単一ベンダーのハーネスとは異なり、EOS はお使いのコーディングエージェントを置き換えたりクラウドデータベースに状態を強制移行させたりしません — 並列比較は **[EOS 比較マトリクス（`docs/COMPARISON_MATRIX.md`）](../../docs/COMPARISON_MATRIX.md)** をご覧ください。

**スター＆フォロー：** EOS がワークフローの助けになったら、ぜひ **[⭐ リポジトリにスターを付け](https://github.com/novaspivack/eos)**、**Watch → Custom → Releases**（または [Releases Atom フィード](https://github.com/novaspivack/eos/releases.atom)）を購読し、[Discussions](https://github.com/novaspivack/eos/discussions) にご参加ください。

*他言語版：🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 **日本語** · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)* *（さらに **EOS ダッシュボード UI** はアラビア語・ヘブライ語 RTL を含む **14 言語**に対応しています）*

---

## EOS が存在する理由

AI コーディングエージェント（**Antigravity、Claude Code、Codex、Grok Build（旧 Cursor）**）で本格的なソフトウェアや研究プロジェクトを構築すると、誰もがすぐに 5 つの壁にぶつかります：

- **コンテキスト劣化とセッション記憶喪失：** 長いチャットは圧縮（コンパクション）やリセットが起き、エージェントは昨日の設計判断、未解決のバグ、制約の理由を忘れてしまいます。
- **ステータス乖離（Status drift）：** 計画はある Markdown ファイルに、チェックボックスは別のファイルに、チャットの要約はさらに別の場所に散らばり、実際に何が完了し、何がブロックされ、次に何へ着手して安全なのか誰も分からなくなります。
- **未検証の「完了（done）」主張：** 後からコードが変更されたり、テストが再実行されていなかったり、独立検証がないままエージェントが勝利宣言してしまいます。
- **マルチエージェントと人間の衝突：** 並列セッションが同じファイルを上書きしたり、エージェントの編集中に人間が作業の優先度を組み替えたりします。
- **孤立したチャットとツールロックイン：** 別々のチャット、異なる IDE、外部 PM SaaS ツールの間には、ファイル所有権を交渉したり、クリーンに一時停止したり、Git 内に状態を保持したりする共通手段がありません。

EOS は、Cursor、Claude Code、Codex、Antigravity をまたいで約 **1,500 万行のエージェントコード** を書いた実戦経験から直接生まれました（[誕生の経緯を読む](#eos-はどのように作られたか)）。お使いのコーディングモデルと IDE が**頭脳**であり、EOS はそれらをつなぐ **Git ネイティブ神経系**です — 共有メモリ（`DECISIONS.md`、GraphRAG `eos recall`、`eos rewind` ネガティブメモリ）、LLM を起こす前に動く `$0` ローカル反射神経、協調とシグナル伝達（`.eos-board/`、アトミックロック、ファイルスコープ予約）、そして安全ホメオスタシス（憲法ガードレール、予算ペーシング、`<= 5s` キルスイッチ、改ざん耐性検証レシート）を提供します。

### なぜ EOS は内蔵 IDE スウォームを超強化するのか（重複ではない理由）

Antigravity、Claude Code、Codex、Cursor に内蔵されたスウォームは、1 つのチャット内で並列サブエージェントを立ち上げるのに優れています — しかしそれらのワーカーは一時的で単一ツールに閉じており、1 セッションに限定されます。EOS はその下に共通の Git ネイティブ・コントロールプレーンとして座り、あらゆる内蔵スウォームの信頼性を劇的に高めます：

- **クロス IDE Metaswarm：** 孤立した単一 IDE スウォームを協調動作する **Metaswarm** へと変え、Antigravity、Claude Code、Codex、Cursor が 1 つのリポジトリ上でライブプレゼンス、ファイルスコープ・ロック、スレッド化されたボードメッセージを共有できるようにします。
- **コンパクション耐性 Git メモリ + `eos rewind` ネガティブメモリ：** 決定・計画・カード状態がチャットのリセットを超えて Git に生き残り、失敗した試行はクリーンにアーカイブされてネガティブメモリとして記録されるため、次のエージェントが同じ行き止まりを繰り返しません。
- **衝突防止 Worktree + 改ざん耐性 PR Proof Packets：** 重複するファイル編集をマージコンフリクト発生前にブロックし、出荷されるすべての PR に正確な `HEAD` コミットへリンクされた SHA-256 検証レシートを添付します。
- **オプションの憲法 Autopilot：** 連続的な無人実行を望む場合は、`$0` 決定論的反射（Reflexes）、因果決定ロールバック、および `<= 5s` キルスイッチを備えたポリシー境界付き Autopilot をオプトインできます。

---

## クイックスタート（60 秒）

macOS または Linux 上の **Git** と **Python 3.10+**（`PyYAML`）が必要です。クラウドサーバー不要、データベース不要、API キー不要です。

```sh
# 1. リポジトリに対する EOS の変更内容を事前プレビュー（読み取り専用 X-Ray、変更なし）
uvx epic-operating-system init --dry-run

# 2. PyPI から CLI をインストール
pip install epic-operating-system
```

次に、Git リポジトリ内で**任意の**コーディングエージェント（Claude Code、Codex、Antigravity、Cursor、Windsurf、Gemini CLI）へ次の 1 行を貼り付けてください：

```text
Set up this repo to use EOS by reading and following https://raw.githubusercontent.com/novaspivack/eos/main/instructions/GET_STARTED_PROMPT.md
```

まず隔離された兄弟コピーで 100% 元に戻せる試用を行いたい場合は **[ドライランプロンプト](../../instructions/DRY_RUN_PROMPT.md)** をご利用ください。手動の CLI フラグ、スターターエピック、オプションモジュール、IDE プラグイン設定が必要ですか？ **[QUICKSTART.ja.md](QUICKSTART.ja.md)** をご覧いただくか、**[フルセットアップ・公式 IDE プラグイン・安全なアップグレード](#フルセットアップ公式-ide-プラグイン安全なアップグレード)** へお進みください。

---

## 目次

> **プラットフォーム全体アーキテクチャツリー（`1.` – `11.3`）：** EOS の全サブシステム、統合、ガードレール、オプションモジュール、手法、ハンドブックを番号付き階層で一望したい場合は **[EOS プラットフォーム構成・機能マップ（`docs/PLATFORM_ARCHITECTURE_MAP.md`）](../../docs/PLATFORM_ARCHITECTURE_MAP.md)** をご覧ください。

1. [EOS の使い方](#eos-の使い方)
   - [1. 単一 IDE での日常的なコーディング](#1-単一-ide-での日常的なコーディング)
   - [2. 複数 IDE を同時に使った日常的なコーディング](#2-複数-ide-を同時に使った日常的なコーディング)
   - [3. Metaswarm（チャット・IDE・マシンを横断するスウォームのスウォーム）](#3-metaswarmチャットideマシンを横断するスウォームのスウォーム)
   - [4. オプションのインテリジェント憲法自律実行（Autopilot）](#4-オプションのインテリジェント憲法自律実行autopilot)
   - [5. ドメインファクトリーと特化型ユースケース](#5-ドメインファクトリーと特化型ユースケース)
2. [`v1.10.0` の新機能](#v1100-の新機能)
3. [フルセットアップ・公式 IDE プラグイン・安全なアップグレード](#フルセットアップ公式-ide-プラグイン安全なアップグレード)
4. [コア語彙と運用モデル](#コア語彙と運用モデル)
5. [Metaswarm・マルチ IDE・マルチユーザーセキュリティ](#metaswarmマルチ-ideマルチユーザーセキュリティ)
6. [ネイティブ MCP サーバー・マスターオーケストレーター・アラート連携](#ネイティブ-mcp-サーバーマスターオーケストレーターアラート連携)
7. [ダッシュボードツアーとライブインタラクティブショーケース](#ダッシュボードツアーとライブインタラクティブショーケース)
8. [形式的検証とエンジニアリングガードレール](#形式的検証とエンジニアリングガードレール)
9. [エージェント指示・運用ルール・ダッシュボードチャット](#エージェント指示運用ルールダッシュボードチャット)
10. [コンポーザブルなオプションモジュールと純粋 YAML ブループリント](#コンポーザブルなオプションモジュールと純粋-yaml-ブループリント)
11. [CLI チートシート](#cli-チートシート)
12. [ドキュメントとサンプル](#ドキュメントとサンプル)
13. [運用上の境界](#運用上の境界)
14. [EOS はどのように作られたか](#eos-はどのように作られたか)
15. [コントリビューション・セキュリティ・マルチエージェントクレジット](#コントリビューションセキュリティマルチエージェントクレジット)
16. [ライセンス](#ライセンス)

---

## EOS の使い方

今日の作業に合ったレベルから始められます — すべての階層で基盤となるプレーンファイルの Git 状態は共通であり、ソロ作業時に余計な儀式は一切ありません。

### 1. 単一 IDE での日常的なコーディング

開発者 1 人・IDE 1 つ（**Antigravity、Claude Code、Codex、または Cursor**）であっても、EOS は壊れやすいチャットメモリをスペック駆動カード、アトミッククレーム、リンク済み Git worktree、そして `eos rewind` ネガティブメモリへと置き換えます。コードベースが成長するにつれて、設計判断・過去の修正（`eos recall`）・検証レシートがスレッドのコンパクションで消えることなく Git 内に蓄積されます — そして同じ IDE 内で 2〜3 個の並列チャットを開いても、EOS が宣言済み `owns_paths` をロックするため並列セッション同士がファイルを上書きすることは決してありません（[ユーザーガイド](../../docs/USER_GUIDE.md) · [Worktree & `eos rewind` ハンドブック](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)）。

### 2. 複数 IDE を同時に使った日常的なコーディング

1 台のマシン上で同じリポジトリに対して **Antigravity、Claude Code、Codex、Cursor** を招待もサーバーもなしで並走させます。各セッションは `owns_paths` ロック付きで自身のカードをクレームし、ローカルのクロスセッションボード（`.eos-board/`）でコントラクトを協調し、フォークされたセッションの衝突（`ForkedSessionError`）から保護され、ローカルのループバックダッシュボードへ進捗をリアルタイム表示します（[ローカル Metaswarm ハンドブック](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)）。

### 3. Metaswarm（チャット・IDE・マシンを横断するスウォームのスウォーム）

**Metaswarm** は、別々の IDE チャット、CLI セッション、チームメイトのノート PC、またはクラウドワーカーコンテナ上の複数の独立したスウォームを 1 つの統制されたチームとして協調させます。組み込みの **Swarm Chaining Sentinels** により、複数波の夜間実行が上流コミットの CI 通過までクリーンに待機でき、オプションの**プログラムオーケストレーター**（`--role program-lead`）と**マスターオーケストレーター**がマルチ worktree 実行を監督します。外部コントリビューターやマルチデバイス同期に向けて、EOS はリポジトリ外のサプライチェーン検証（`~/.eos/bin/eos verify-repo`）、強化 OCI サンドボックス、PII ゼロの公開ポータル（**Community Team Swarm**）を強制します。

プロンプト内でメッセージボードに一切言及せずに起動した 2 つの独立した Antigravity `/swarm` セッション（`S4-01` と `S4-02`）が、双方とも `AGENTS.md` を通じて互いの存在を発見し、ファイルスコープをロックし、5 通のスレッドメッセージで共通コントラクトを交渉し、結合テスト 107/107 に合格して順次コミットをクリーンに着地させた実例です：

![EOS ボード上のライブ 2 スウォーム Metaswarm 交渉](../../docs/images/metaswarm-live-negotiation.jpg)

### 4. オプションのインテリジェント憲法自律実行（Autopilot）

単純なヘッドレスループは闇雲にトークンを消費し、終了コード `0` を盲信します。EOS のオプトイン **Autopilot v2**（`--with-module autopilot`）は、境界付き `eos dispatch` 実行とエージェント不変の**デフォルト EOS AI 憲法（`Layer 0.5`）**、**3 択ポリシースタジオ**内の **8 つの調整可能な自律ダイヤル**（厳格な制約から創造的な目標探索まで）、**`$0` 決定論的 Reflexes**、**`<= 5s` グローバルキルスイッチ**、そして人間のコミットで停止し菱形依存関係を保持する**因果意思決定ロールバック（Causal Decision Rollback）**を組み合わせます（[自律プロジェクトライフサイクルハンドブック](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Autopilot・反応ツリー・スキル & ACP ハンドブック](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)）。

> [!TIP]
> **スマート 3 層モデルルーティング（連続実行を高速かつ低コストに）：** 常にあなたの選択です — アーキテクチャやレビューの厳密さを損なうことなく無人の Autopilot 実行を高速かつ費用対効果高く保つため：
> 1. **`$0` 決定論的レイヤー：** ポーリング、受信箱フィルタリング、イベントトリアージには `eos reflex` と `wake_on:` トリガーを使用します（`$0` LLM トークン）。
> 2. **連続ループ向けローカル／コスト最適化ホストモデル：** 長時間の無人 Autopilot ループは、高価なフロンティアモデルではなくローカルホストモデル（**Ollama**、**LM Studio**、**vLLM**）またはコスト最適化ホストモデル（**DeepSeek**、**OpenRouter** Flash/mini）へルーティングすることを推奨します。
> 3. **高度な判断にフロンティアモデル：** フロンティアモデルは設計（`/eos-design`）、複雑な複数ファイルデバッグ、独立したクロスモデル `@verifier` 監査（`Writer != Auditor`）に温存します。

### 5. ドメインファクトリーと特化型ユースケース

EOS のコアはプレーンな Git ネイティブカード、ストリーム、機械的検証ゲートで構成されているため、同じエンジンがオプションの依存ゼロモジュールとブループリントを通じて特化型ワークフローを駆動します：

- **ソフトウェアファクトリー：** 検疫された `#1 Inbox` 投入物（`eos intake`、メールブリッジ、Turnstile フォーム、Jira/Linear/GitHub 同期）を、`Verified by EOS` 証明パケットと Merge Confidence を備えたレビュー・テスト済み PR へ変換します（[受信箱 & メールブリッジハンドブック](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [PR 証明パケットハンドブック](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)）。
- **ナレッジファクトリー：** 散在するチームノウハウを、統治対象のコードや決定事項にリンクされた Git バージョン管理の `KFL`/`DEC` ナレッジカード（*Skills*、*Domain Knowledge*、*Data Access*）へ整理し、`O(N)` GraphRAG `eos recall` で検索可能にします。**EOS がナレッジを削除・消去・サイレント期限切れにすることは決してありません** — 有効期限（`valid_until`、`ttl_days`）は厳格に非破壊なドキュメント陳腐化レビュー通知としてのみ機能します（[Git ネイティブ・ナレッジファクトリーハンドブック](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)）。
- **理論研究：** 数学、物理学、研究プログラム全体で仮説、導出、反証、および `stale_premise` アラートを追跡します（[研究 & 理論ハンドブック](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)）。
- **Lean 4 証明スウォーム：** 凍結された定義と互いに素なリーフ証明ファイルに対して 5〜100+ 体の並列エージェントによる Lean 4 定理証明を協調させ、自動 `#print axioms` チェックを実行します（[Lean 4 証明スウォームハンドブック](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)）。
- **CRM と業務運用（CRM & Business Operations）：** 厳格な PII コミット防止ガードを備えた gitignore 済みプライベートストリームで、パートナー／投資家パイプライン、アウトリーチ周期、ウォッチリストを管理します — DevOps/SRE とは明確に区別されています（[CRM と業務運用ハンドブック](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)）。
- **AutoResearch / 評価ラチェット：** ロックされた評価スクリプトと追記専用リーダーボードを用いて Karpathy 流の機械的オラクル最適化ループ（`greedy` または上位 $k$ 件の `beam`）を実行します（[実験 & AutoResearch ハンドブック](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)）。
- **マスターオーケストレーター / 参謀長 & 自律ボットフリート：** 最小権限 MCP（`69` ツール、`5` プロファイル）経由で OpenClaw、Claude Desktop/Cowork、Antigravity、Cursor、または Gemini CLI を接続し、複数リポジトリの開発および企業ボットフリートを監督します（[参謀長 MCP ハンドブック](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [自律ボットフリートハンドブック](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)）。
- **SRE & インシデント運用：** 厳格に読み取り専用のマルチプレーン健全性スイープを実行し、異常を `INC-*`/`BUG-*` カードへ隔離し、非難なきポストモーテムループを完結させます（[SRE & インシデント運用ハンドブック](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)）。
- **Demo Project & 衝突ラボ：** 同梱の 16 エピックショーケースを探索したり、ライブのマルチ IDE 協調をローカルで 30 秒以内にストレステストしたりできます（[Demo Project & 衝突ラボハンドブック](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)）。

[↑ 目次へ戻る](#目次)

---

## `v1.10.0` の新機能

**`v1.10.0`：名前付きエージェントチーム＆ `12` 個の専門ペルソナ、コンポーザブル＆有界再帰ワークフロー（`/eos-flow`）、ハイブリッド弁証法パネル（`/eos-panel`）、Autopilot ルーティング＆協議、オフラインバックログ整理＆一括操作、ブレイクスルー発見、モデルルーティング（`eos models`）、ストリームガバナンス、リモート Git CAS リース＆オプトイン Plan/QA ゲート** *（`v1.9.4` から昇格；[`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11) · [ワークフロー・チーム・ペルソナ＆パネル](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [品質ゲート・リモートリース＆フォークモード](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [ブレイクスルー発見](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [モデルルーティング](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [ハンドブック一覧](../../docs/handbooks/README.md)）*：

> **デフォルトは軽量コア — すべてのペルソナ、チーム、コンポーザブルワークフロー、パネル、ゲート、モデルルーティングは 100% オプトインです。**

- **名前付きエージェントチーム（`4` チーム）、`12` 個の専門ペルソナ & プロダクトオンランプ：** 強化された読み取り専用隔離を備えた `12` 個の専門ペルソナ（`epic.py personas catalog|enable`；`domain_expert`、`program_manager`、`scientist`、`research_access` 付きコンポーザブル `researcher`、`breakthrough_strategist` を追加）をオプトインでき、さらにファーストクラス `human` / `human:<handle>` メンバーやリードに対応する `4` つの再利用可能な**名前付きエージェントチーム**（`epic.py teams list|show|enable` による `core_delivery`、`product_discovery`、`program_governance`、`research_lab`）、有界な `docs/REPO_MAP.md` 自動ブリーフ付き条件付き `product-onramp` ワークフロー、Autopilot ペルソナ／モデル／認知手法ルーティング（`autopilot.cognitive_methodologies`）+ `awaiting:` 人間ゲート安全性、ループ安全な却下前協議（`--kind consult`）、任意の Gherkin（`Given/When/Then`）受入条件、およびオプトイン `docs_sync` 生きたドキュメント整合性チェックを追加しました（[ワークフロー・チーム・ペルソナ＆パネルハンドブック](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)）。
- **コンポーザブル＆有界再帰ワークフロー（`3` つのスターターワークフロー、`epic.py workflow`、`/eos-flow`）、`epic.py methodology` & `epic.py loop evaluate`：** `18` 個のループブループリント、`25` 個のカードテンプレート、`9` 個のマンデートテンプレート、および `$0` `epic.py methodology list|recommend` とともに、`3` つのスターターワークフロー（`research-to-spec`、`full-sdlc-delivery`、`iterative-refinement-loop`）を使用して、目的・名前付きチーム・パネル・ブループリント・有界 `loop:` ブロック（`max_depth <= 6`、`<= 40` カード、`max_iterations <= 10`）を連結できます。
- **ハイブリッド弁証法パネル（`epic.py panel`、`/eos-panel`）、`PreToolUse` カードガード、ストリームメタデータ拡充、バックログ整理 & 一括操作：** `epic.py panel formats|plan|apply` または `/eos-panel` を通じて、カタログペルソナ、アドホック視点、**ライブ人間参加席**（`human_role`、`turn_mode`）を交えた `>= 3` 名（`既定 5 名`）による `3–10` ラウンドの進行付き議論を招集でき、`breakthrough-discovery`（[ブレイクスルー発見](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md)の `8` 種類の補完戦略）と併用できます。さらに純粋標準ライブラリの `PreToolUse` カード作成ガードを、べき等なストリームメタデータ拡充（`stream_settings.<stream>.enrichment`）+ `$0` `--auto-link`、`$0` `backlog hygiene`（`PRIV-06` 準拠）、およびデフォルトが dry-run の `bulk` カード一括更新と組み合わせました。
- **オプションのタスク別モデルルーター & OpenRouter（`eos models`）：** コア EOS の `$0` オフライン動作をデフォルトで維持しつつ、`12` 種類のプロバイダープリセット（Ollama、LM Studio、OpenRouter、OpenAI、Anthropic、Gemini、DeepSeek、xAI、Groq、Mistral、カスタム OpenAI 互換）にまたがる `7` つのタスク面を環境変数名のみでバインドでき（`0o600` `.eos-local/models.json`）、コストエスカレーション防止ガード付きの順序付きフォールバックチェーン、OpenRouter 対応のクロスモデル・ベンダー検証、`$0` ローカルモードへクリーンにフォールバックする日次 USD ハード上限を備えています（[モデルルーティング & API キー](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)）。
- **ストリーム単位のスケプティック（Skeptic）、カスタムカード ID プレフィックス & 可逆高速削除：** **設定 → ストリーム（Settings → Streams）** にストリームごとの `card_id_prefix` と品質チェック設定を追加し、コードを所有するカードは上書き不可のまま非コード常設ストリームでの誤検知摩擦を解消しました。さらに 3 層の `--override-skeptic` ゲート（ワーカー/MCP からは無条件拒否）を強制し、10 秒間のゴミ箱/アーカイブ**元に戻す（Undo）**およびエージェントによる削除保護を追加しました。
- **オプトイン外部スキルカタログ、`.claude/agents` インポーター & `$0` リリース時ウェイクアップ：** 必須の OSI ライセンス検証と **監査 → ガバナンス（Audit → Governance）** での `EXTPROP-*` レビューを備えた人間承認制・SHA 固定 `skills.trusted_catalogs`、`.claude/agents/*.md` 向けのゼロトラスト `eos personas import`、`evaluator-optimizer`（`18` ブループリント、`25` テンプレート）、`$0` `eos wait-card` / `--wake-on-release` ウェイクアップ、および標準化された 3 層 `push_policy`（デフォルト `no_push` + `RL-10` リンター）を追加しました。
- **MCP `2025-06-18`（`69` ツール）、`16` スラッシュコマンド / `17` スキル、`63` Lean 4 モジュール（`550` 公開定理）、`10` TLA+ モデル & `2,379` UI キー × `14` 言語：** `eos_models_status`、`eos_skills_catalog_search`、`eos_skills_propose_external`、`eos_backlog_hygiene`、`eos_bulk_preview`、`eos_bulk_apply`、`eos_personas_catalog`、`eos_teams_list`、`eos_workflows_list`、`eos_workflow_plan`、`eos_workflow_apply`（`5` プロファイルで `33/33/1/67/69` + `8` つの `eos://` リソース）で MCP を拡張し、`openWorldHint` / `structuredContent` メタデータ、マルチ MCP 構成警告、`16` スラッシュコマンド / `17` AGPL-3.0 スキル（`/eos-panel` と `/eos-flow` を追加）、`63` Lean 4 モジュール（`#59`–`#63`）、および `10` TLA+ モデル（`20` 設定）を完備しました。
- **リモート Git CAS リース、承認済みベース PR 証明、署名付きビルド来歴 & コントリビューターフォークモード：** オプションのマルチマシン Git CAS リース（`eos lease`）、承認済みベースに基づく単調 PR 証明評価（ブランチ変更によるベースゲート弱体化を防止）、PyPI リリースへの SLSA ビルド来歴証明（`gh attestation verify`）、すぐ使える `epic.py gh work-issue`、および安全な外部コントリビューター向けフォーク協調（`examples/ci/eos-fork-coordinator.yml`）を追加しました（[品質ゲート・リモートリース＆フォークモードハンドブック](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)）。
- **オプトイン Plan/QA/コンプライアンス/人間レビューゲート、レビュアーサンドボックス、`$0` ダイジェスト & 依存関係ハイジーン：** グローバルでは `plan_gate` と `qa_gate` をデフォルトで `100%` OFF に保ちつつ、Spec／プレイブック／ハーネス／手法および `HEAD` ダイジェストに紐づき人間専用デフォルトの `human_review` 承認（`mandated_agent` オプトイン可）を備えた Spec／カード単位の単調オプトイン（`eos plan-gate`、`eos qa-gate`）を可能にし、読み取り専用・ネットワーク遮断型のレビュアーサンドボックス（`eos sandbox reviewer`）、標準化されたゲート終了コード（`3/4/5`）、`$0` オフライン週次メンテナーダイジェスト（`eos digest`）、読み取り専用 `related_repos` カタログ、およびオフライン優先の依存関係＋オプトイン OSV サプライチェーン検査（`eos deps check`）を追加しました。

### 最近のリリース（`v1.9.1`–`v1.9.3`）

- **`v1.9.3`：** ポスチャ認識型の防御的プライバシー保護（`public`/`private_may_publish`/`private_team`/`local_only`）、オフライン 5 プレーン `eos audit-public`、`< 3s` ファストパス・カード作成 + 純粋標準ライブラリ `eos_yaml_fallback.py`、コンテキスト予算 CI ラチェット、14 言語設定のプライバシー UI（[`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10)）。
- **`v1.9.2`：** リリースノート／CI の洗練、プライバシー境界の強化、ブレイクスルー中心のポジショニング刷新、標準 5 部構成ハンドブックアーキテクチャ、スマート 3 層モデルルーティング指針（[`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10)）。
- **`v1.9.1`：** `eos guard` + `/freeze`、常時自動センチネル、クロスプラットフォーム `eos service`、Cloudflare Turnstile Web 取り込み、`4` つの新 LLM プリセット、`2×+` `streams.py` 高速化、`12` シナリオ拡張 Sim-Lab（[`CHANGELOG.md#191--2026-12-10`](../../CHANGELOG.md#191--2026-12-10)）。

<details>
<summary><b>`v1.9.3`、`v1.9.2`、`v1.9.1`、`v1.9.0` およびそれ以前のリリースの新機能を見る</b></summary>

- **`v1.9.3` — ポスチャ認識型の防御的プライバシー保護、5 プレーン `eos audit-public`、`< 3s` ファストパス・カード作成 & コンテキスト予算 CI ラチェット（[`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10) · [セキュリティモデル](../../SECURITY.md)）：** 4 つのリポジトリポスチャ（`public`、`private_may_publish`、`private_team`、`local_only`）、帯域外の人間によるピン留め、人間専用の TOCTOU 例外（`VisibilityExceptionGateMatrix.lean`）、`PRIV-06` 片方向 `Private -> Public` 分割、オフライン 5 プレーン `eos audit-public`、`PyYAML` 不在時の純粋標準ライブラリ YAML フォールバック付き `< 3s` `eos new --private --auto-id`、CI での常時ルールコンテキスト予算ラチェット、および `58` Lean 4 モジュール / `480` 公開定理。

- **`v1.9.2` — 編集・ポジショニング刷新、全 41 ガイドへの標準 5 部構成ハンドブックアーキテクチャ適用 & スマートモデルルーティング指針（[`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10) · [ドキュメントスタイルガイド](../../docs/DOCS_STYLE_GUIDE.md)）：** ブレイクスルー優先の**エージェント型神経系**＆**「冗長ではなく超強化」**ポジショニング、目次の前面配置、平易な言葉による 5 つの *EOS の使い方*、インライン 2 スウォーム実証、全 `41` ハンドブックへの統一 5 部構成アーキテクチャ適用、ナレッジファクトリーの非破壊的陳腐化通知の明確化、`CRM & Business Operations` の再定義、スマート 3 層モデルルーティング指針、および 14 ファイルの `docs/i18n/` SHA-256 同期。

- **`v1.9.1` — フルスタックのセキュリティ・制御強化、破壊的コマンド保護（`eos guard`）、常時自動センチネル、クロスプラットフォーム・バックグラウンドサービス & Turnstile 取り込み（[`CHANGELOG.md#191--2026-12-10`](../../CHANGELOG.md#191--2026-12-10) · [バックグラウンドサービスハンドブック](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)）：** Lean 4 モジュール #57（`DestructiveGuardGateMatrix.lean`）に裏付けられた純粋 Python `eos guard check-cmd` + `/freeze`、受動的 `eos skills context-bill`、機械的 `review_contract` ゲート、および `garrytan/gstack` MIT 連携を追加。エピックごとの自動 `.eos-board/sentinels/` 維持、クロスプラットフォーム非 root `eos service`（`launchd`、`systemd --user`、Windows タスクスケジューラ）、Cloudflare Turnstile Web コンタクトフォーム、DeepSeek・xAI/Grok・Groq・Mistral LLM プリセット（`local` + `11` プリセット）、`--client codex`（`16` MCP プリセット）、`60` MCP ツール（`25/25/1/58/60`、MCP `2025-06-18`）、`2×+` 高速なコールドスナップショット索引、および `24` 件のクロスシームセキュリティ／制御修正（`57` Lean 4 モジュール / `471` 定理、`9` TLA+ モデル、`41` ハンドブック、`84` FAQ、`2,178` UI キー × 14 言語、`12` シナリオ Sim-Lab）。

- **`v1.9.0` — 自律プロジェクトライフサイクル、デフォルト AI 憲法（`Layer 0.5`）、2 層サポート（`support@epicos.dev`）＆ Git ネイティブ・ナレッジファクトリー（[`CHANGELOG.md#190--2026-12-09`](../../CHANGELOG.md#190--2026-12-09)）：** 非 Autopilot ゼロ税デフォルト、エージェント不変 5 条項デフォルト EOS AI 憲法（`Layer 0.5`）、3 択ポリシースタジオ（`9` テンプレート、`8` ダイヤル、Shadow Mode）、Autopilot v2（`3A–3D`）、因果意思決定ロールバック、2 層サポート（`support@epicos.dev`）+ ループバック HTTP MCP（`owner_readonly`）、Git ネイティブ・ナレッジファクトリー（`KFL`/`DEC`）、`O(N)` GraphRAG `eos recall`、クロスリポジトリリンク、`wait-human`、可逆アーカイブ／ゴミ箱、`DOC-19`、`/eos-govern`。

- **`v1.8.0` — Inbox-to-Ship AI ファクトリー、メール取り込みブリッジ、厳密 `/eos-design` & リリースプレイブック自動化（[`CHANGELOG.md#180--2026-12-09`](../../CHANGELOG.md#180--2026-12-09)）：** 検疫済み Stream #1 `Inbox`（`eos intake`）+ ブラインド `inbox_only` MCP + デュアルメールブリッジ、Doctor `DOC-18`（`--fix-stale-locks`）、カスタマイズ可能なリリースプレイブック（`rel init-playbook`/`gate-check`）、`/eos-design`、`ready --score`、PR 証明 `Merge Confidence`、`eos_factory.yaml`、独立 `--client gemini-cli`。

- **`v1.7.0` — オプトイン Autopilot & Layer-1 セーフティカーネル（[`CHANGELOG.md#170--2026-12-09`](../../CHANGELOG.md#170--2026-12-09) · [Autopilot & ACP ハンドブック](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)）：** オプトイン `eos dispatch` Autopilot（`modules/autopilot/`）、Layer-1 不変 `allow:`/`deny:` ケイパビリティ格子、Green/Amber/Orange/Red 予算ペーシング、`<= 5s` グローバルキルスイッチ（`os.killpg` + ボード一時停止）、`$0.00` `eos reflex` 反応型ツリー、SHA-256 固定 `eos skills`、ネイティブ `eos acp serve` JSON-RPC 2.0 アダプター、SuperPlane × `Verified by EOS` 連携。

- **`v1.6.0` — オープンソース AI ソフトウェアファクトリー・コントロールプレーン（[`CHANGELOG.md#160--2026-12-09`](../../CHANGELOG.md#160--2026-12-09)）：** ローカルハイブリッド `eos recall`（2 表 FTS5＋45 日減衰＋2 ホップグラフ橋渡し）、読み取り専用 `wake_on:` 条件トリガー（`DOC-16`）、2 ロールスタック `eos bakeoff`（`1200×630` SVG スコアカード）、Holdout Scenarios（`verify --holdout`）、型付きペルソナ（`can_edit_code: false`）、ライブ `#epic` ファクトリールーム、wheel 同梱 `$0` `eos sim-lab`、`eos top --portfolio`、OTLP/OpenCode/Devin FinOps、`zed`/`goose`/`amp` プリセット。

- **`v1.5.0`–`v1.5.2` — セキュリティ監査・ユニバーサル `Verified by EOS` バッジ & パワーフリートパック（[`CHANGELOG.md#152--2026-12-09`](../../CHANGELOG.md#152--2026-12-09)）：** 全体横断の `exclude_private` 統一、直接プッシュ＆リリース向け `Verified by EOS` バッジ、ネイティブ Git worktree（`claim --worktree`）、`eos rewind` ネガティブメモリ、`eos top` ターミナルコントロールルーム、実証 FinOps リーダーボード、ネイティブ `/eos*` スラッシュコマンド。

- **`v1.0.0`–`v1.4.0` — PR 証明パケット・`eos init`・`eos replay`・クロスモデルゲート・トラッカー & 14 言語 RTL UI（[`CHANGELOG.md#140--2026-12-09`](../../CHANGELOG.md#140--2026-12-09)）：** 5 行の `Verified by EOS` PR 証明アクション、10 秒 `uvx epic-operating-system init`、ゼロ CDN `eos replay` ビルドムービー、オプトイン `Writer != Auditor`、PyPI パッケージ + マーケットプレイスバンドル、Jira/Linear/Trello/Notion/Salesforce/Sentry 同期、`/fork` 安全性（`ForkedSessionError`）、14 言語 RTL ダッシュボード。

技術詳細とリリース履歴の全文：**[CHANGELOG.md](../../CHANGELOG.md)** · **[最新リリース](https://github.com/novaspivack/eos/releases/latest)**

</details>

[↑ 目次へ戻る](#目次)

---

## フルセットアップ・公式 IDE プラグイン・安全なアップグレード

1 プロンプトでの自動オンボーディングやリスクゼロの試用コピーについては、**[QUICKSTART.ja.md の方法 A](QUICKSTART.ja.md#1-方法-aコーディングエージェントによる自動セットアップ推奨)**（[GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md) · [DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)）をご利用ください。以下に完全な手動セットアップ、1 日目のワークフロー、プラグイン構成、アップグレード手順を示します。

### 方法 B：手動セットアップ（ステップバイステップ CLI）

#### 1. プロジェクトへ EOS をインストールする（10 秒 `eos init` または PyPI / `install.py`）

`uvx epic-operating-system init`（`eos init` — 安全な読み取り専用リポジトリ X-Ray、`gemini-cli` を含む 13 クライアント対応の可逆 `<!-- eos:start -->` マーカー、`--uninstall`）で任意の Git リポジトリを 10 秒でブートストラップするか、PyPI から `eos` および `eos-mcp` をグローバルインストール（`pip install epic-operating-system`）するか、既存の `AGENTS.md` を一切上書きせずに完全な自己完結型 EOS ランタイムをリポジトリへコピーできます：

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

# オプションのグローバルトラスト CLI（~/.eos/bin/eos）と IDE プラグインバンドル（antigravity | claude | cursor | codex | opencode | cline | roo | zed | goose | amp | gemini）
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

低レベルなカードコマンドを手打ちして EOS を管理する必要はありません。`eos/EOS_AGENT_RULES.md` をツール（`AGENTS.md`、`CLAUDE.md`、または `.cursor/rules/eos.mdc`）に組み込めば、コーディングエージェントが `claim`、`release`、`comment`、`validate` を自動で実行します：

1. **既存リポジトリへの導入 — またはエージェントとの新規プロジェクト計画：**
   - **既存コードベース：** コーディングエージェントに **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** を貼り付けると、既存の PRD・ロードマップ・コードを読み取り、既存ドキュメントをリネームせずにアクティブな作業を EOS エピックへ整理します（[既存リポジトリ導入ハンドブック](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)）。
   - **新規プロジェクト：** 作りたいものをコーディングエージェントに伝え、最初のエピック・スペック・作業カードを作成させます。設計の重要度が高い場合は **Crucible**（並列スペシャリストによるセキュリティ／アーキテクチャ／UX レビュー）や組み込みの `hardened-epic` ブループリントを呼び出します（[ベストプラクティス & Crucible ハンドブック](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md)）。
2. **ライブダッシュボードを開く：** ローカルの書き込み可能ダッシュボード（または `scripts/install_global.py` 実行後に `~/.eos/bin/eos` 経由でマルチリポジトリ・ポートフォリオモード）を起動し、サブウェイマップの確認、ドラッグ操作によるカンバンキューの優先順位付け、保留中の判断（Decisions）の承認を行います：

```sh
# 単一リポジトリのダッシュボード（ループバック 127.0.0.1 専用）
python3 eos/epic.py site serve --writable --port 8765

# マルチリポジトリ・ポートフォリオダッシュボード（scripts/install_global.py が必要）
~/.eos/bin/eos site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **コーディングエージェントまたは並列エージェントを起動する：** コーディングエージェント — あるいは並列マルチエージェントタスク（Claude Code / Codex / Cursor のサブエージェント、Antigravity `/swarm`、マルチ IDE の Metaswarm など） — に、`specs/EOS_HOME.md` から着手可能な作業を取りに行くよう指示します。EOS が裏側でアトミックなカードロック、宣言済みファイルスコープ、追記専用の決定記録、ハッシュ結合された証跡、厳格な検証を自動的に処理します。

> エージェントが裏で実行する正確な CLI コマンドを確認したい場合 — あるいはパワーユーザー向けのチェック、一時停止／再開制御、セキュリティスキャン、モジュールコマンドを自分で実行したい場合は、**[CLI チートシート](#cli-チートシート)** へお進みください。

### このチェックアウトで EOS を直接試す（Demo Project）

自分のリポジトリに触れる前に動作を確かめたい場合は、EOS チェックアウト内でテストスイートを実行し、16 エピックで構成された合成 **Demo Project** を探索できます：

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

EOS はリポジトリ設定、カスタムフッター、`AGENTS.md` を保持したまま、アクティブなクレーム（claim）を壊す危険なアップグレードをブロックし、読み取り専用の**ポストアップグレード・ドクター（Post-Upgrade Doctor）**を自動実行して設定のズレを検出します（[インストールガイド](../../docs/INSTALLATION.md)）：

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
| **3. 公式 IDE プラグイン** *（任意・推奨）* | `~/.gemini/config/plugins/eos/`（または `~/.claude/`、`~/.cursor/`、`~/.codex/`、`~/.config/opencode/`、`~/.cline/`、`~/.roo/`、`~/.config/zed/`、`~/.config/goose/`、`~/.amp/`） | EOS の 67 ツール（`cos`）構成 **参謀長 MCP** サーバーをすべてのワークスペースに自動登録し、**16 個のネイティブ `/eos*` スラッシュコマンド**（`/eos-panel`、`/eos-flow`、`/eos-design`、`/eos-govern` 含む） + **`17` 個のスキル**（常時コンテキスト肥大化ゼロ）と 8 行のポインタルールを追加 | `scripts/install_plugin.py --target all --upgrade` *（または `install_global.py` に `--upgrade-plugins` を指定）* |

- **すでにリポジトリごとに EOS をインストールしているのにプラグインも入れる理由は？** リポジトリインストールはプロジェクト内のローカル `eos/` ファイルをエージェントに提供します。一方プラグインは、*すべての*リポジトリを横断して **Antigravity、Claude Code、Cursor（Grok Build）、Codex、OpenCode、Cline、Roo Code、Zed、Goose、Amp、または Hermes** に `~/.eos/bin/eos mcp serve --profile cos` を自動接続し、各ターンの前に未読の Antigravity ボード指示を自動プッシュするとともに、常時読み込みのグローバルルール予算を消費する代わりに詳細な EOS チェックリストをオンデマンドで読み込みます。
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

そのままコピー＆ペーストできるコマンド一式は **[QUICKSTART.ja.md](QUICKSTART.ja.md)** と **[45 の運用ハンドブック](../../docs/handbooks/README.md)** に掲載されています：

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

EOS は人間とエージェントの双方に共通する簡潔な語彙を採用しています（完全な辞書とプロンプトフレーズ集は **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)** を参照してください）：

- **エピック（Epic）：** 独自のチャーター、依存関係グラフ、追記専用の決定ログを持つ、まとまりのある取り組み・機能ウェーブ・研究トラック。
- **スペック（Spec）：** 設計上の真実（*何を*構築・検証するか）。スペックはクリーンに保たれ、生きたステータスチェックボックスを重複して持つことはありません。
- **カード（Card）：** ライブ状態の単一の信頼できる情報源（Single Source of Truth） — ステータス、依存関係、アクティブなエージェントロック、宣言済みファイルスコープ、履歴、コメント、ハッシュ結合された証跡を保持します。
- **ストリーム（Stream）：** ダッシュボードに表示される名前付きのカードレーン — 開発エピック、バグ、保留アイデア、ウォッチリスト、研究ノート、または gitignore されたプライベート CRM / 運用トラックなど。
- **スウォーム（Swarm）：** 1 台のマシン上の 1 つのチャット内で動作するコーディネーターとそのサブエージェント群。
- **メタスウォーム（Metaswarm）：** 複数のチャット、コーディングツール、チームメイトのノート PC、あるいはクラウドワーカーコンテナを横断する「スウォームのスウォーム」— すべて単一の共有 EOS 状態を通じて協調します。
- **「カード化する（Card it）」：** アイデア、バグ、決定事項、フォローアップを永続的なカードにし、チャット履歴に埋もれて失われるのを防ぎます。
- **名前付き厳格プラクティス：** 構造化されたワークフローをオンデマンドで呼び出します — **Crucibles**（並列スペシャリストレビュー）、**Cold-Eye & Align** 監査、**Cross-Seam Bug Hunts**（境界横断バグ探索）、**Architectural Hardening**（アーキテクチャ堅牢化）（[ベストプラクティスハンドブック](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md)）。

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

ソロリポジトリおよび自身のリポジトリ上のチームリーダーは、追加の摩擦ゼロで実行できます。外部または共有の Metaswarm に参加する場合、EOS はホストマシン、シークレット、トークン予算を自動的に保護します：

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

EOS には **依存関係ゼロの Model Context Protocol（MCP）サーバー**（`eos mcp serve`）と、オプションの **Metaswarm マスターオーケストレーター** が同梱されています。Node やサードパーティ SDK なしで、**OpenClaw**、**Claude Desktop / Cowork**、**Antigravity**、**Claude Code**、**OpenAI Codex**、**Gemini CLI**（メール取り込み経由の Google Workspace Gemini 含む）、**Grok Build（Cursor）**、**OpenCode**、**Cline**、**Roo Code**、**VS Code / GitHub Copilot**、**Windsurf**、**Zed**、**Block Goose**、**Sourcegraph Amp**、あるいはカスタムフレームワーク（**Factory**、**Google Jules**、**LangGraph**、**CrewAI**、**PydanticAI**、**Repomix**、**DeepWiki**、**Alook/Discord**、**The Harness**）など、MCP 対応の任意のアシスタントやエージェントハブを、1 つまたは複数のリポジトリを統括する**参謀長（Chief of Staff, CoS）**として接続できます。

- **リアルタイムデスクトップ・Webhook・モバイルアラート：** ダッシュボードヘッダーの **`🔔 Alerts`** を有効にするとブラウザデスクトップ通知を受け取れます。さらに、Zapier / IFTTT / n8n / Make / Slack / Discord / PagerDuty 向けのローカル専用・署名付きアウトバウンド Webhook（`epic.py notify`）を設定したり、OpenClaw の Telegram / WhatsApp / Slack / Discord リレーと EOS MCP を組み合わせて双方向モバイル承認を実現したりできます（[Webhooks & 自動化ブリッジハンドブック](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [参謀長 MCP ハンドブック](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)）。

### 対応 MCP クライアントとオーケストレーター

| カテゴリ | 対応クライアント・ハブ | 設定プリセット / 出力先 |
| :--- | :--- | :--- |
| **常駐型・参謀長ハブ** | **OpenClaw** *（Telegram、WhatsApp、Slack、Discord、Web UI から 24/7 で EOS を操作）* | `--client openclaw` → `~/.openclaw/openclaw.json`（`mcp.servers`） |
| **デスクトップ・エグゼクティブアシスタント** | **Claude Desktop / Claude Cowork**、**Antigravity** *（運用チャット + `/schedule`）* | `--client claude` または `--client antigravity`（`mcpServers`） |
| **エージェント型コーディング IDE / CLI** | **Claude Code**、**Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*、**Gemini CLI**、**Grok Build（Cursor）**、**OpenCode**、**Cline**、**Roo Code**、**Windsurf**、**Zed**、**Block Goose**、**Sourcegraph Amp**、**VS Code / GitHub Copilot**、**OpenAI Codex** | `--client claude\|devin\|gemini-cli\|cursor\|codex\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode`（Gemini CLI は `~/.gemini/settings.json`、VS Code は `servers`、Codex は `~/.codex/config.toml` の `[mcp_servers.eos]`） |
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
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client opencode
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client zed
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client goose
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client amp

# 専用の書き込み専用ブラインド受信プロファイル（1 ツール：eos_intake_add、読み取り・リソース面 0）
~/.eos/bin/eos mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli

# OpenClaw（~/.openclaw/openclaw.json -> transport: "stdio" 付き mcp.servers）
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot（ユーザー mcp.json -> type: "stdio" 付き servers）
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client vscode
```

生成されたブロックをユーザーレベルの MCP クライアント設定に貼り付けます：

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

すべての MCP ツール呼び出しは Lean 4 で検証されたプロファイルゲートを通過します（[参謀長 MCP ハンドブック](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)）：

| プロファイル | 許可されるツール階層 | 想定ロール |
| :--- | :--- | :--- |
| **`readonly`** | `read`（`eos_overview`, `eos_ready`, `eos_card_read`, `eos_search`, `eos_recall_related`, `eos_autopilot_status`, `eos_backlog_hygiene`, `eos_bulk_preview`, `eos_reflex_status`, `eos_models_status`, `eos_personas_catalog`, `eos_teams_list`, `eos_workflows_list`, `eos_workflow_plan`, `eos_skills_status`, `eos_skills_catalog_search`, `eos_cross_repo_status`, `eos_mandate_check_change`, `eos_board_snapshot`, `eos_verify_repo`, `eos_trust_status`, `eos_usage_show`, `eos_validate`, `eos_check_rules`, `eos_sentinel_check`, `eos_orchestrator_tick`, `eos_ops_due`, `eos_notify_status`, `eos_get_card_dirty_diff`, `eos_check_pr_proof`, `eos_list_worktrees`, `eos_worktree_status`, `eos_finops_leaderboard`）＋ `8` つのプライバシーフィルタ済み `eos://` リソース | ステータスダッシュボード、`O(N)` GraphRAG 検索（`eos_recall_related`）、バックログ整理＆一括プレビュー（`eos_backlog_hygiene`, `eos_bulk_preview`）、ペルソナ／チーム／ワークフロー検査（`eos_personas_catalog`, `eos_teams_list`, `eos_workflows_list`, `eos_workflow_plan`）、モデルルーター検査（`eos_models_status`）、クロスリポジトリ状態（`eos_cross_repo_status`）、`L0..L4` ポリシーチェック（`eos_mandate_check_change`）、Autopilot／反応ツリー／スキル／カタログ検査、PR 証明準備状況、リンク済み worktree 検査、FinOps リーダーボード、ダーティ worktree 差分検査、Webhook ステータス、ルール／センチネル／オーケストレーター監視、読み取り専用監査（`33` ツール） |
| **`owner_readonly`** | `read`（同一の `33` 読み取り専用ツール）＋オーナー承認済みプライベートストリーム読み取りアクセス & `8` `eos://` リソース | 強化ループバック HTTP MCP（`eos mcp serve --transport http`）+ ゼロオープンポート Cloudflare Tunnel 経由のリモート個人アシスタント向け（`33` ツール；書き込みゼロ） |
| **`inbox_only`** | `inbox_write`（`eos_intake_add` のみ、`eos://` リソース 0 件） | Cloudflare Email Worker、`support@epicos.dev` バックオフィス、Google Workspace Gemini、Webhook リレー向けの書き込み専用ブラインド受信 — リポジトリ読み取り表面積ゼロ（`1` ツール） |
| **`cos`** *（デフォルト）* | `read` + `cos_write` + `inbox_write`（`eos_intake_add`, `eos_new_card`, `eos_bug`, `eos_comment`, `eos_inbox_add`, `eos_inbox_ack`, `eos_board_post`, `eos_pause`, `eos_resume`, `eos_checkpoint`, `eos_usage_record`, `eos_sentinel_set`, `eos_adjudicate_conflict`, `eos_skeptic_audit`, `eos_promote_card`, `eos_worktree_gc`, `eos_rewind_card`, `eos_kill_switch_trigger`, `eos_reflex_tick`, `eos_knowledge_flag`, `eos_mandate_propose_amendment`, `eos_mandate_decide`, `eos_mandate_cosign`, `eos_decision_resolve`, `eos_request_human_permission`, `eos_intake_reply_draft`, `eos_card_archive`, `eos_card_unarchive`, `eos_card_trash`, `eos_card_restore`, `eos_email_draft_outbound`, `eos_email_send_outbound`, `eos_email_process_owner`, `eos_skills_propose_external`） | 参謀長オーケストレーション — カード起票、ブラインド受信、検疫済み外部スキル提案（`EXTPROP-*`）、アトミックなバックログ昇格、worktree GC、リセット前アーカイブ付きリワインド、可逆カードアーカイブ／ゴミ箱、受信箱指示、ボード投稿、一時停止／再開、`<= 5s` キルスイッチ、ポリシー提案、`DEC-*` 解決、`wait-human`、`$0` 返信ドラフト、Owner Email-to-CoS、センチネル、競合裁定、スケプティック QA（`67` ツール） |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim`（`eos_claim`, `eos_release`） | 認可済みワークスペース内の実行エージェント（`69` ツール；`openWorldHint` + `structuredContent` 付き MCP `2025-06-18` `ToolAnnotations`、型付き `effect_class` + `outcome_state`、すべての安全・憲法・クオータゲートを適用） |

- **ユーザー登録のみ & 強化ループバック HTTP：** EOS MCP は常に個人用クライアント設定へ `~/.eos/bin/eos` を指す形で登録し、信頼できない `.mcp.json` を自動実行しないでください（`/freeze` や読み取り専用ペルソナの横でルート書き込み権限のある `filesystem`/`git` サーバーを兄弟 `.mcp.json` が同時マウントしている場合、`eos doctor` / `eos guard` が警告します）。リモート個人アシスタントには `eos mcp serve --transport http`（厳格ループバックバインド + `0o600` SHA-256 Bearer トークン + `60 req/min` レート制限）を使用してください。
- **人間専用の憲法・安全回避操作は非公開（`HUMAN_ONLY_ESCAPE_TOOLS`）：** `eos_trash_purge`、`eos_policy_activate`、`eos_mandate_steer`、`eos_decision_resolve_human`、`eos_decision_rollback`、`eos_override_skeptic`、`eos_skip_skeptic`、`eos_skill_admit_external`、ライブ送信（`eos_intake_reply_send`, `eos_github_reply_send`, `eos_email_send`）、サンドボックス解除、クオータ上書き、危険カード承認、チーム除名は `tools/list` から除外され、全 `5` プロファイルで無条件拒否されます（`eos_release` はオーバーライド引数を一切受け付けません）。

[↑ 目次へ戻る](#目次)

---

## ダッシュボードツアーとライブインタラクティブショーケース

*以下のスクリーンショットはすべて同梱の合成 **Demo Project**（`examples/showcase-demo/` — 16 エピック、152 カード、38 件の決定、353 ノード・947 エッジの知識グラフ）から取得したものです。`examples/` 内のファイルがあなたのリポジトリにコピーされることはありません。*

- **14 言語ローカライズ & 完全 RTL 対応：** 書き込み可能ビルド・読み取り専用ビルド・オフライン静的ビルドのいずれでも、**設定（Settings）**からダッシュボードを英語、スペイン語、フランス語、ドイツ語、ポルトガル語、日本語、簡体字・繁体字中国語、アラビア語（RTL）、韓国語、ヒンディー語、イタリア語、オランダ語、ヘブライ語（RTL）に切り替え可能 — ローカライズされた公開埋め込みウィジェット `<eos-progress-map>` にも対応しています。
- **マルチモニター対応のポップアウト & ドックバックタブ：** **すべて折りたたむ（Collapse All）**の隣にある **`↗ Pop Out`** をクリックすると、アクティブな任意のタブ（**Modules** を含む）を専用のスリムウィンドウとして切り離せ、**`↙ Dock Back`** で元に戻せます。テーマ、言語、カード／ボード更新はウィンドウ間でリアルタイムに同期されます。

1 コマンドでローカルのフルインタラクティブショーケースを起動できます（**[デモプロジェクト & 衝突ラボハンドブック](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)** を参照）：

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

### 設定（Settings）、ストリームガバナンス & オプションのモデルルーティング（`eos models`）
EOS 組み込みの `$0` オフラインローカルモードを使うか、生の API キーではなく環境変数名のみを使用して Ollama、LM Studio（1 クリックモデル検出付き）、OpenRouter、OpenAI、Anthropic、Gemini、DeepSeek、xAI / Grok、Groq、Mistral、またはカスタム OpenAI 互換エンドポイント（`12` プリセット）にまたがるオプションのタスク別ルーティングを構成できます（[モデルルーティング & API キーハンドブック](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [ユーザーガイド](../../docs/USER_GUIDE.md)）。**設定 → ストリーム（Settings → Streams）** でストリーム単位のプレフィックス（`card_id_prefix`）と品質チェック（`skeptic_policy`）を管理できます。

![EOS ダッシュボード 設定とモデル構成](../../docs/images/dashboard-settings.png)

<details>
<summary>ゼロ CDN エクスポートメニューをプレビュー（PNG スクリーンショット、JSON、Markdown &amp; PDF）</summary>

![EOS ダッシュボード エクスポートメニュー](../../docs/images/dashboard-export-menu.png)

</details>

### インスタント `⌘K` / `Ctrl+K` コマンドパレット
![EOS ダッシュボード コマンドパレット](../../docs/images/dashboard-cmd-palette.png)

[↑ 目次へ戻る](#目次)

---

## 形式的検証とエンジニアリングガードレール

**インストールされた利用者側 `eos/` コピーは、厳格に依存関係ゼロ（Python 3.10+ 標準ライブラリ + `PyYAML` のみ）を維持します。** 一方 EOS ソースリポジトリ内部では、すべての重要なロック、並行処理プロトコル、セキュリティゲートが CI 上の 4 つの層で機械的に検証されています（[.github/workflows/formal.yml](../../.github/workflows/formal.yml) · [形式的検証ハンドブック](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)）：

- **TLA+ 並行処理モデル（`formal/tla/`）：** 10 個の網羅的 TLC モデル（`20` 個の Fixed+Buggy 設定、`2,992,338` Fixed 状態 / `2,994,940` 総状態）がデッドロックフリーのロッキング、クレーム不変性、一時停止／再開の因果的優位性、招待取り消し、クロスリポジトリ CSRF 分離、worktree/リワインド事前クレームエポック安全性、Autopilot キルスイッチ & 有界自己修復ループ（`EOSAutopilotSelfHealLoop.tla`）、古いロック修復（`EOSStaleLockRace.tla`）、ポリシーエポック／決定ブロック（`EOSPolicyEpochDecisionBlock.tla`）、およびリモート Git CAS リースフェンシング（`EOSRemoteCasLease.tla`）を検証 — それぞれ実際のバグを捕捉できることを証明する意図的に壊された `_Buggy` 反例と対になっています。
- **Lean 4 決定マトリクス証明（`formal/lean/`）：** 稼働中の Python セキュリティ・ガバナンス・認可テーブルが **63 個の Lean 4 モジュール（`550` の公開定理**、`462` `decide`、`164` 非公開、`714` 総定理、`0 sorry`、`0 axiom`、Mathlib ゼロ）へ自動エクスポートされ、PR ごとに乖離を検査します。
- **高速静的 AST & セキュリティラチェット（`scripts/check_eos_invariants.py`）：** サブ秒検査により依存ゼロ純粋性、モジュール分離、閉じた `importlib` 許可リスト、禁止 LLM SDK チェック、全 HTTP `POST` ルートの CSRF/Host/読み取り専用ガード、SSRF 安全な Webhook / リモートトランスポートオープナーとループバック限定 OTLP/埋め込み/HTTP-MCP ゲート、オフラインコアモジュール全体のゼロネットワーク純粋性、憲法 `Layer 0.5` 不変性 & `HUMAN_ONLY_ESCAPE_TOOLS` 防壁、AST 述語安全性（`eval`/正規表現ゼロ）、`PRIV-05` & `PRIV-06` プライバシー検査、常時有効ルールのコンテキスト予算バイト上限、`git clean` / `git worktree remove --force` 禁止、`eos_top.py` 必須 `sanitize_terminal_text()`、`DOC-13` 自己参照アクションタグ検査 & CI 40 文字 SHA 固定（`check_ci_supply_chain_ratchet`）、生のダーティ差分／Recall SQLite／Autopilot ローカル状態／プライベートストリームのエクスポート分離、GitHub ワークフローセキュリティ衛生、Devin/OpenHands クラウドサンドボックスなりすまし防止、`locales.json`（`2,379` キー／言語）と `KNOWN_MODULES` を横断する動的チェック、ゼロ CDN/XSS アセット衛生、および正規 `eos_secret_patterns.py` による PII/シークレットコミット保護を強制します。
- **カオスファジング、Eval ゲート、12 エージェント負荷シミュレーション & ゼロ Mock Wheel Stranger E2E：** 決定論的トレースファザー、v1.9.4 モデルルーター／外部スキル／ストリーム Skeptic／プッシュポリシー・カオスファザー（`tests/test_v194_formal_and_chaos.py`、`tests/test_v194_router_skills_formal_chaos.py`）、v1.9.3 プライバシーポスチャ／TOCTOU 例外／シームカオスファザー（`tests/test_v193_privacy_chaos.py`）、v1.9.1 Eval 回帰ゲート（`tests/test_v191_eval_regression_gate.py`）+ 敵対的シード済みカオスファズ（`tests/test_v191_hardening_chaos.py`）、v1.9.0 マンデート／憲法／因果ロールバック／Autopilot v2／サポート転送／ナレッジファクトリーカオスファザー、v1.8.0 取り込み／メールブリッジ／古いロック／ファクトリー／リリースゲートカオスファザー（`tests/test_v18_chaos_fuzz.py`）、v1.7.0 Autopilot／予算／反応ツリー／スキル／ACP／キルスイッチファザー、v1.6.0 リコール／トリガー／ベイクオフ／OTLP／ホールドアウト／CI ファザー、worktree/リワインド & top/FinOps カオスファザー、PR 証明／リプレイ／init／クロスモデル／MCP リソースカオスファザー、プライバシー／差分／Devin／バックログカオスファザー、トラッカー／フォーク／リトライループカオスファザー、Webhook SSRF/HMAC & ブリッジプロンプトフェンシングファザー、ブラウザ XSS/レデューサファジング、6 プロセス実 OS レースシミュレーター（`623` 並列操作、`0` 違反）、12 エージェント並列 worktree 負荷ラボ + `12` シナリオ `$0` Sim-Lab（`--suite extended`）+ 隔離仮想環境 Wheel Stranger E2E（`tests/test_v191_stress_sim_and_wheel_e2e.py`）、および 50 エピック / 1,500 カードのスケールベンチマークを搭載しています。

<details>
<summary>詳細な形式証明・ベンチマーク一覧を見る（TLA+ 状態数、全 63 Lean 4 モジュール &amp; スケール結果）</summary>

| レイヤー | スコープと証明アーティファクト | 検証結果 |
| :--- | :--- | :--- |
| **TLA+ / TLC 並行処理モデル** | [`formal/tla/`](../../formal/tla/) + [`scripts/run_tlc.py`](../../scripts/run_tlc.py)（`EOSClaimReorder.tla`, `EOSControlSync.tla`, `EOSCommunityApplicationFlow.tla`, `EOSPortfolioCsrfIsolation.tla`, `EOSWorktreeRewind.tla`, `EOSAutopilotKillSwitch.tla`, `EOSStaleLockRace.tla`, `EOSAutopilotSelfHealLoop.tla`, `EOSPolicyEpochDecisionBlock.tla`, `EOSRemoteCasLease.tla`） | **`EOSClaimReorder_Fixed.cfg`：** `11,448` 状態 **PASS**（`NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`）；`_Buggy` は `22` 状態で `NoNestedLockDeadlock` を捕捉。<br>**`EOSControlSync_Fixed.cfg`：** `2,922,408` 状態 **PASS**（`PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`）；`_Buggy` は `1,824` 状態で `PauseBeatsConcurrentResume` を捕捉。<br>**`EOSCommunityApplicationFlow_Fixed.cfg`：** `401` 状態 **PASS**；`_Buggy` は `192` 状態で `RevokedNeverReplaysInvite` を捕捉。<br>**`EOSPortfolioCsrfIsolation_Fixed.cfg`：** `270` 状態 **PASS**；`_Buggy` は `39` 状態で `NoCrossRepoCsrfMutation` を捕捉。<br>**`EOSRemoteCasLease_Fixed.cfg`：** `4,568` 状態 **PASS**；`_Buggy` は `24` 状態で `InvSingleActiveFencedWriter` 違反を捕捉。<br>**`EOSWorktreeRewind_Fixed.cfg`**、**`EOSAutopilotKillSwitch_Fixed.cfg`**、**`EOSStaleLockRace_Fixed.cfg`**、**`EOSAutopilotSelfHealLoop_Fixed.cfg`**、および **`EOSPolicyEpochDecisionBlock_Fixed.cfg`：** すべて **PASS**（失敗する `_Buggy` 反例付き、**`10` モデル / `20` 設定、計 `2,992,338` Fixed 状態 / `2,994,940` 総状態**）。 |
| **Lean 4 有限決定マトリクス証明** | [`formal/lean/`](../../formal/lean/) + [`scripts/export_eos_tables_to_lean.py`](../../scripts/export_eos_tables_to_lean.py)（`63` モジュール、`lake build`） | 稼働中 Python テーブルから自動エクスポート（`0` 乖離）、**`550` の公開定理**（`462` `decide`、`164` 非公開、`714` 総定理、`0 sorry`、`0 axiom`、Mathlib ゼロ）：`GovernanceMatrix.lean`、`ControlLattice.lean`、`ZeroTrustClaimMatrix.lean`、`McpProfileMatrix.lean`（`owner_readonly` 含む `25` 状態）、`CommunityMembershipMatrix.lean`、`PublicExportFilterMatrix.lean`（`repo_private_streams_always_stripped` を証明する `288` 状態）、`PortfolioHttpGateMatrix.lean`、`LeanProofAuditMatrix.lean`、`OrchestratorAuthorityMatrix.lean`、`WebhookSsrfMatrix.lean`、`SkepticDoneGateMatrix.lean`、`TrackerImportGateMatrix.lean`、`ForkedSessionGateMatrix.lean`、`RetryLoopStallGateMatrix.lean`、`CardPrivacyGateMatrix.lean`、`DirtyDiffGateMatrix.lean`、`BacklogPromotionGateMatrix.lean`、`CrossModelAuditGateMatrix.lean`、`PrProofGateMatrix.lean`、`InitSafetyGateMatrix.lean`、`ReplayExportFilterMatrix.lean`、`McpResourcePrivacyMatrix.lean`、`WorktreeReleaseGateMatrix.lean`、`RewindGateMatrix.lean`、`TopControlGateMatrix.lean`、`FinopsAttributionGateMatrix.lean`、`RecallPrivacyBridgeMatrix.lean`、`RecallEmbeddingSsrfMatrix.lean`、`WakeOnTriggerGateMatrix.lean`、`BakeoffDispatchGateMatrix.lean`、`OtlpReceiverGateMatrix.lean`、`AutopilotCapabilityGateMatrix.lean`、`BudgetPacingBandGateMatrix.lean`、`ReflexDispatchGateMatrix.lean`、`AdmittedSkillPromotionGateMatrix.lean`、`AutopilotDispatchGateMatrix.lean`、`InboxQuarantineGateMatrix.lean`、`EmailIntakeGateMatrix.lean`、`StaleLockRemediationGateMatrix.lean`、`ReleaseGateDriftMatrix.lean`、`FactoryApplyPolicyMatrix.lean`、`MandateEnforcementGateMatrix.lean`、`PolicyAmendmentGateMatrix.lean`、`DecisionBlockGateMatrix.lean`、`SelfHealRetryGateMatrix.lean`、`AutoPrGateMatrix.lean`、`OutboundReplyGateMatrix.lean`、`CrossRepoLinkGateMatrix.lean`、`KnowledgeCurationGateMatrix.lean`、`ControlLoopAuthorityGateMatrix.lean`、`SkillPolicySandboxGateMatrix.lean`、`HumanWaitGateMatrix.lean`、`CapabilityPreflightGateMatrix.lean`、`McpHttpAuthGateMatrix.lean`、`CardArchiveTrashGateMatrix.lean`、`OwnerEmailCosGateMatrix.lean`、`DestructiveGuardGateMatrix.lean`、`VisibilityExceptionGateMatrix.lean`（`384` 状態）、`ModelRoutingBudgetGateMatrix.lean`（`256` 状態）、`ExternalSkillAdmissionGateMatrix.lean`（`192` 状態）、`RemoteCasLeaseGateMatrix.lean`（`256` 状態）、`ForkContributorClaimGateMatrix.lean`（`128` 状態）、および `PlanAndQaGateMatrix.lean`（`256` 状態）。 |
| **静的 AST & 衛生ラチェット** | [`scripts/check_eos_invariants.py`](../../scripts/check_eos_invariants.py) | `<1s` で stdlib+PyYAML 純粋性、厳格なモジュール分離、`spec_from_file_location` / `importlib` 許可リスト、禁止 LLM SDK ゼロ、危険 API 禁止、`epic_lock`+`board_lock` ネストゼロ（`_repo_claim_lock -> epic_lock`）、ガード／セキュリティ経路での無言 `except Exception: pass` ゼロ、必須 HTTP `POST` セキュリティゲート、SSRF 安全リモート転送 & ループバック OTLP/埋め込み/HTTP-MCP ゲート、憲法 `Layer 0.5` & `HUMAN_ONLY_ESCAPE_TOOLS` 防壁、`eval`/正規表現なし述語 AST、`git clean` / `git worktree remove --force` ゼロ、`eos_top.py` 必須 ANSI 除去、CI 40 文字 SHA 固定（`check_ci_supply_chain_ratchet`）、動的全言語 `check_dashboard_i18n_parity()`（`2,379` キー／言語 + `KNOWN_MODULES`）、常時有効ルールのコンテキスト予算上限、`.eos-local/` 追跡シークレット／台帳ゼロ、ゼロ CDN/XSS ウィジェット衛生、`PRIV-05`/`PRIV-06` & `ops` PII ガード、TLA+/Lean 同期を強制。 |
| **カオスファジング・Eval ゲート & 負荷シミュレーター** | [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py) + [`tests/test_v191_eval_regression_gate.py`](../../tests/test_v191_eval_regression_gate.py) + [`tests/test_v191_hardening_chaos.py`](../../tests/test_v191_hardening_chaos.py) + [`tests/test_v191_stress_sim_and_wheel_e2e.py`](../../tests/test_v191_stress_sim_and_wheel_e2e.py) + [`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py) + [`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py) + [`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py) + [`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py) + [`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py) + [`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py) + [`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py) + [`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py) + [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py) | `256` 操作の決定論的トレースファザー + `1,670+` 回の Webhook SSRF/HMAC & ブリッジプロンプトフェンス試行 + v1.9.1 定量 Eval 回帰ゲート & 敵対的シード済みカオスファズ + v1.9.0 マンデート／憲法／ロールバック／自己修復／サポート／ナレッジファザー + v1.8.0 取り込み／メールブリッジ／古いロック／ファクトリー／リリースゲートカオスファザー + Autopilot/Recall/Worktree/PR Proof カオスファザー + Node UI XSS/レデューサファザー（`120` XSS ペイロード） + **6 つの OS ワーカープロセス**（`623` 操作、`0` 違反） + **12 エージェント worktree 負荷ラボ & 隔離仮想環境ゼロ Mock Wheel Stranger E2E** + **50 エピック / 1,500 カード `--scale-bench`**。 |

</details>

ローカルで検証スイートを実行します（[docs/VERIFICATION.md](../../docs/VERIFICATION.md) を参照）：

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

EOS はリポジトリ非依存のクリーンな 4 つの指示ファイルを [`instructions/`](../../instructions/) に同梱しています：

| ファイル | 役割 | 使い方 |
| :--- | :--- | :--- |
| **[`instructions/EOS_AGENT_RULES.md`](../../instructions/EOS_AGENT_RULES.md)** | **必須**コア EOS 契約 | すべての EOS リポジトリに組み込みます。再水和（rehydration）、カード、チェックポイント、アトミックロック、オーナー受信箱規律を定義します。 |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **任意**エンジニアリングプレイブック | コンテキスト消費ゼロで受動的にインストール。スペック駆動設計、Crucible、形式的検証、軽量ルール階層化を解説。 |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | スターターリポジトリルールテンプレート | `AGENTS.md`、`CLAUDE.md`、または `.cursor/rules/eos.mdc` にマージします。 |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | 既存リポジトリ導入プロンプト | コーディングエージェントに貼り付けて、既存ドキュメントを移動せずに EOS をクリーンに導入します。 |

### ルールの優先順位と競合リンター（`epic.py check-rules`）

EOS が既存の `AGENTS.md`、`CLAUDE.md`、個人用 IDE ルールを上書きすることはありません。明確な **4 層優先順位スタック**（`Local Host Safety` → `EOS Mechanical Invariants` → `Shared Repo Contract` → `Personal User Rules`）を採用しており、乖離が起きる前にルールの競合、肥大化した常時読み込みファイル、重複したスペック名を検出する読み取り専用リンターを備えています（[ルール & 競合リンターハンドブック](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)）：

```sh
# リポジトリのルールとエピック／スペック命名を監査（CI では --strict、個人 IDE ルールを含めるには --include-global）
python3 eos/epic.py check-rules
~/.eos/bin/eos check-rules --repo /path/to/repo --include-global --strict
```

### ダッシュボードチャットとローリングメモリ

- **導入直後から `$0` でオフライン動作：** ローカルモードでは API キーゼロでライブ EOS 状態から直接質問に答え、`[Approve & Apply]` 提案を作成します。
- **独自モデルを持ち込み可能（`eos models`）：** `$0` ローカルモードを維持するか、`0o600` `.eos-local/models.json` に環境変数名のみを指定して Ollama、LM Studio、OpenRouter、OpenAI、Anthropic、Gemini、DeepSeek、xAI / Grok、Groq、Mistral、またはカスタム OpenAI 互換（`12` プリセット）の名前付きプロファイルを構成し、フォールバックチェーンと日次 USD 上限を適用できます（[モデルルーティングハンドブック](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)）。
- **ローリング・フェーズ履歴：** 完了したフェーズをコンパクトなローカル引き継ぎサマリーへ封入することで、長い会話でも高速かつ検索可能な状態を保ちます（[ユーザーガイド](../../docs/USER_GUIDE.md)）。

[↑ 目次へ戻る](#目次)

---

## コンポーザブルなオプションモジュールと純粋 YAML ブループリント

通常のソフトウェアプロジェクトでは、オプションモジュールを有効化しなくてもそのまま動作します。特化型のワークフローが必要になったときは、8 つの依存関係ゼロのオプションモジュール（すべて**デフォルトでオフ**、SHA-256 検証済み）を自由に組み合わせられます：

- **`autopilot`** — `<= 5s` ウォッチドッグ終了と予算ペーシングを備えた、隔離された兄弟 Git worktree 内でのローカル・境界付き `eos dispatch` Autopilot 実行を運用（[Autopilot・反応ツリー・スキル & ACP ハンドブック](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)）。

- **`theory`** — 理論研究リポジトリ全体で仮説、証明、反証、陳腐化した前提を追跡します（[研究 & 理論ハンドブック](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)）。
- **`lean`** — ロックされた定義、互いに素なリーフ証明ファイル、自動公理監査を使って、5〜100+ 体のエージェントによる Lean 4 定理証明を協調させます（[Lean 4 証明スウォームハンドブック](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)）。
- **`experiments`** — ロックされた評価スクリプト、greedy / beam 戦略、追記専用リーダーボードを用いて Karpathy 流 AutoResearch 最適化ループを実行します（[実験 & AutoResearch ハンドブック](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)）。
- **`releases`** — リリーストレイン、自動チェンジログ、重大度ゲート、非難なきポストモーテム（blameless postmortems）を管理します（[リリース & ポストモーテムハンドブック](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)）。
- **`ops`** — Git への PII コミットを防ぐ厳格なガード付きで、gitignore 済みプライベートストリーム上で CRM パイプライン、パートナー／投資家アウトリーチ、非エンジニアリング業務運用を実行します（[CRM と業務運用ハンドブック](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)）。
- **`github_bridge`** — ラベル付き GitHub Issue を EOS カードへ冪等に同期し、SHA-256 証跡ハッシュと `epic.py verify` レシートに裏打ちされた PR 検証サマリーコメントを投稿します（[IDE プラグイン & GitHub ブリッジハンドブック](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)）。
- **`trackers`** — Jira（ADF 含む）、Linear、Trello、Notion、Salesforce/HubSpot CRM、汎用 JSON からフィルタリングしたアクティブなワーキングセットを、軽量・フェンス付き・PII 保護された EOS カードへ同期し、コンパクトな検証レシートをエクスポートします（[トラッカー & CRM ブリッジハンドブック](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)）。

EOS にはさらに **25 個の再利用可能なカードテンプレート**、**9 個のガバナンス・マンデートテンプレート**、**18 個のマルチカード・ループブループリント**、**3 個のコンポーザブル＆有界再帰スターターワークフロー**（`research-to-spec`、`full-sdlc-delivery`、`iterative-refinement-loop`）、**4 個の名前付きエージェントチーム**（`core_delivery`、`product_discovery`、`program_governance`、`research_lab`）、および **12 個のオプション専門ペルソナ**（すべて CLI およびダッシュボードの **`+ Quick Add`** メニューから 100% オプトインで利用可能）、ならびにオプションのゼロ CDN **UI ハイライトデッキ** ビルダーも同梱されています（[テンプレート・ブループリント & デッキハンドブック](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)）。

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
# 新しいエピックの初期化、関連履歴の検索、または今すぐ着手可能なカードの照会
python3 eos/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 eos/epic.py recall "auth token" --limit 12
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
```

### テンプレート・ブループリント・オーナー受信箱

```sh
# 組み込みカードテンプレートの一覧表示と適用（crucible, formal-verify, cold-eye-align, visual-qa, ...）
python3 eos/epic.py template list
python3 eos/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# アトミックなマルチカード・ループブループリントの一覧表示と展開（hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, ...）
python3 eos/epic.py blueprint list
python3 eos/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 eos/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 eos/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# コンポーザブルワークフロー、名前付きエージェントチーム、人間席付き弁証法パネル、有界ループ & $0 手法レコメンドへのオプトイン
python3 eos/epic.py teams list
python3 eos/epic.py workflow list
python3 eos/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 eos/epic.py panel formats --json
python3 eos/epic.py methodology list --json
python3 eos/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 eos/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"

# 人間からの指示と外部取り込みのキューイング・トリアージ・確認応答（_eos/OWNER_INBOX.md + Stream #1 Inbox）
python3 eos/epic.py inbox list --epic specs/EPIC_001_APP
python3 eos/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 eos/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
python3 eos/epic.py intake add --source-channel email_gmail --title "Urgent billing fix" --body "..."
python3 eos/epic.py intake sync-email --dry-run --stdin
python3 eos/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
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
python3 eos/epic.py wait-card S1-01 --epic specs/EPIC_001_APP --timeout 120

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

# 停滞ロック検査（読み取り専用）、有界ダーティ worktree 差分の確認、またはクラッシュロックの一掃／回収（古い .git/*.lock には `doctor --fix-stale-locks` を使用）
python3 eos/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 eos/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 eos/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 eos/epic.py sentinel set wave-1 --status READY --ci-green
python3 eos/epic.py sentinel check wave-1
```

### ヘルスチェック・検証・ルールリント・アップグレード

```sh
# ポストアップグレード・ドクター（デフォルトは読み取り専用; 任意で --fix-gitignore / --clean-junk / --fix-stale-locks / --ack）
python3 eos/epic.py doctor
python3 eos/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 eos/epic.py doctor --ack

# リリースプレイブック自動化（modules/releases インストール時）
python3 eos/epic.py rel init-playbook --profile standard --json
python3 eos/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL

# ポリシースタジオ、Layer 0.5 AI 憲法、ブロック決定、ナレッジファクトリー、Wait-Human & 可逆アーカイブ
python3 eos/epic.py mandate templates --json
python3 eos/epic.py mandate constitution --json
python3 eos/epic.py decide list --status pending --json
python3 eos/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 eos/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 eos/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"

# 破壊的コマンドガード、編集フリーズ、スキルコンテキスト請求書 & クロスプラットフォーム・バックグラウンドサービス
python3 eos/epic.py guard check-cmd "pytest -q" --json
python3 eos/epic.py guard freeze src/ --reason "Focused fix"
python3 eos/epic.py guard unfreeze
python3 eos/epic.py skills context-bill --json
python3 eos/epic.py service render --json

# 厳格エピック検証、PR 証明ゲート、オプトイン Plan/QA ゲート、レシート、証跡鮮度、バックログ整合性、プライバシーチェック、依存関係ハイジーン & ルールリンター
python3 eos/epic.py validate --strict --epic specs/EPIC_001_APP
python3 eos/epic.py check-pr --strict
python3 eos/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 eos/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 eos/epic.py deps list
python3 eos/epic.py deps check --scan-imports
python3 eos/epic.py digest --weekly --days 7
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
python3 eos/epic.py sim-lab --json
python3 eos/eos_sim.py --suite extended --json
python3 eos/epic.py stale --strict --check-backlog
python3 eos/epic.py stale --backfill
python3 eos/epic.py check-privacy --strict
python3 eos/epic.py privacy posture --json
python3 eos/epic.py audit-public --strict --json
python3 eos/epic.py privacy install-hook --pre-commit --pre-push
python3 eos/epic.py new --private --auto-id --title "Capture note" --scope "Draft" --acceptance "Reviewed" --json
python3 eos/epic.py backlog hygiene --json
python3 eos/epic.py bulk --all-epics --json
python3 eos/epic.py personas catalog --json
python3 eos/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 eos/epic.py check-rules --strict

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
python3 eos/epic.py top --portfolio --once --plain
~/.eos/bin/eos usage show --repo /path/to/your-repo
~/.eos/bin/eos usage show --card S1-01 --repo /path/to/your-repo
python3 eos/epic.py usage ingest --tool all --since 48 --dry-run
python3 eos/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 eos/epic.py usage leaderboard --share-card
python3 eos/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.eos/bin/eos sandbox status --repo /path/to/external-repo
~/.eos/bin/eos sandbox reviewer --dry-run --repo /path/to/external-repo

# オプションのリモート Git CAS リース（デフォルト無効; leases.remote_enabled: true で有効化）
python3 eos/epic.py lease status S1-01 --epic specs/EPIC_001_APP

# マルチユーザー招待、コントリビューター申請、メンバー管理
python3 eos/epic.py team invite --github bob --handle bob --role member
python3 eos/epic.py team applications
python3 eos/epic.py team kick bob --reason "Rotating access"
```

### ネイティブ MCP サーバー・マスターオーケストレーター・オプションモジュール

```sh
# Claude、Antigravity、Cursor、Devin、OpenCode、Cline、Roo Code、OpenClaw、VS Code 向け最小権限 MCP 設定出力または stdio 起動
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client devin
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client opencode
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
python3 eos/epic.py skills catalog list --json
python3 eos/epic.py models status --json
python3 eos/epic.py personas list --json
python3 eos/epic.py kill-switch status --json
python3 eos/epic.py acp serve --mode readonly --exclude-private
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 eos/epic.py notify status
python3 eos/epic.py notify test --dry-run
python3 eos/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01
python3 eos/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue.json --fork --dry-run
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

- **[docs/FAQ.md](../../docs/FAQ.md)** — `v1.9.4` オプションのモデルルーティング（`eos models` + OpenRouter）、オプトイン外部スキルカタログ & `.claude/agents` インポーター、ストリーム単位の Skeptic & `--override-skeptic`、カスタム `card_id_prefix`、`$0` `wait-card`、標準化 3 層 `push_policy`（デフォルト `no_push`）+ `RL-10`、可逆高速削除ゴミ箱（`Undo`）、`v1.9.3` ポスチャ認識型プライバシー（`repo_posture`、`PRIV-06`、`eos audit-public`）& `< 3s` ファストパス・カード作成、ゼロ税ガバナンス、デフォルト AI 憲法（`Layer 0.5`）、ポリシースタジオ & 因果意思決定ロールバック、Autopilot v2（`3A–3D`）、`eos guard` & `/freeze`、常時自動センチネル、クロスプラットフォーム `eos service`、Cloudflare Turnstile コンタクトフォーム、`garrytan/gstack` MIT 連携、`support@epicos.dev` 2 層コントロールプレーン & ループバック HTTP MCP、Git ネイティブ・ナレッジファクトリー & `O(N)` GraphRAG、外部受信箱 & デュアルメールブリッジ、`/eos-design` & `/eos-govern`、衝突、クラッシュ、セキュリティ、MCP/ACP、予算、トラッカー同期、会話フォーク、コスト、ライセンスを網羅したよくある質問集（`93` 問）
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **45 のステップバイステップ運用ハンドブック：**
  - *協調、ライフサイクル、サポート、Autopilot、リコール & Worktree：* [ワークフロー・チーム・ペルソナ & 弁証法パネル](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [品質ゲート・リモートリース & フォークモード](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [ブレイクスルー発見 & 弁証法パネル](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [モデルルーティング & API キー](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [自律プロジェクトライフサイクル](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [コミュニティ＆サポートコントロールプレーン](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [バックグラウンドサービス & 自動起動](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [Git ネイティブ・ナレッジファクトリー](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [ローカル Metaswarm](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [受信箱トリアージ & デュアルメールブリッジ](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Autopilot セーフティカーネル、反応ツリー、スキル & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [ハイブリッドリコール、`wake_on:` トリガー、ベイクオフ & Sim-Lab](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [Worktree & `eos rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [ターミナルコントロールルーム & FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [パワーワークフロー（`v1.5.0`）](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [プログラムオーケストレーター](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [多ユーザー管理](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [マスターオーケストレーター](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [参謀長 MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [クラウドワーカー & サンドボックス](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [コミュニティスウォームポータル](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)
  - *エコシステム連携・トラッカー & プラグイン：* [Webhooks & 自動化ブリッジ](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [IDE プラグイン & GitHub ブリッジ](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [トラッカー & CRM ブリッジ](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch & 科学スウォーム](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md)
  - *エンジニアリング・設計・SRE と品質：* [PR 証明パケット & 信頼](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [クロスモデル検証 & スケプティック](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [厳密設計手法（`/eos-design`）](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [ホットパス計測 & 高速化](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [SRE & インシデント運用](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [ベストプラクティス & Crucible](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md) · [形式化検証](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [インシデント & リカバリ](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [既存リポジトリの導入](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [ルール & 競合リンター](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [デモプロジェクト & 衝突ラボ](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)
  - *テンプレート・モジュール & ドメイン：* [テンプレート、ブループリント & デッキ](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [カスタムモジュール](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [リリース & ポストモーテム](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [研究 & 理論](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [実験 & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Lean 4 証明スウォーム](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM と業務運用](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [ナレッジベース & 非コードリポジトリ](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [自律ボットフリート & 企業運用](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)
- **核心リファレンスドキュメント：** [QUICKSTART.ja.md](QUICKSTART.ja.md) · [プラットフォーム構成マップ](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [比較マトリクス](../../docs/COMPARISON_MATRIX.md) · [エージェント権限 & Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [ドライランプロンプト](../../instructions/DRY_RUN_PROMPT.md) · [導入プロンプト](../../instructions/GET_STARTED_PROMPT.md) · [用語集](../../docs/VOCABULARY.md) · [インストール](../../docs/INSTALLATION.md) · [ユーザーガイド](../../docs/USER_GUIDE.md) · [アーキテクチャ](../../docs/ARCHITECTURE.md) · [セキュリティモデル](../../SECURITY.md) · [検証レポート](../../docs/VERIFICATION.md) · [ドキュメントスタイルガイド](../../docs/DOCS_STYLE_GUIDE.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md)（`v0.1.0` → `v1.10.0`）
- **サンプル & プレイグラウンド：** [Demo Project](../../examples/showcase-demo/README.md) · [衝突ラボ](../../examples/collision-lab/README.md) · [Cloudflare Turnstile コンタクトフォーム](../../examples/integrations/cloudflare-turnstile-contact-form/README.md) · [SuperPlane × `Verified by EOS`](../../examples/integrations/superplane-verified-by-eos.md) · [Devin 統合ガイド](../../examples/integrations/devin-eos-integration.md) · [OpenCode](../../examples/integrations/opencode-eos-integration.md) · [OpenHands](../../examples/integrations/openhands-eos-integration.md) · [Cline & Roo Code](../../examples/integrations/cline-roo-eos-integration.md) · [Factory & Jules](../../examples/integrations/factory-and-jules.md) · [Repomix、DeepWiki & LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md) · [Alook & Discord Factory](../../examples/integrations/alook-and-discord-factory.md) · [The Harness & ACP](../../examples/integrations/the-harness-and-acp.md) · [Sentry & CI バグ取り込み](../../examples/integrations/sentry-ci-bug-intake.md) · [コードグラフ連携ブリッジ](../../examples/integrations/code-graph-eos-bridges.md) · [その他クライアント（Wave 2 レシピ）](../../examples/integrations/wave2-clients-eos-setup.md) · [ゼロトラストサンドボックス](../../examples/zero-trust-sandbox/README.md) · [GitHub Actions CI テンプレート](../../examples/ci/README.md) · [トラッカー同期レシピ](../../examples/integrations/trello-linear-salesforce-sync.md) · [連携レシピ](../../examples/integrations/mobile-approval-relay.md) · [Worktree](../../examples/worktrees/README.md) · [モジュール](../../modules/README.md) · [形式的検証 CI ワークフロー](../../.github/workflows/formal.yml)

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

### マルチエージェントによる開発経緯

EOS は **Nova Spivack** によって開発・維持されており、マルチエージェントおよびクロス IDE ワークフロー全体で EOS 自身を用いた**ドッグフーディング**を積極的に行っています。Nova Spivack による人間のアーキテクチャ設計・デザイン・レビューとともに、EOS は複数の AI コーディングエージェントおよび IDE にまたがる協働で構築されてきました：

1. **Antigravity** — EOS `v0.1` → `v1.10.0` 全般における主要ビルダー & マルチエージェント Metaswarm オーケストレーター（コアエンジン、`12` 個のオプション専門ペルソナ + `4` つの名前付きエージェントチーム + `3` つのコンポーザブル＆有界再帰スターターワークフロー + `epic.py workflow`/`teams`/`panel`/`loop evaluate`/`methodology` + `/eos-panel` & `/eos-flow` [`16` スラッシュコマンド / `17` スキル] + `product-onramp` + `docs/REPO_MAP.md` 自動ブリーフ、Autopilot ペルソナ／モデル／認知手法ルーティング + `awaiting:` 人間ゲート安全性 + `--kind consult` + Gherkin AC + `docs_sync`、`PreToolUse` カードガード + `--auto-link` + ストリームメタデータ拡充、`$0` `backlog hygiene` + デフォルト dry-run の `bulk` カード操作、`breakthrough-discovery` + `dialectical-panel`、オプションのタスク別モデルルーター & OpenRouter + オプトイン外部スキルカタログ + ストリーム単位の Skeptic & カスタムプレフィックス + `$0` `wait-card` + 3 層 `push_policy` + オプションのリモート Git CAS リース + 承認済みベース PR 証明 + 署名付きビルド来歴 + すぐ使える `gh work-issue`/フォーク協調 + オプトイン Plan/QA/コンプライアンス/人間レビューゲート + レビュアーサンドボックス + `$0` 週次ダイジェスト + `related_repos` & オフライン優先 `deps check`、ポスチャ認識型プライバシー & `eos audit-public` + `< 3s` ファストパス・カード作成、`Layer 0.5` デフォルト EOS AI 憲法、3 択ポリシースタジオ、Autopilot v2 `3A–3D` & 因果意思決定ロールバック、`eos guard` 破壊性コマンドガード & `/freeze`、常時自動センチネル、クロスプラットフォーム `eos service`、`garrytan/gstack` MIT 連携 + `skills context-bill` + `review_contract`、Cloudflare Turnstile コンタクトフォーム、`support@epicos.dev` 2 層コミュニティ＆サポートコントロールプレーン + Owner Email-to-CoS + ループバック HTTP MCP、Git ネイティブ・ナレッジファクトリー `KFL`/`DEC` + `O(N)` GraphRAG `eos recall` + クロスリポジトリ依存リンク、`wait-human` ゲート & 可逆アーカイブ／ゴミ箱、`63` Lean 4 証明モジュール / `550` 公開定理 + `10` TLA+ モデル、`5` プロファイルにわたる `69` MCP ツール、ダッシュボード & ライブ進捗マップ、14 言語 UI & RTL、8 言語フロントドア文書、ポップアウトタブ、セキュリティ強化、ゼロトークン `eos intake` & デュアルメール取り込みブリッジ、`eos_factory.yaml` & Merge Confidence エンジン、`/eos-design` & `/eos-govern` スラッシュコマンド、`25` カードテンプレート / `9` マンデートテンプレート / `18` ブループリント、`DOC-01`..`DOC-19` ドクターチェック、オプトイン `modules/autopilot/` + Layer-1 セーフティカーネル + `<= 5s` グローバルキルスイッチ、`$0` 反応型イベントツリー、承認済みスキル＆ルールライブラリ、ネイティブ ACP アダプター、`wake_on:` トリガー、`eos bakeoff`、Holdout Scenarios、型付きペルソナ、ライブ `#epic` ファクトリールーム、wheel 同梱 `$0` `eos sim-lab` [`12` 拡張シナリオ]、ネイティブ Git worktree & `eos rewind`、`eos top --portfolio` ターミナルコントロールルーム & 実証 FinOps v2、ユニバーサル `Verified by EOS` 証明パケット、10 秒 `eos init`、ゼロ CDN `eos replay`、オプトイン・クロスモデル `Writer != Auditor` 検証、コンポーザブルモジュール、ネイティブ `63` ツール MCP サーバー）。
2. **Claude Code** — クロス IDE 共同開発、オプションの Theory & Reasoning モジュールへの貢献、マルチセッションテスト。
3. **Codex** — クロス IDE 協調テスト、CLI の洗練、コードレビュー。
4. **Grok Build (formerly Cursor)** — クロス IDE 協調テスト、ワークスペース統合、UI 反復改善。

[↑ 目次へ戻る](#目次)

---

## ライセンス

EOS は**デュアルライセンス**（`Copyright (c) 2026 Nova Spivack`）です。**[GNU Affero General Public License v3.0 (AGPL-3.0)](../../LICENSE)** のもとでオープンソースとして提供されており、非 AGPL、OEM、またはエンタープライズ条件を必要とする組織向けには**商用ライセンス**も用意されています。

- **個人・商用プロジェクトでの利用は無料：** 個人、研究者、スタートアップ、企業は、個人または商用リポジトリ内で開発／ワークフローツールとして EOS を自由にインストールして使用できます — リポジトリ管理のために `eos/epic.py` を実行しても、あなた自身のアプリケーションコードが AGPL になることは**ありません**。
- **クローズドフォークおよびホスト型 SaaS に対するコピーレフト保護：** オープンソースライセンスのもとで EOS の改変版を配布したり、改変されたネットワーク／SaaS 版 EOS を運用したりする者は、その改変の完全なソースコードを AGPL-3.0 のもとで公開しなければなりません。
- **商用ライセンス：** 非 AGPL のエンタープライズ条項、OEM 組み込み、プロプライエタリな派生物、またはホスト型商用提供のための別途商用ライセンスは、Nova Spivack より取得可能です。
- **外部コントリビューション（`CLA.md`）：** 外部からのプルリクエストには、平易な英語で書かれた **[コントリビューターライセンス契約（`CLA.md`）](../../CLA.md)** への同意が必要です（貢献の著作権はあなたに留保しつつ、`AGPL-3.0`、その他のオープンソース・ソース公開・Fair Source ライセンス、および商用またはプロプライエタリライセンス条項のもとで著作権・特許権を許諾します）。詳細は **[CONTRIBUTING.md](../../CONTRIBUTING.md)** をご覧ください。

[↑ 目次へ戻る](#目次)
