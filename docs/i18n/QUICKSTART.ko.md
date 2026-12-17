<!-- cns-i18n-source: QUICKSTART.md -->
<!-- cns-i18n-source-sha256: 40841380aa1fdc360a3f1b18f8272b27ee4391c794f9f9356a1aeab866fedc54 -->
# SwarmCNS™ 빠른 시작 (2분 — `v2.5.1`)

> [!TIP]
> **🌐 프론트 도어 언어 (8개):** 🇺🇸 [English](../../QUICKSTART.md) · 🇨🇳 [简体中文](QUICKSTART.zh-CN.md) · 🇯🇵 [日本語](QUICKSTART.ja.md) · 🇰🇷 **한국어** · 🇪🇸 [Español](QUICKSTART.es.md) · 🇧🇷 [Português](QUICKSTART.pt-BR.md) · 🇩🇪 [Deutsch](QUICKSTART.de.md) · 🇫🇷 [Français](QUICKSTART.fr.md)
>
> *이 8개 페이지는 빠른 시작을 위한 다국어 프론트 도어입니다 — 대화형 **SwarmCNS 대시보드 UI** 자체는 **설정 → 언어(Settings → Language)**에서 **14개 언어**(아랍어 및 히브리어 RTL 포함)를 지원합니다.*

> **SwarmCNS(CNS)는 AI 에이전트 스웜을 위한 중앙 신경계입니다 — 에이전트를 위한 CMS와 같습니다.**
> **어느 IDE나 채팅에서든 *"card this in your CNS"*라고 말하거나 `cns` / `scns` / `swarmcns`를 실행하세요(`cns ui`로 라이브 대시보드 실행).**

**이미 비용을 지불하고 있는 AI 코딩 에이전트를 2분 이내에 초강력하게 업그레이드하세요 — 클라우드 서버도, 데이터베이스도, 필수 API 키도 필요 없습니다.** 여러분의 코딩 모델과 IDE가 **두뇌**라면, **SwarmCNS(CNS)**(`pip install swarmcns`, CLI: `cns` / `scns` / `swarmcns`)는 저장소 내부의 순수 Git 파일로 이들을 연결하여 채팅, IDE, 머신 전반에 흩어진 고립된 에이전트들에게 공유 메모리, `$0` 로컬 반사 신경, 충돌 방지 조율, 안전 항상성(safety homeostasis)을 부여합니다. **기본은 경량 코어입니다 — `cns init --profile light` 또는 `full`로 시작하고, 교차 모델 검증(`Writer != Auditor`), 페르소나, 팀, 조합형 워크플로, 패널, 게이트 및 모델 라우팅은 필요할 때만 선택(opt-in)해 추가하세요.** 이 가이드는 번들 쇼케이스를 처음 체험해 보는 평가자와 SwarmCNS의 워크플로를 설정하려는 엔지니어 모두를 위한 문서입니다(`v2.5.1` 릴리스 노트는 [CHANGELOG.md](../../CHANGELOG.md#251--2026-12-17) 참고).

> **사전 요구 사항:** 프로젝트가 macOS 또는 Linux 환경에서 **Python 3.10+** 및 `PyYAML`을 실행하는 **Git 저장소**(`git init`)여야 합니다.
>
> **업데이트 받기(선택 사항, 텔레메트리 없음):** [설치를 등록하고 메일링 리스트에 가입](https://updates.swarmcns.ai)하거나 [공지 Atom 피드](https://updates.swarmcns.ai/feed.atom)를 구독하세요. 대시보드의 **설정 → 일반**에서도 언제든지 등록할 수 있습니다.

## 목차

1. [방법 A: 코딩 에이전트를 통한 자동 설정 (권장)](#1-방법-a-코딩-에이전트를-통한-자동-설정-권장)
2. [방법 B: 수동 설정 및 설치 옵션](#2-방법-b-수동-설정-및-설치-옵션)
3. [핵심 Day-1 워크플로](#3-핵심-day-1-워크플로)
4. [번들 쇼케이스 체험 및 안전한 업그레이드](#4-번들-쇼케이스-체험-및-안전한-업그레이드)
5. [빠른 시작 런북 (8가지 주요 워크플로 전체)](#5-빠른-시작-런북-8가지-주요-워크플로-전체)
6. [CLI 치트 시트](#6-cli-치트-시트)

---

## 1. 방법 A: 코딩 에이전트를 통한 자동 설정 (권장)

저장소의 격리된 사본에서 진행하는 **100% 되돌릴 수 있는 드라이런(Dry Run)**부터 **신규** 또는 **기존** 저장소의 전체 설정까지 원하는 수준을 선택하세요. Git 저장소 내부에서 **아무** AI 코딩 에이전트(**Antigravity, Claude Code, Codex, Grok Build (구 Cursor), Windsurf, Gemini CLI**)를 열고 아래 한 줄을 붙여넣으세요:

### 내 저장소에서 위험 부담 없이 드라이런 해보기 *(100% 되돌릴 수 있음)*

저장소를 격리된 형제 폴더(`../<repo>-eos-trial`)로 복제한 뒤, 해당 체험 사본 내부에 완전한 `cns/` 런타임과 저장소 로컬 에이전트 규칙을 연결하고 *여러분의 실제 코드베이스*에서 라이브 대시보드를 실행합니다. **원본 저장소, `main` 브랜치 또는 전역 IDE 파일은 절대 수정하지 않습니다**(전체 플레이북: **[instructions/DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**):

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

탐색을 마친 뒤에는 한 단계로 체험판 설정을 실제 저장소에 승격하거나, `../<repo>-eos-trial` 폴더를 삭제해 흔적을 전혀 남기지 않을 수 있습니다.

### 저장소에 설치하기 *(신규 저장소, 기존 저장소 또는 업그레이드)*

**[instructions/GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**를 읽고, 단 하나의 파일도 바꾸기 전에 규칙 충돌(`check-rules` / `doctor`)을 감사하며, 맞춤형 설정 계획에 대한 사용자 승인을 요청한 뒤, 추가된 규칙을 되돌릴 수 있는 `<!-- cns:start --> ... <!-- cns:end -->` 마커로 감싸고(깔끔한 단일 커밋 설치), 모든 항목을 검증하며 대시보드 서버 시작/재시작을 안내하고 5가지 대화형 다음 단계 메뉴로 마무리합니다:

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

[↑ 맨 위로](#목차)

---

## 2. 방법 B: 수동 설정 및 설치 옵션

모든 설치는 기존 `AGENTS.md`를 절대 덮어쓰거나 SwarmCNS 자체의 `specs/` 또는 `examples/`를 복사하지 않고 **전체 SwarmCNS 런타임**(`cns/`), 에이전트 규칙(`CNS_AGENT_RULES.md`, `EPIC_DEVELOPMENT_DISCIPLINE.md`), 템플릿, 블루프린트 및 대시보드 에셋만 복사합니다:

| 설치 명령 | 설치 항목 | 가장 적합한 용도 |
| :--- | :--- | :--- |
| 일반 설치 (`--destination <repo>`) | 전체 SwarmCNS 런타임, 규칙, 템플릿, 블루프린트 및 대시보드 (샘플 카드 없음) | 기존 저장소 또는 실제 에픽을 스캐폴딩할 준비가 된 팀 |
| 10초 `cns init` (`uvx swarmcns init [--profile light\|full]`) | 안전한 읽기 전용 저장소 X-Ray (`--scan-todos` 옵트인, 다국어 프로파일러 힌트), `--profile light` (최소 코어; 되돌릴 수 있는 `cns upgrade-profile`) 또는 `--profile full`, Gemini CLI를 포함한 13개 기본 클라이언트에서 되돌릴 수 있는 `<!-- cns:start -->` 마커, 백그라운드 서비스에 대한 엄격한 `[y/N]` 옵트인 동의, `--trial`, `--uninstall` | PyPI / `uvx`에서 가장 빠른 제로 설정 온보딩 |
| 스타터 설치 (`--with-starter`) | 전체 SwarmCNS 런타임 + 4개 카드 샘플 온보딩 에픽(`specs/EPIC_000_CNS`) 및 스타터 `specs/CNS_HOME.md` | 첫 탐색 또는 완전히 새로운 샌드박스 저장소 |
| 도메인 모듈 (`--with-module <name>`) | 반복 지정 가능한 선택 모듈: `autopilot`, `experiments`, `github_bridge`, `lean`, `ops`, `releases`, `theory`, `trackers` | 특화된 Autopilot 디스패치, 연구, GitHub Issues/PR 동기화, Jira/Linear/Trello/Notion/CRM/Sentry/CI 작업 세트, 증명, 릴리스 또는 운영 워크플로 |
| 전역 신뢰 CLI (`scripts/install_global.py`) | 읽기 전용 `~/.cns/trusted/` + `~/.cns/bin/cns` 런처 | 멀티 저장소 포트폴리오 모드 및 외부 저장소 제로 트러스트 검증 |
| PyPI CLI 패키지 (`pip install swarmcns`) | 제로 트러스트 임포트 격리를 갖춘 `PATH` 상의 독립형 `cns` 및 `cns-mcp` (컴팩트 `core` 20개 도구 프로필 기본값; `--profile cos` 또는 `full` 전달 가능) 명령 | 즉시 실행 가능한 CLI, MCP 서버(`uvx` / `cns-mcp`), `$0` `cns sim-lab` 및 Hermes / MCP Registry 클라이언트 |
| IDE 플러그인 번들 (`scripts/install_plugin.py`) | Antigravity 플러그인(`~/.gemini/config/plugins/cns/`) 또는 Claude/Cursor/Codex/OpenCode/Cline/Roo/Zed/Goose/Amp 스니펫(`--target all --upgrade`로 설치된 IDE 일괄 갱신) | 1-명령 MCP(`cos` `83`개 도구 / `core` `20`개 도구), `17`개 네이티브 `/cns*` 슬래시 명령(`/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-govern` 추가) + `18`개 스킬 및 경량 포인터 규칙 |

```sh
# uvx를 통한 10초 온보딩 (먼저 --dry-run으로 읽기 전용 X-Ray 미리보기; 최소 코어는 --profile light)
uvx swarmcns init --dry-run
uvx swarmcns init --profile light

# 나중에 light 프로필을 full로 업그레이드 (기본값 dry-run; --apply 시 0o600 백업 저장)
cns upgrade-profile full --apply

# 일반 설치 — 전체 SwarmCNS 런타임, 샘플 에픽 없음 (기존 저장소에 권장)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# 스타터 설치 — 전체 SwarmCNS 런타임 + 4개 카드로 구성된 온보딩 예제 에픽 (specs/EPIC_000_CNS)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 선택적 도메인 모듈 (반복 지정 가능)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# 포트폴리오 모드 및 외부 저장소 검증을 위한 선택적 전역 신뢰 CLI (~/.cns/bin/cns)
python3 /path/to/swarmcns/scripts/install_global.py
```

임시 보드 상태가 커밋을 오염시키지 않도록 SwarmCNS의 로컬 생성 디렉터리와 잠금 파일을 저장소의 `.gitignore`에 추가하세요(또는 `python3 cns/epic.py doctor --fix-gitignore` 실행):

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

다음으로 `cns/CNS_AGENT_RULES.md` 내부의 **Section 1 (Localization Checklist)**을 따라 `AGENTS.cns.example.md`를 도구의 지침 파일(`AGENTS.md`, `CLAUDE.md`, 또는 `.cursor/rules/cns.mdc`)에 병합한 뒤, `python3 cns/epic.py check-rules --strict`를 실행해 규칙 충돌이 0건인지 확인하세요. [에이전트 권한](../../docs/AGENT_PERMISSIONS.md)을 통해 매끄러운 Allow/Deny 터미널 프리셋(및 선택적 로컬 Grok Bot 접근)을 구성하고, 전체 구성 세부 사항은 [설치 가이드](../../docs/INSTALLATION.md)를 참고하세요.

[↑ 맨 위로](#목차)

---

## 3. 핵심 Day-1 워크플로

저수준 `claim`, `comment`, `release` 명령을 손으로 입력할 필요가 없습니다. `CNS_AGENT_RULES.md`가 도구에 연결되면 코딩 에이전트가 해당 명령들을 자동으로 실행합니다. 사람의 실제 Day-1 루프는 단 네 단계뿐입니다:

1. **SwarmCNS 설치 및 에이전트 규칙 연결:** 위의 **방법 A (1-프롬프트)**를 사용하거나 Section 2의 수동 설치기를 실행한 뒤, `.gitignore` 줄을 추가하고 도구의 지침 파일(`AGENTS.md`, `CLAUDE.md`, 또는 `.cursor/rules/cns.mdc`)이 `cns/CNS_AGENT_RULES.md`를 가리키게 하며 선택적으로 [에이전트 권한 가이드](../../docs/AGENT_PERMISSIONS.md)를 통해 터미널 허용 목록을 구성합니다. *(경로 중복 잠금: 동일한 작업 트리에서 `owns_paths`가 겹치면 **기본적으로 강제 거부**됩니다. 분리된 `git worktree` 간에는 CLI `stderr`/`--json`과 MCP `cns_claim` JSON 모두에 권고 경고가 출력되며, 분리된 worktree 간에도 중복을 강제 거부하려면 `cns/cns_repo_config.yaml`에 `strict_path_locks: true`를 설정하거나 `--strict-paths`를 전달하세요.)*
2. **기존 저장소 도입 또는 에이전트와 함께 새 프로젝트 계획:**
   - **기존 저장소:** 코딩 에이전트에 [instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)를 붙여넣으면 기존 PRD, 로드맵 및 코드베이스를 읽고 기존 문서 이름을 바꾸지 않은 채 진행 중인 작업을 SwarmCNS 에픽으로 깔끔하게 정리합니다([기존 저장소 도입 핸드북](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **새 프로젝트:** 무엇을 만들고 있는지 설명하고 코딩 에이전트가 첫 번째 에픽, 스펙 및 작업 카드를 작성하도록 하세요. 설계 리스크가 큰 경우 **크루시블(Crucible)**(병렬 전문가 아키텍처/보안 검토) 또는 SwarmCNS 내장 `hardened-epic` 블루프린트를 호출하세요([모범 사례 및 크루시블 핸드북](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
3. **라이브 대시보드 열기:** 로컬 쓰기 가능 대시보드(또는 `scripts/install_global.py` 실행 후 `~/.cns/bin/cns`를 통한 멀티 저장소 포트폴리오 모드)를 실행해 계획을 검토하고, 칸반 대기열을 드래그해 우선순위를 조정하며, **설정(Settings)**에서 **14개 언어(아랍어 및 히브리어 완전 RTL 포함)** 간 전환을 하고, **`↗ 창 분리` (`↗ Pop Out`)**로 임의의 탭을 멀티 모니터 창으로 띄우며, 열린 결정 사항을 승인하세요:

```sh
# 단일 저장소 대시보드 (루프백 127.0.0.1 전용)
python3 cns/epic.py site serve --writable --port 8765

# 멀티 저장소 포트폴리오 대시보드 (scripts/install_global.py 필요)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

4. **코딩 에이전트 또는 병렬 에이전트 시작:** 코딩 에이전트에게 — 또는 병렬 멀티 에이전트 작업(Claude Code / Codex / Cursor 서브에이전트, Antigravity `/swarm`, 또는 멀티 IDE 메타스웜 등)을 시작해 — `specs/CNS_HOME.md`에서 준비된 작업을 실행하도록 지시하세요. 에이전트가 배후에서 자동으로 카드를 할당하고, 파일 범위를 선언하며, 보드 업데이트를 게시하고, 근거를 해시 처리하며, 엄격한 검증을 실행합니다 — 또한 언제든지 `cns recall`로 과거 작업을 검색하거나 `$0` `cns sim-lab`으로 엔진 스모크 테스트를 실행할 수 있습니다.

에이전트가 실행하는 정확한 CLI 명령을 살펴보거나 파워 유저 제어를 직접 호출하고 싶다면 아래 **[6. CLI 치트 시트](#6-cli-치트-시트)**로 이동하거나 [사용자 가이드](../../docs/USER_GUIDE.md) 및 [SwarmCNS 용어집](../../docs/VOCABULARY.md)을 읽어보세요.

[↑ 맨 위로](#목차)

---

## 4. 번들 쇼케이스 체험 및 안전한 업그레이드

자신의 저장소를 변경하기 전에 SwarmCNS 체크아웃 내부에서 직접 SwarmCNS 테스트 스위트를 실행하고 16개 에픽으로 구성된 합성 **데모 프로젝트(Demo Project)**를 탐색해 볼 수 있습니다. 로컬 대시보드는 엄격히 루프백(`127.0.0.1`)에만 바인딩되며 기본적으로 읽기 전용을 유지합니다:

```sh
# 1. 가상 환경을 생성하고 오프라인 테스트 스위트 실행
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 2. 데모 프로젝트 근거 신선도를 검증하고 읽기 전용 대시보드 실행
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# 선택 사항: 쓰기 가능한 인간 제어 평면을 활성화하여 실행
python3 framework/epic.py site serve --writable --repo examples/showcase-demo --port 8766
```

`--writable`을 추가하면 드래그 우선순위 칸반 정렬, 범용 카드 액션, 할당된 카드 불변성 잠금(`HTTP 409`)이 활성화됩니다. 클릭별 안내와 30초 멀티 IDE 충돌 실험실은 [데모 프로젝트 및 충돌 실험실 핸드북](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)을 참고하세요.

조용한 시간대(어떠한 에이전트도 `_cns/`를 활발히 수정하지 않을 때)에 기존 설치본을 업그레이드하려면 최신 SwarmCNS를 가져온 뒤 빠른 단일 명령 업그레이더를 실행하세요:

```sh
# 1. 최신 SwarmCNS 릴리스 가져오기 (PyPI로 설치한 경우 `pip install -U swarmcns` 실행)
git -C /path/to/swarmcns pull

# 2. 프레임워크 코드, 에셋, 규칙, 빠른 닥터 및 저장소 범위 최근 7일 FinOps 텔레메트리 업그레이드
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. 글로벌 신뢰 CLI와 설치된 IDE 플러그인 갱신
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. 로컬 대시보드를 다시 시작해 업그레이드된 UI와 원클릭 "IDE 비용 가져오기" 버튼 불러오기
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

업그레이더는 로컬 수정 사항 및 활성 `in_progress` 할당에 대해 `cns/CNS_MANIFEST.json`을 검증하고(`--force`가 전달되지 않는 한 안전하지 않은 덮어쓰기를 차단), 빠른 `--no-epics` **업그레이드 후 닥터(Post-Upgrade Doctor)**를 실행하며, 저장소 범위 FinOps 사용 텔레메트리를 자동으로 갱신합니다(건너뛰려면 `--no-ingest`, 에픽별 전체 검증은 언제든 `python3 cns/epic.py doctor` 실행).

| `--upgrade`로 업데이트되는 항목 | `--upgrade`로 엄격히 보존되는 항목 |
| :--- | :--- |
| 프레임워크 런타임(`cns/*.py`) 및 템플릿 | `cns/cns_repo_config.yaml` 및 `cns/cns_local_streams.yaml` |
| 대시보드 정적 에셋(`cns/site_assets/`) | `cns/ENV_PREFIX` 및 사용자 지정 `cns/footers/` |
| `cns/CNS_AGENT_RULES.md` 및 `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` | 기존 `AGENTS.md`, `CLAUDE.md` 및 모든 `_cns/` 카드/결정 사항 |

[↑ 맨 위로](#목차)

---

## 5. 빠른 시작 런북 (8가지 주요 워크플로 전체)

오늘 작업하는 방식에 맞는 복사 전용 런북을 선택하세요. 모든 워크플로는 Python 3.10+ 표준 라이브러리와 `PyYAML`만 사용하여 Git 버전 관리 마크다운 및 YAML 위에서 오프라인으로 실행됩니다.

### 자율 수준 선택하기 (레벨 0–5)

| 레벨 | 모드 | 주요 명령 / 진입점 | 안전 가드레일 |
| :--- | :--- | :--- | :--- |
| **0** | **솔로 Git 메모리** | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | 절차 부담 제로, POSIX `flock`, SHA-256 검증 영수증 |
| **1** | **안내형 다음 카드 루프** | `/cns-next` | 선행 조건 점검, `owns_paths` 잠금, 엄격한 `verify` |
| **2** | **스웜, 팀, 패널 및 워크플로** | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | 상호 배타적 `owns_paths` 잠금, `can_edit_code: false` 페르소나, `awaiting: human` 보호막 |
| **3** | **Autopilot 카나리아** | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | 격리된 Git 워크트리, 카나리아 1웨이브 잠금, `basic` 프로필, `<= 5s` 킬 스위치 |
| **4** | **제한된 다중 웨이브 Autopilot** | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red 지출 한도, 단조 `3A` 자가 치유, 교차 모델 `@verifier` |
| **5** | **Reflex 연속 Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` 헌법, 3-선택 정책 스튜디오, `DEC-*` 차단, 인과 롤백 |

### 런북 1 — 단독 코딩 (1개 저장소, 절차 부담 없음)

단독 모드는 보안 절차, 초대, 컨테이너 오버헤드 없이 실행되면서도 POSIX `flock` 잠금, 추가 전용(append-only) 결정 및 해시 결합 근거 신선도를 그대로 강제합니다.

```sh
# 1. SwarmCNS + 스타터 에픽을 한 번 설치
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 2. 로컬 쓰기 가능 대시보드 실행 (루프백 127.0.0.1 전용)
python3 cns/epic.py site serve --writable --port 8765

# 3. 다음 카드를 고르고, 할당하고, 완료 시 해제하고, 체크포인트 및 신선도 검증
python3 cns/epic.py ready --epic specs/EPIC_000_CNS
python3 cns/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_CNS
python3 cns/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_CNS
python3 cns/epic.py checkpoint --epic specs/EPIC_000_CNS
python3 cns/epic.py stale --strict
```

### 런북 2 — 로컬 멀티 IDE 스웜 / 메타스웜 (동일 머신, 초대 불필요)

초대 절차 없이 하나의 저장소에서 Antigravity `/swarm`, Claude Code, Codex, Grok Build (Cursor)를 동시에 실행합니다. 코디네이터는 격리된 워커 브랜치나 워크트리를 파견하기 *전에* 기본 체크아웃에서 `epic.py claim`을 실행하여 실시간 잠금과 대시보드 서브웨이 맵이 즉시 갱신되도록 하며, 선택적 대화형 프로그램 오케스트레이터(`--role program-lead`)는 토큰 소모 없는 반응형 웨이크업을 통해 에픽 단위로 실행 중인 스웜을 직접 지휘할 수 있습니다([로컬 메타스웜 핸드북](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [프로그램 오케스트레이터 핸드북](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. 아직 생성되지 않은 경로를 원자적으로 예약한 뒤, 워커를 파견하기 전에 카드 할당
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. IDE/채팅 간 조율, 실행 중인 에픽 직접 지휘, 반응형 감시 또는 센티널 신호 전송
python3 cns/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth schema freeze"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py check-rules --strict
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
```

### 런북 3 — 분산 / 커뮤니티 팀 스웜 + 임베드 가능한 포털

단독 저장소와 `team.leader`는 마찰 없는 경험을 유지합니다. 외부 `multi_user` 메타스웜에 참여하거나 외부 커뮤니티 기여자를 받을 때는, SwarmCNS가 저장소 외부의 읽기 전용 CLI(`~/.cns/bin/cns`)로 저장소 무결성을 검증하고 컨테이너 샌드박싱을 강제하며 일일 지출 상한을 제한하고 허용 목록 전용 공개 상태 위젯을 내보냅니다([보안 모델](../../SECURITY.md) · [커뮤니티 스웜 포털 핸드북](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).

```sh
# 1. 공식 swarmcns/swarmcns에서 전역 신뢰 CLI를 한 번 설치 (~/.cns/bin/cns)
python3 /path/to/swarmcns/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. AI IDE로 열기 전에 모든 외부 체크아웃을 사전 검증
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. 리더 초대를 통해 참여(require_sandbox: true 및 보수적 할당량 활성화)하고 샌드박스 내부에서 작업
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
~/.cns/bin/cns usage show --repo /path/to/external-repo

# 4. 커뮤니티 기여자 신청(선택 적용) 및 허용 목록 전용 제로-PII 임베드 포털
python3 cns/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 cns/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 cns/epic.py team applications --status pending
python3 cns/epic.py site export-public --out .cns-public --with-embed
```

네이티브 **클라우드 에이전트**(Cognition Devin, OpenHands, Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces)와 **탄력적 클라우드 Docker / GPU 메타스웜 워커 노드**는 루트 소유의 컨테이너 마커를 통해 자동으로 감지됩니다([클라우드 워커 및 샌드박스 핸드북](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [샌드박스 예제](../../examples/zero-trust-sandbox/README.md)).

### 런북 4 — Lean 4 증명 스웜 (`--with-module lean`)

잠긴 `*Defs.lean` 및 `*Stmt.lean` 인터페이스, 2단계 증명/감사 카드, 자동 `#print axioms` 건전성 검사를 통해 Lean 4 정형화 캠페인에서 5~100개 이상의 에이전트를 확장 조율하세요([Lean 4 증명 스웜 핸드북](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [모듈 개요](../../modules/README.md)).

```sh
# 선택적 lean 모듈 설치, 캠페인 블루프린트 스캐폴딩 및 증명 카드 동기화
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 cns/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 cns/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 cns/epic.py lean status --epic specs/EPIC_001_PRV
python3 cns/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### 런북 5 — 범용 AutoResearch / 평가 래칫 (`--with-module experiments`)

SHA-256으로 잠긴 평가 스크립트, 비파괴 폐기 복원, `_cns/experiments/ledger.jsonl`의 추가 전용 리더보드를 사용하여 Karpathy 스타일 기계적 오라클 최적화 루프(`greedy` 또는 상위-$k$ `beam`)를 실행하세요([실험 및 AutoResearch 핸드북](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).

```sh
# 선택적 experiments 모듈 설치, autoresearch 블루프린트 적용 및 평가 웨이브 실행
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 cns/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 cns/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 cns/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### 런북 6 — 메타스웜 마스터 오케스트레이터 / Chief of Staff 및 알림 브리지

**OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **VS Code / GitHub Copilot**, **Windsurf**, **Zed**, **Block Goose**, **Sourcegraph Amp** 또는 커스텀 MCP 에이전트(**Factory**, **Jules**, **LangGraph**, **CrewAI**, **Google ADK**, **OpenAI Agents SDK**, **PydanticAI** — [에이전트 프레임워크 레시피](../../examples/integrations/agent-frameworks/README.md) 참조)를 로컬 `stdio` JSON-RPC 2.0으로 연결하세요(`16`개 `--client` 프리셋). 단조 정책 상한 및 실시간 알림과 함께 포트폴리오 모드에서 여러 저장소를 모니터링하고 스웜을 지휘합니다([Chief of Staff MCP 핸드북](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [마스터 오케스트레이터 핸드북](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. 사용자 수준 MCP 설정 생성 (저장소 로컬 .mcp.json은 절대 커밋하지 마세요)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode

# 2. 외부 루프 마스터 오케스트레이터 (워치독 틱, 워크트리 충돌 조정, 회의론자 QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 cns/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --json

# 3. 멀티 저장소 포트폴리오 대시보드 + 선택적 브라우저 데스크톱 알림 (🔔 Alerts)
python3 cns/epic.py site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos /path/to/repo-a --port 8765
```

| MCP 프로필 | 도구 수 | 역량 및 안전 경계 |
| :--- | :--- | :--- |
| **`core`** *(cns-mcp 기본값)* | `20`개 도구 | 컴팩트 기본 `cns-mcp` 프로필(읽기 `8` + 수신 `2` [`cns_intake_add`, `cns_intake_resolve`] + CoS 쓰기 `8` [`cns_card_status`, `cns_card_archive`] + claim/release `2`); 전체 도구 세트를 사용하려면 `--profile cos` 또는 `--profile full`을 전달하세요. |
| **`readonly`** | `43`개 도구 | 상태, 에픽 간 프리플라이트 정합성(`cns_preflight_check`), 다음 배치 트리아지(`cns_next_batch`), 백그라운드 체인 상태(`cns_chain_status`), 후속 원장(`cns_followon_list`), 로컬 전략 다이제스트(`cns_strategy_digest`), 앰비언트 피어 상태(`cns_ambient_status`), OpenAPI 스펙 목록(`cns_openapi_list`), 업스트림 드리프트 레이더(`cns_upstream_status`), 원콜 Autopilot 다이제스트(`cns_autopilot_report`), 준비 대기열, 카드 읽기, `O(N)` GraphRAG 메모리 검색(`cns_recall_related`), 백로그 정리·일괄 미리보기 및 자가 하우스키핑 드라이런 계획(`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), 페르소나/팀/워크플로 점검(`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), 모델 라우터 및 스킬 카탈로그 상태(`cns_models_status`, `cns_skills_catalog_search`), 교차 저장소 상태(`cns_cross_repo_status`), `L0..L4` 점검(`cns_mandate_check_change`), Autopilot/반응 트리/스킬 상태, PR 증명 게이트(`cns_check_pr_proof`), 연결된 워크트리 점검, FinOps 리더보드, 더티 워크트리 Diff, 검색, 보드 스냅샷, 신뢰/사용량 점검, 규칙/센티널/오케스트레이터 틱, 웹훅 상태, PII가 마스킹된 `cns_ops_due` 및 프라이버시 필터링된 `8`개의 `cns://` 리소스. |
| **`owner_readonly`** | `43`개 도구 | 동일한 `43`개 읽기 전용 도구에 더해 루프백 HTTP MCP(`cns mcp serve --transport http`)를 통한 원격 개인 비서용 소유자 승인 프라이빗 스트림 읽기 접근을 제공합니다. |
| **`inbox_only`** | `2`개 도구 | 블라인드 수신(`cns_intake_add`) 및 작성자 한정 해결 종료(`cns_intake_resolve`, `inbox_intake` 계층) — 외부 이메일 브리지, `support@swarmcns.ai` 백오피스, Google Workspace Gemini, 소셜/Slack/Discord 봇 전용이며 모든 `read`, `cos_write`, `execution_claim` 및 `resources/list` 접근을 거부합니다. |
| **`cos`** *(플러그인 프리셋)* | `84`개 도구 | 격리 수신 및 종료(`cns_intake_add`, `cns_intake_resolve`), 후속 작업 생성 및 트리아지(`cns_followon_add`, `cns_followon_resolve`), 카드 상태 전환(`cns_card_status`), 앰비언트 충돌 어디서나 해결(`cns_ambient_conflict_resolve`), 거버넌스 OpenAPI 호출(`cns_openapi_call`), 격리된 외부 스킬 제안(`cns_skills_propose_external`), 카드/버그/코멘트, 원자적 백로그 승격(`cns_promote_card`), 선택적 `$0` 자가 하우스키핑(`cns_housekeep_run`), 워크트리 GC(`cns_worktree_gc`), 초기화 전 보관 되감기(`cns_rewind_card`), 가역적 카드 보관함/휴지통(`cns_card_archive`/`unarchive`/`trash`/`restore`), `<= 5s` 전역 킬 스위치(`cns_kill_switch_trigger`), 정책 제안, `DEC-*` 해결, `wait-human`, `$0` 회신 초안 및 이메일 작업, 소유자 수신함 지시, 보드 게시, 일시정지/재개, 센티널, 충돌 조정, 회의론자 QA 및 체크포인트 추가. |
| **`full`** | `86`개 도구 | `cns_claim`과 `cns_release` 추가; 형식화된 `effect_class` 및 `outcome_state` 메타데이터와 함께 모든 안전·헌법·할당량 게이트를 적용하며, `HUMAN_ONLY_ESCAPE_TOOLS`는 `6`개 프로필 모두에서 거부됩니다. |

- **엄격한 비-Autopilot 제로-택스(Zero-Tax) 기본값 + 선택적 거버넌스:** `/cns-govern` 또는 `cns/mandates.yaml`로 활성화하기 전까지 SwarmCNS는 거버넌스 부담이나 `DOC-19` 알림을 전혀 발생시키지 않습니다(활성화 시 에이전트 불변 `Layer 0.5` 기본 SwarmCNS AI 헌법, 9개 위임 템플릿, 8개 단조 다이얼 및 인과적 의사결정 롤백이 적용됨). [자율 프로젝트 수명 주기 핸드북](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)을 참조하세요.

> [!TIP]
> **스마트 3단계 모델 라우팅 (연속 Autopilot 활성화 전 권장):** 항상 사용자의 선택입니다 — 아키텍처나 검증 품질을 희생하지 않으면서 연속 무인 실행을 빠르고 경제적으로 유지하려면 3개 계층을 조합하세요:
> 1. **`$0` 결정론적 계층:** 폴링, 트리아지, 이벤트 필터링에는 `cns reflex`와 `wake_on:` 트리거를 사용하세요(`$0` LLM 토큰).
> 2. **연속 루프용 로컬 또는 비용 최적화 호스팅 모델:** 장시간 무인 `cns dispatch` Autopilot 루프는 값비싼 프론티어 모델 대신 로컬 호스팅 모델(**Ollama**, **LM Studio**, **vLLM**)이나 저비용 호스팅 모델(**DeepSeek**, **OpenRouter** Flash/mini)로 라우팅하는 것을 권장합니다.
> 3. **고레버리지 판단용 프론티어 모델:** 프론티어 모델은 아키텍처 설계(`/cns-design`), 복잡한 다중 파일 디버깅, 독립 교차 모델 `@verifier` 감사(`Writer != Auditor`)에 아껴 쓰세요. [Autopilot, 반응 트리, 스킬 및 ACP 핸드북](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) 참고.

- **실시간 알림:** 대시보드 헤더에서 **`🔔 알림` (`🔔 Alerts`)**을 클릭하면 새 결정 사항, 센티널, 일시정지 및 100% 에픽 완료 시 브라우저 데스크톱 알림을 받을 수 있습니다. OpenClaw 채팅 릴레이(Telegram, WhatsApp, Slack, Discord) 또는 예약된 이메일 다이제스트를 `cos_daily_briefing` 및 `cns_ops_due`와 연동해 보세요.

### 런북 7 — 데모 프로젝트, 고급 테스트 랩(Advanced Test Lab) 및 30초 충돌 실험실

16-에픽 **데모 프로젝트(Demo Project)**를 둘러보고, 내장 카드 템플릿과 루프 블루프린트를 살펴보며, `$0` 8-스위트 **고급 테스트 랩(Advanced Test Lab)** 및 20–50 에이전트 규모 벤치마크([examples/advanced-test-lab/](../../examples/advanced-test-lab/README.md))를 실행하고, 30초 **충돌 실험실(Collision Lab)**에서 실시간 멀티 IDE 조율을 스트레스 테스트하거나 SwarmCNS의 정적 AST 및 정형 검증 검사를 로컬에서 실행해 보세요([검증 보고서](../../docs/VERIFICATION.md) · [정형 검증 핸드북](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)).

```sh
# 1. 16-에픽 데모 프로젝트 둘러보기 및 28개 카드 템플릿 / 9개 거버넌스 템플릿 / 24개 루프 블루프린트 (19 엔지니어링 + 5 버티컬) / 4개 스타터 워크플로 / 5개 팀 / 13개 선택적 페르소나 점검
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py mandate templates --json
python3 framework/epic.py blueprint list
python3 framework/epic.py blueprint list --category vertical
python3 framework/epic.py workflow list
python3 framework/epic.py teams list
python3 framework/epic.py personas catalog
python3 framework/epic.py methodology list --json

# 2. 일회성 멀티 IDE 충돌 실험실, 6-프로세스 메타스웜 시뮬레이터, 또는 $0 고급 테스트 랩 + 50-에이전트 규모 하네스 실행
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json

# 3. SwarmCNS 저장소에서 <1s 정적 AST 래칫 및 Lean/TLA+ 정형 동기화 검사 실행
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
```

### 런북 8 — 안전한 Autopilot 체험 (`/cns-autopilot`, 상태 요약 및 `$0` Test Lab)

먼저 `$0`로 **레벨 3–5**를 안전하게 체험하고, `cns autopilot report`로 상태 요약을 확인하거나, 필수 사전 확인과 함께 `/cns-autopilot`을 실행하세요([Autopilot 및 ACP 핸드북](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [자율 프로젝트 수명 주기 핸드북](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)):

```sh
# 1. 모든 결정론적 Autopilot, 브레이커, 패널, 팀 및 워크플로 스위트를 $0로 안전하게 실행
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json

# 2. 저장소에서 Autopilot 실행 가능 여부, 권한 범위 및 상태 요약 미리보기 ($0)
python3 framework/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 framework/epic.py autopilot report --since 24h --history 10 --json

# 3. 필요 시 4계층 오케스트레이션 옵트인 (13개 페르소나, 5개 팀, 패널, 조합형 워크플로)
python3 framework/epic.py personas catalog
python3 framework/epic.py teams list
python3 framework/epic.py panel formats --json
python3 framework/epic.py workflow list
```

**다음 단계:** [FAQ](../../docs/FAQ.md)(`112`문)를 살펴보거나, [47개 운영 핸드북](../../docs/handbooks/README.md)([업스트림 드리프트 레이더 및 자동 유지보수](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md), [외부 봇 및 자동화 스트림](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md), [워크플로, 팀, 페르소나 및 변증법 패널](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md), [품질 게이트, 원격 리스 및 포크 모드](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md), [브레이크스루 발굴 및 변증법 패널](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md), [모델 라우팅 및 API 키](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md), [자율 프로젝트 수명 주기](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md), [커뮤니티 및 지원 제어 평면](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md), [백그라운드 서비스 및 자동 시작](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md), [Git 네이티브 지식 팩토리](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md), [수신함 트리아지 및 이메일 브리지](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md), [핫 패스 프로파일링 및 가속](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md), [엄격한 설계(`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md), [SRE 및 인시던트 운영](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md), [Autopilot, 반응 트리, 스킬 및 ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md), [하이브리드 리콜, `wake_on:` 트리거, 베이크오프 및 Sim-Lab](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md), [PR 증명 패킷 및 신뢰](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md), [교차 모델 검증 및 Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md), [워크트리 및 `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md), [터미널 제어실 및 FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md), [파워 워크플로 (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md), [트래커 및 CRM 브리지](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md), [CRM 및 비즈니스 운영](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md), [자율 봇 플릿 및 기업 운영](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) 포함)을 탐색하거나, [에이전트 터미널 권한](../../docs/AGENT_PERMISSIONS.md), [보안 모델](../../SECURITY.md)(비공개 지원: `support@swarmcns.ai`), [아키텍처 가이드](../../docs/ARCHITECTURE.md)를 검토해 보세요. 선택적으로 `cns upstream init`(기본 비활성)을 활성화하면 노이즈 없이 외부 CLI, MCP 사양 및 SDK 어댑터를 감시할 수 있습니다.

[↑ 맨 위로](#목차)

---

## 6. CLI 치트 시트

`cns/CNS_AGENT_RULES.md`에 연결되면 코딩 에이전트가 아래 카드 수명 주기 명령의 대부분을 자동으로 실행합니다. 대시보드를 실행하거나, 작업을 직접 지휘하거나, 건전성/보안 검사를 실행하거나, 메타스웜을 조율하거나, 자동화 스크립트를 작성할 때마다 이 섹션을 참고하세요.

### 대시보드, 멀티 저장소 포트폴리오 및 공개 내보내기

```sh
# 읽기 전용 또는 쓰기 가능 로컬 대시보드 실행 (엄격히 루프백 127.0.0.1)
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# 하나의 멀티 저장소 포트폴리오 전환기에서 여러 저장소 제공
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# 단일 파일 정적 HTML 스냅샷, 제로 CDN 빌드 리플레이 + SVG 카드, 또는 허용 목록 전용 공개 진행률 포털 빌드
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### 에픽 및 카드 수명 주기 (에이전트가 자동 실행하는 명령)

```sh
# 새 에픽 부트스트랩, 관련 이력 검색 또는 지금 즉시 수행 가능한 작업 점검
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py ready --epic specs/EPIC_001_APP --score
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# 작업 카드, `< 3s` 패스트패스 비공개 카드, 일급 버그 생성 또는 오프라인 중복 ID 번호 재지정
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py new --private --auto-id --title "Capture partner idea" --scope "Draft notes" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene
python3 cns/epic.py bulk --all-epics
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# 선언된 파일 소유권과 함께 원자적 할당(선택적으로 형제 워크트리 생성), 코멘트, 되감기, 해제, 백로그 승격 및 체크포인트
python3 cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 cns/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 cns/epic.py worktree list
python3 cns/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 cns/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

### 템플릿, 블루프린트 및 소유자 수신함

```sh
# 내장 카드 템플릿 탐색 및 적용 (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# 원자적 다중 카드 루프 블루프린트 탐색 및 적용 (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, solo-founder, research-desk, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint list --category vertical
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# _cns/OWNER_INBOX.md에서 사람 지시사항 대기열 조회 또는 수신 확인
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1

# Stream #1 수신함에 격리된 INB-* 항목 등록, 이메일 동기화 또는 트리아지
python3 cns/epic.py intake add --title "Investigate retry spike" --body "Observed 502s on edge relay"
python3 cns/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --confirm

# 선언적 cns_factory.yaml 구성 내보내기, 계획 및 적용
python3 cns/epic.py factory export --output cns_factory.yaml
python3 cns/epic.py factory plan --file cns_factory.yaml
```

### 메타스웜 보드, 예약, 일시정지 / 재개 및 크래시 복구

```sh
# 실시간 접속 상태 확인, 보드 스레드 읽기/검색, IDE 간 또는 에픽 직접 메시지 게시
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300

# 아직 생성되지 않은 에픽 번호, 카드 ID 또는 파일 경로의 원자적 예약
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# 비상 일시정지 / 재개, 반응형 일시정지 대기, 비파괴 보드 보관 및 Git 동기화
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# 단일 오케스트레이터 백그라운드 스웜 체인 및 영속 후속 원장
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
python3 cns/epic.py chain status
python3 cns/epic.py chain setup --dry-run
python3 cns/epic.py followon list
python3 cns/epic.py followon summary --json

# 멈춘 잠금 점검(읽기 전용), 범위 제한 더티 워크트리 Diff 보기 또는 크래시된 잠금 일괄 회수
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### 건전성 검사, 검증, 규칙 린팅 및 업그레이드

```sh
# 업그레이드 후 닥터 (`DOC-01`..`DOC-21`, 기본값 읽기 전용; --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack 선택 적용) 및 비파괴 Shipped GC
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# 엄격한 에픽 검증, PR 증명 게이트, 옵트인 Plan/QA 게이트, 영수증, 근거 신선도, 백로그 정합성, 프라이버시 점검, 의존성 위생 및 규칙 린터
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

# 10초 저장소 온보딩, 설치/안전 업그레이드 또는 전역 신뢰 CLI (~/.cns/trusted/) 갱신
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### 제로 트러스트 보안, 기기 예산, 샌드박스 및 팀 거버넌스

```sh
# AI IDE로 열기 전에 읽기 전용 전역 신뢰 CLI로 모든 외부 저장소 사전 검증
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 신뢰 정책, 기기 하드웨어 프로필, 실시간 터미널 제어실, FinOps 리더보드 및 수집, Docker 샌드박스 점검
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

# 멀티 유저 초대, 기여자 신청 및 멤버 관리
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### 네이티브 MCP 서버, 마스터 오케스트레이터 및 선택 모듈

```sh
# Claude, Antigravity, Cursor, Codex, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw 또는 VS Code용 최소 권한 MCP 설정 출력 또는 stdio 서버 실행
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client amp
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# 마스터 오케스트레이터 외부 루프 (상태, 정책 상한, 워치독 틱, 충돌 조정, 회의론자 QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# 선택적 모듈 (--with-module로 활성화한 경우), Autopilot/Reflex/Skills/ACP, 서명된 웹훅, IDE 플러그인 및 UI 하이라이트 덱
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

[↑ 맨 위로](#목차)
