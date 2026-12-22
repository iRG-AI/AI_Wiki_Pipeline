# AGENTS.md

> Claude 외 코딩 에이전트(Codex 등)용 사본이다. 내용은 `CLAUDE.md` 와 같고, 어긋나면 **`CLAUDE.md` 가 이긴다**.
> 갱신 방법(v4.0 3단계, 2026-10-12~): `CLAUDE.md` 를 고친 뒤 이 파일을 다시 만든다 — 이 머리글 + `CLAUDE.md` 4행부터 끝까지.
> (예전 이 파일 끝에 붙어 있던 v2.5 시절 「Imported Claude Cowork project instructions」 사본은 낡아서 뺐다. 프로젝트 지침 원본은 Cowork 프로젝트 설정에 있다.)

- **대표님과 직접 대화하는 메인 세션은 PM(pm-wiki) 이다 — 세션을 시작하면 `.claude/pm/PM_ROLE.md` 를 읽고 따른다.** 워커 서브에이전트(`implementer` · `verifier` · `investigator` · `scribe`)는 이 줄을 따르지 않는다.

**현재 버전: v4.35.3** (2026-12-22) · 레포 경로: `<REPO_ROOT>` = `~/Dev/AI_Wiki_Pipeline` · GitHub `iRG-AI/AI_Wiki_Pipeline`

> v4.10: 꿀팁 「기타」+태그 없음 재분류(`recategorize_tips.py`)
> v4.12: `promo_main` 만으론 판매 제외 안 함
> v4.18: 꿀팁 두 번째 입구 = 텔레그램 전용 봇
> v4.19: 꿀팁 판정 글자에서 URL 제외(`guess_meta`)

경위: [배경](docs/claude_md_background.md#bg-versions) · [덜어낸 경위](docs/claude_md_background.md#bg-diet2). 옛 경로·이름이 박힌 문서·스크립트는 갱신 대상(`docs/tasks/` 옛 지시서는 그대로).

## Commands

→ `docs/commands.md` — **명령 실행 전에 읽는다.** 진단 1순위는 「상태 스냅샷」, OAuth 재발급 뒤에는 「OAuth 계정 일치 검증」(1유닛)이 필수다.

## 🚨 보안 및 안전 최우선 개발 원칙 (Security & Safety Guidelines)

코드 설계·수정 시 **보안·예외 안전성이 1순위** — 기능보다 보안 정책 준수와 계정 보호가 먼저다.

1. **플랫폼 보안 규정 준수 · 계정 보호 (Anti-Abuse)**
   - 구글(YouTube)·노션 등 외부 API 가 401(인증 만료)·403(권한 거부·프로젝트 정지 등)이면 **연쇄 요청을 멈추고 즉시 프로세스를 강제 종료**한다.
   - 실패 요청을 루프로 난사하지 않는다(계정 도용 오인 → 연쇄 정지).
2. **견고한 예외 처리 · 스케줄러 안전장치**
   - 일시 오류(429 · 5xx) 재시도는 고정 대기가 아니라 **지수 백오프** 필수.
   - 무한 루프·과도한 재시도를 막고, 최대 시도 초과 시 실패를 기록하고 중단한다.
3. **자산 격리**: 개발·테스트는 별도 테스트용 구글 계정·GCP 프로젝트로(메인 계정 정지 예방).

## 아키텍처 개요

파이프라인 도식: [배경](docs/claude_md_background.md#bg-diet2).

### 핵심 파일 역할

→ `.claude/rules/architecture.md` (코드 파일 Read 때 자동으로 읽힌다).

### 중요한 제약사항

`.claude/rules/constraints.md` — **구현·검수 전에 반드시 읽는다**(코드 Read 때 자동). 핵심:
- 장부 `data/library.db` 가 없거나 0건이면 **던진다(fail-closed)** — 빈 장부를 만들거나 빈 결과로 바꾸지 말 것. 「저장 15 · Skip 0」은 성공이 아니라 캐시 이상 신호.
- 한글은 장부 topics·tags · 재생목록명 · Obsidian 파일명 모두 `.normalize('NFC')`.
- YouTube 할당량 하루 10,000 유닛, 일 경계 태평양시(KST 16:00). 실패 요청도 소비 → 재생목록 추가 하루 약 190건 상한.
- 대기 큐 안전장치(중복 미적재 · 연속 실패 10회 중단 · `invalid_grant` 즉시 중단 · dead-letter) 건드리지 말 것.
- 401/403 은 즉시 중단(재시도 아님). `403 playlistItemsNotAccessible` 은 **계정 불일치부터 의심**(재생목록 삭제 아님, 토큰은 「타이쿤안」 채널로).
- Gemini 429 는 `quotaId` 로 두 종류를 구분, 5xx 는 재시도. Vault 실제 경로는 중첩(`AI LLM Wiki/AI LLM Wiki`).

### launchd 데몬

→ `.claude/rules/launchd.md` — launchd 조작(load·unload·kickstart·plist 수정) 전에 읽는다.

### 보안 — 절대 커밋 금지

`.gitignore` 대상: `.env`, `.env.*`, `node_modules/`, `__pycache__/`, `*.log`, `playlists.json`, `.DS_Store`, `.claude/settings.local.json`, `wiki_index.json`, `wiki_index.vec`, `.migrate_state.json`, `.quota_state.json`, `.wiki_state.json`, `.wiki_quota.json`, `pending_playlist_adds*`, `.run_state.json*`, `.video_quota.json`, `data/`(장부·백업), `KakaoTalk_Chat_*`, `Claude outputs/`, `.codex/`.
> ⚠️ **새 상태 파일을 만들면 `.gitignore` 패턴을 재확인한다** — `git check-ignore -q <파일>` ([사고 경위](docs/claude_md_background.md#bg-diet2)).

`.env`·`.claude/`(일부)·상태 파일은 gitignore라 **`git clone`으로 복제되지 않는다** — 환경 이전은 `mv`/수동 복사.

### 로그 · 진단

- `scheduler.log` · `scheduler-stdout.log` 는 통째로 읽지 말고 `tail`/`grep`(10MB 넘으면 자동 회전).
- 진단은 추측 말고 근거 먼저 — 로그, `git status`, `launchctl list | grep irichgreen`, mtime, 상태 파일, 큐 건수.

---

## 운영 체계 — pm-wiki · 워커 · Cowork (2026-10-31~)

- **pm-wiki**(PM, 지침 `.claude/pm/PM_ROLE.md`): 지시서 → 워커 호출 → 검수 → `git push`(검수·회귀 통과 뒤 승인 없이, `--force` 금지). 작은 수정(한 파일 20줄 안팎, 확인 뻔함)만 직접 고치고 테스트를 직접 돌린다. 그 밖의 코드·문서 직접 수정, 워커가 도는 동안 파일 수정 금지.
- **워커**(`.claude/agents/`): `implementer` 실행 · `verifier`(읽기 전용) 검수 · `investigator`(읽기 전용) 조사 · `scribe` 문서 기록. 지시서 범위 밖 변경 · `git push` 금지.
- **Cowork(CW)**: 정시 판정·상담·조사 메모. 레포·장부·데몬 쓰기 금지, XP 파일로만.
- 흐름: 지시 → `docs/tasks/` 지시서(파일 10개 초과면 분할) → implementer → verifier → 미달 재지시(3회) → push.
- **승인은 대표님의 작업 요청 메시지 자체**다 — 그 범위 안의 지시서·워커 실행은 묻지 않는다. 범위 초과·고를 안이 갈리면 그 점만 묻는다. 범위 밖 변경·지시서에 없는 장부 쓰기·외부 발송·launchd/`.env`/OAuth·운영 상태 파일 손수정은 멈추고 묻는다.
- XP 보드 `~/Documents/Claude/XP/`(정본 `README.md`): 세션 시작 때 `open/` 확인, 요청서는 `new_xp.sh <발주코드>` 로만, 파일명·번호 불변.
- 훅: `guard_run_window.sh` — 장부 쓰기·launchd 조작은 매시 분 50~59·00~20 에, 코드·plist 편집은 정시 실행·wiki-ingest 창과 실행 중에 막는다. `gate_subagent_stop.sh` — 워커 종료 전 공개 레포 규칙·gitignore·`README.html`·문법·회귀 23종 검사, 미통과면 3회 되돌림.
- `.claude/` 의 agents·pm/PM_ROLE.md·hooks·settings.json·`pm-wiki.sh` 는 git 추적, agent-memory·pm/local 은 gitignore.

## 산출물 규칙

- 커밋 전 **`README.md`만** 갱신한다. **`README.html`은 폐지 — 다시 만들지 않는다.**
- 버전 이력: README 「📝 버전 히스토리」 = 요약표 3칸 `| **[vX.Y.Z](docs/changelog/YYYY-MM.md#vX-Y-Z)** | 날짜 | **제목** |`(내림차순) + 월별 링크뿐. 상세는 `docs/changelog/YYYY-MM.md` 맨 위에 앵커 `<a id="vX-Y-Z"></a>` 와 함께. 정본 `docs/changelog/README.md`, 감지 `scripts/test_readme_changelog.py`.
- 버전 부여: 단일 줄 · HEAD 기준(`git log --oneline -1`) · 새 행이 요약표 맨 위가 아니면 번호가 틀린 것 · push 한 번호는 고쳐 쓰지 않는다. 메이저 = 아키텍처 확장(소스·저장소·합성 엔진 추가), 마이너 = 기능·동작·안정성, **패치 = 수정·문서·테스트(문서만도 PATCH)**. `-a`·`-b` 접미사 금지. MAJOR, 또는 소스·저장소·실행 경로·예약 작업을 바꾸는 MINOR 는 README 본문도 같은 커밋에서 맞춘다.
- `CLAUDE.md`는 구조·제약이 바뀔 때 갱신, 이력은 `docs/claude_history.md` 맨 위에. `AGENTS.md`는 git 추적 대상 — `CLAUDE.md` 와 함께 갱신하고, 어긋나면 **`CLAUDE.md`가 이긴다**.
- 문서에 **개인 절대경로를 새로 쓰지 않는다** — `<REPO_ROOT>/...` 또는 `~/...` (기존 표기는 소급 정리 안 함).
- 작업지시서는 `docs/tasks/YYYY-MM-DD-<슬러그>.md`(번호 `[CC-MMDD-X]`), pm-wiki 가 쓰고 워커가 실행한다.
- `git push`는 검수·회귀 통과 뒤 PM 이 승인 없이 한다(`--force` 금지).

## 변경 이력

→ `docs/claude_history.md` (운영 이력 · 새 줄은 그 파일 맨 위) · 버전 이력은 `docs/changelog/`
