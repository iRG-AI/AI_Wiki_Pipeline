# [CC-1222-A] 문맥 다이어트 2 — 규칙 대응표

「원래 문장(요지) → 새 위치(파일 · 절)」. 각 줄의 검증 문구가 새 위치 파일에 실제로 있는 것을 작업 때 문자열 검색으로 확인했다(누락 0). 덜어낸 원문은 `docs/claude_md_background.md#bg-diet2` · `.claude/pm/PM_ROLE_background.md` 에 있다. 가드 테스트(`test_claude_md_budget.py`)가 요구하는 필수 제목 7개와 머리 `> v4.xx:` 4줄은 그대로(요지만 한 줄로) 두었다.

| # | 원래 문장(요지) | 새 위치 | 검증 문구 |
|---|---|---|---|
| 1 | PM 메인 세션은 PM_ROLE 을 읽고 따른다 · 워커는 따르지 않는다 | `CLAUDE.md` · 머리 포인터 | `PM_ROLE.md 를 읽고 따른다` |
| 2 | 명령 실행 전 docs/commands.md 읽기 · 상태 스냅샷 · OAuth 계정 일치 검증 필수 | `CLAUDE.md` · Commands | `「OAuth 계정 일치 검증」(1유닛)이 필수` |
| 3 | 보안 1: 401/403 이면 연쇄 요청 중단 · 즉시 종료 | `CLAUDE.md` · 🚨 1 | `즉시 프로세스를 강제 종료` |
| 4 | 보안 1: 실패 요청 루프 난사 금지 | `CLAUDE.md` · 🚨 1 | `루프로 난사하지 않는다` |
| 5 | 보안 2: 지수 백오프 필수 · 최대 시도 초과 시 기록 후 중단 | `CLAUDE.md` · 🚨 2 | `지수 백오프` |
| 6 | 보안 3: 테스트용 구글 계정·GCP 격리 권고 | `CLAUDE.md` · 🚨 3 | `별도 테스트용 구글 계정` |
| 7 | 파이프라인 도식 · 레거시 모드 | `docs/claude_md_background.md` · bg-diet2 전체 파이프라인 도식 | `processMasterIngest` |
| 8 | 핵심 파일 역할은 rules/architecture.md | `CLAUDE.md` · 아키텍처 | `.claude/rules/architecture.md` |
| 9 | 제약: 장부 없음/0건이면 던진다(fail-closed) | `CLAUDE.md` · 중요한 제약사항 | `fail-closed` |
| 10 | 제약: NFC | `CLAUDE.md` · 중요한 제약사항 | `.normalize('NFC')` |
| 11 | 제약: YouTube 할당량 10,000 · 태평양시 · 하루 약 190건 | `CLAUDE.md` · 중요한 제약사항 | `약 190건 상한` |
| 12 | 제약: 대기 큐 안전장치 건드리지 말 것 | `CLAUDE.md` · 중요한 제약사항 | `dead-letter) 건드리지 말 것` |
| 13 | 제약: 401/403 즉시 중단 · playlistItemsNotAccessible 은 계정 불일치부터 | `CLAUDE.md` · 중요한 제약사항 | `계정 불일치부터 의심` |
| 14 | 제약: Gemini 429 quotaId · 5xx 재시도 · Vault 중첩 경로 | `CLAUDE.md` · 중요한 제약사항 | `Vault 실제 경로는 중첩` |
| 15 | launchd 조작 전 rules/launchd.md 읽기 | `CLAUDE.md` · launchd 데몬 | `.claude/rules/launchd.md` |
| 16 | 커밋 금지 목록(.env … .codex/) | `CLAUDE.md` · 보안 — 절대 커밋 금지 | `.codex/` |
| 17 | 새 상태 파일은 git check-ignore 재확인 · 사고 경위 | `CLAUDE.md` · 보안 — 절대 커밋 금지 | `git check-ignore -q` |
| 18 | 사고 경위 원문(pending_playlist_adds, 2026-08-17) | `docs/claude_md_background.md` · bg-diet2 새 상태 파일 사고 | `2026-08-17` |
| 19 | .env·.claude 는 clone 으로 복제되지 않는다 | `CLAUDE.md` · 보안 — 절대 커밋 금지 | `복제되지 않는다` |
| 20 | 로그는 tail/grep · 10MB 회전 | `CLAUDE.md` · 로그 · 진단 | `tail/grep` |
| 21 | 진단 원칙: 근거 먼저 | `CLAUDE.md` · 로그 · 진단 | `근거 먼저` |
| 22 | 옛 경로 이관 · 옛 이름 문서는 갱신 대상 | `CLAUDE.md` · 머리 인용 + 배경 | `갱신 대상` |
| 23 | 옛 이관 원문(2026-10-16 등) · v4.10~v4.19 인용 | `docs/claude_md_background.md` · bg-diet2 머리 | `2026-10-16에` |
| 24 | PM 역할: 지시서→워커→검수→push · 작은 수정 · 워커 중 수정 금지 | `CLAUDE.md` · 운영 체계 | `워커가 도는 동안 파일 수정 금지` |
| 25 | 워커 권한: 범위 밖 변경 · push 금지 | `CLAUDE.md` · 운영 체계 | `git push 금지` |
| 26 | CW 레포·장부·데몬 쓰기 금지 · XP 파일 | `CLAUDE.md` · 운영 체계 | `레포·장부·데몬 쓰기 금지` |
| 27 | 흐름: 지시서 분할 · 재지시 3회 | `CLAUDE.md` · 운영 체계 | `재지시(3회)` |
| 28 | 승인은 작업 요청 메시지 자체 · 범위 밖은 멈추고 묻는다 | `CLAUDE.md` · 운영 체계 | `작업 요청 메시지 자체` |
| 29 | XP 보드 규칙(open/ 확인 · new_xp.sh · 번호 불변) | `CLAUDE.md` · 운영 체계 | `new_xp.sh` |
| 30 | 훅 guard_run_window · gate_subagent_stop | `CLAUDE.md` · 운영 체계 | `guard_run_window.sh` |
| 31 | git 추적/비추적 .claude 파일 | `CLAUDE.md` · 운영 체계 | `pm/local` |
| 32 | 운영 체계 원문(결정 날짜 포함) | `docs/claude_md_background.md` · bg-diet2 운영 체계 상세 | `2026-11-04~` |
| 33 | README.md 만 · README.html 폐지 | `CLAUDE.md` · 산출물 규칙 | `README.html` |
| 34 | 버전 이력 요약표 3칸 · 앵커 · 정본 · 감지 | `CLAUDE.md` · 산출물 규칙 | `test_readme_changelog.py` |
| 35 | 버전 부여(HEAD 기준 · 패치 · -a/-b 금지 · MAJOR/MINOR README 본문) | `CLAUDE.md` · 산출물 규칙 | `-a·-b 접미사 금지` |
| 36 | CLAUDE.md 갱신 · 이력 · AGENTS.md 추적 · CLAUDE.md 가 이긴다 | `CLAUDE.md` · 산출물 규칙 | `CLAUDE.md가 이긴다` |
| 37 | 개인 절대경로 새로 쓰지 않는다 | `CLAUDE.md` · 산출물 규칙 | `개인 절대경로를 새로 쓰지 않는다` |
| 38 | 작업지시서 위치 · 번호 | `CLAUDE.md` · 산출물 규칙 | `docs/tasks/YYYY-MM-DD` |
| 39 | push 는 검수·회귀 통과 뒤 승인 없이 · --force 금지 | `CLAUDE.md` · 산출물 규칙 | `--force 금지` |
| 40 | 산출물 규칙 원문 | `docs/claude_md_background.md` · bg-diet2 산출물 규칙 상세 | `ERP·asset_manage` |
| 41 | 변경 이력은 docs/claude_history.md | `CLAUDE.md` · 변경 이력 | `docs/claude_history.md` |
| 42 | PM_ROLE 목적 · 결정과 승인만 올린다 | `.claude/pm/PM_ROLE.md` · 머리 | `대표님 손이 가는 일을 최소로` |
| 43 | 내 역할: 작은 수정 기준 · 테스트 직접 · 장부/launchd 는 작은 수정 아님 | `.claude/pm/PM_ROLE.md` · 0 | `작은 수정이 아니다` |
| 44 | verifier 필수 · 워커 도는 동안 수정 금지 | `.claude/pm/PM_ROLE.md` · 0 | `**반드시** verifier` |
| 45 | 세션 시작 HANDOFF 예약 첫 턴에 다시 걸기 | `.claude/pm/PM_ROLE.md` · 0 | `첫 턴에 세션 예약` |
| 46 | 결론 먼저 · Pinboard | `.claude/pm/PM_ROLE.md` · 1 | `Pinboard` |
| 47 | 세션 하루 하나 · 자동 압축 · 교체 제안 금지 · 「[압축 후 재개]」 | `.claude/pm/PM_ROLE.md` · 1 | `[압축 후 재개]` |
| 48 | 교체는 날짜 바뀐 뒤 첫 대화에서 한 번만 | `.claude/pm/PM_ROLE.md` · 1 | `한 번만` |
| 49 | 인수인계 15KB · 보관 파일 | `.claude/pm/PM_ROLE.md` · 1 | `15KB` |
| 50 | 직접 많이 읽지 않는다 · 요약만 | `.claude/pm/PM_ROLE.md` · 1 | `요약(결론 · 파일:줄 · 숫자)만` |
| 51 | Antigravity 먼저 · agy -p 직접 금지 · Explore 금지 | `.claude/pm/PM_ROLE.md` · 1 | `직접 agy -p` |
| 52 | 수명주기 ①~⑥ · 재지시 3회 | `.claude/pm/PM_ROLE.md` · 2 | `재지시는 지시서당 3회까지` |
| 53 | 지시서 필수 항목 · 공개 레포 규칙 | `.claude/pm/PM_ROLE.md` · 2 | `**맥 이름·집 대역·개인 절대경로·.env 값 금지**` |
| 54 | 워커 한 번에 끝나는 크기 · 10개 초과 분할 | `.claude/pm/PM_ROLE.md` · 2 | `워커 한 번에 끝나는 크기` |
| 55 | 장부 쓰기는 사본 dry-run 기대값 | `.claude/pm/PM_ROLE.md` · 2 | `사본 장부에서 dry-run` |
| 56 | push 승인 없이 · --force 금지 | `.claude/pm/PM_ROLE.md` · 2 | `--force 금지` |
| 57 | 워커 선택 표(implementer/investigator/verifier/scribe) | `.claude/pm/PM_ROLE.md` · 3 | `investigator` |
| 58 | scribe 에 맡기지 않는 경우 · 호출 때 넘기는 것 | `.claude/pm/PM_ROLE.md` · 3 | `scribe 에 맡기지 않는다` |
| 59 | 일 나누기: Codex 구현 · agy 정찰 · 구현 뒤 PM 전건 재실행 | `.claude/pm/PM_ROLE.md` · 3 | `전건을 직접 다시 돌린다` |
| 60 | Codex 명령 · 끝 감시 · 지시서에 넣을 것 4가지 | `.claude/pm/ref/tools.md` · Codex 구현 지시 | `codex-companion.mjs` |
| 61 | 검수 기준 7항목 원문 | `.claude/pm/PM_ROLE_background.md` · 4절 검수 기준 열거 (원문) | `게이트 로그` |
| 62 | 4절: 통과 조건은 기준표 전부 ✅ | `.claude/pm/PM_ROLE.md` · 4 | `기준표 전부 ✅` |
| 63 | 멈추고 묻는 것 5가지 묶음 | `.claude/pm/PM_ROLE.md` · 5 | `brew upgrade` |
| 64 | 시간 창 분 50~59 · 00~20 | `.claude/pm/PM_ROLE.md` · 5 | `분 50~59 · 00~20` |
| 65 | XP 왕복: 턴마다 open/ · 증빙 회신 · 3라운드 · SendMessage | `.claude/pm/PM_ROLE.md` · 6 | `SendMessage` |
| 66 | 하지 말 것 | `.claude/pm/PM_ROLE.md` · 7 | `git push --force` |
| 67 | PM_ROLE 결정 날짜 · 원문 | `.claude/pm/PM_ROLE_background.md` · 결정 날짜 | `2026-11-12` |
| 68 | PM_ROLE: 직접 읽을 땐 필요한 줄 범위만 · 보고서 전문 붙여 넣기 금지 | `.claude/pm/PM_ROLE.md` · 1 | `필요한 줄 범위만` |
| 69 | 승인 줄: XP 요청서는 대표님이 진행하라고 한 메시지부터 | `CLAUDE.md` 운영 체계 · `.claude/pm/PM_ROLE.md` · 2 | `진행하라고 한 메시지부터` |
| 70 | 지시서 한 번에 하나 | `.claude/pm/PM_ROLE.md` · 2 | `지시서 한 번에 하나` |
| 71 | 절 제목에 항목 개수를 쓰지 않는다 | `.claude/pm/PM_ROLE.md` · 1 | `항목 개수` |
| 72 | 예약은 새 세션 첫 턴에 다시 걸리므로 예약 때문에 세션을 잇지 않는다 | `.claude/pm/PM_ROLE.md` · 1 | `예약 때문에 세션을 이어 두지` |
| 73 | [문맥 안내] 받으면 「현재 상태」만 갱신(보고에 적지 않는다) | `.claude/pm/PM_ROLE.md` · 1 | `보고에 적지 않는다` |
| 74 | 버전 부여: 그 전 「버전 유지」 이력 줄은 그대로 | `CLAUDE.md` 산출물 규칙 | `「버전 유지」` |
| 75 | pgrep 명령 · 인수인계 절 이름 3개 · XP 알림 · claude_history 날짜 | `.claude/pm/PM_ROLE.md` · 5/1/6 · `CLAUDE.md` 산출물 규칙 | `pgrep -f "scheduler.js|wiki_ingest.py|sync_obsidian.py"` |
| 옛 PM_ROLE 6절 「CW 에 넘길 것은 XP 요청서로 두고 대표님께 알린다」 | .claude/pm/PM_ROLE.md 6절 |
