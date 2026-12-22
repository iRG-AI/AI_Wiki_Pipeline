# [CC-1222-A] 문맥 다이어트 2 — CLAUDE.md · PM_ROLE.md 줄이기 (XP-ERP-1222-10)

작업자: implementer. 규칙은 CLAUDE.md 가 정본. 커밋까지만(push 금지).

## 배경
CLAUDE.md(약 16KB)와 PM 역할 파일 `.claude/pm/PM_ROLE.md`(약 18.5KB)는 매 세션 · 압축 직후 다시 읽힌다. 규칙은 그대로 두고 경위 · 사례 · 숫자 · 옛 버전 이야기를 배경 문서로 옮겨 크기를 줄인다. 요청서: `~/Documents/Claude/XP/open/XP-ERP-1222-10.md`(읽기만).

## 범위
- 바꿀 파일: `CLAUDE.md` · `AGENTS.md`(CLAUDE.md 와 같은 내용으로 동기) · `.claude/pm/PM_ROLE.md` · `docs/claude_md_background.md`(옮겨 받음, 앵커 추가 가능) · 새 파일 `.claude/pm/PM_ROLE_background.md`(PM_ROLE 경위 받을 곳) · 새 파일 `docs/tasks/2026-12-22-context-diet-2-map.md`(대응표) · README 요약표 1행 + `docs/changelog/2026-12.md` 1항목(v4.35.3 · PATCH) · `docs/claude_history.md` 맨 위 1줄.
- 바꾸면 안 되는 것: 코드 · 설정(.claude/settings.json · 훅) · `.claude/rules/*.md` 의 규칙 문장(옮겨 넣는 것은 가능) · 전역 `~/.claude/` · 다른 프로젝트 · `.claude/pm/local/`.

## 확인(먼저)
| 항목 | 명령 | 기대 |
|---|---|---|
| 시작 크기 | `wc -c CLAUDE.md AGENTS.md .claude/pm/PM_ROLE.md` | 약 16268 · 16661 · 18573 |
| 회귀 | `scripts/run_all_tests.sh` | 23/23 |

## 줄이는 원칙
1. 규칙(해라 · 하지 마라 · 언제 무엇을 읽어라)은 하나도 지우지 않는다. 뜻을 바꾸지 않고 짧게.
2. 경위 · 실측 숫자 · 날짜 이야기 · 사례 · 옛 버전 나열(예: CLAUDE.md 머리 「v4.10 · v4.12 · v4.18 · v4.19」 인용줄, 옛 경로 이관 이야기)은 배경 문서로 옮기고 그 자리에 링크 하나. 결정 날짜 괄호(「2026-11-04 대표님 결정」 등)는 배경 문서로 옮겨도 된다.
3. 특정 파일을 다룰 때만 필요한 상세는 `.claude/rules/` 의 해당 파일로 옮겨도 된다(이미 있는 파일에 덧붙이기만).
4. 보안 · 데이터 보호 · 외부 발송 금지 · 계정 보호(🚨 절) · 시간 창 · push 규칙 · 커밋 금지 목록은 본문에 남긴다.
5. PM_ROLE.md 머리의 「목적 · 내 역할 · 세션 시작 시 HANDOFF 예약 다시 걸기」 · 워커 선택 표 · 멈추고 묻는 것 · 하지 말 것 은 남긴다. Codex 지시 명령 등 긴 예시 명령은 `.claude/pm/ref/tools.md` 로 옮기고 링크로 바꿔도 된다(이미 있는 내용이면 링크만).

## 단계
1. 각 파일의 규칙 문장을 목록으로 뽑아 대응표 파일에 「원래 문장(요지) → 새 위치(파일 · 절)」로 적는다.
2. CLAUDE.md 를 줄이고 AGENTS.md 를 같게 맞춘다(AGENTS.md 머리의 AGENTS 전용 줄이 있으면 유지).
3. PM_ROLE.md 를 줄인다.
4. 문서 버전 v4.35.3: README 「현재 버전」 · 요약표 맨 위 1행 · CLAUDE.md · AGENTS.md 「현재 버전」 · changelog 앵커 `<a id="v4-35-3"></a>` · claude_history 맨 위 1줄.
5. `scripts/run_all_tests.sh` · `/opt/homebrew/bin/python3 scripts/test_readme_changelog.py` 통과 확인 → 커밋(`[CC-1222-A] v4.35.3 …`).

## 기준표
| # | 기준 |
|---|---|
| 1 | CLAUDE.md ≤ 8,192 바이트, PM_ROLE.md ≤ 10,240 바이트 |
| 2 | 대응표의 모든 규칙이 새 위치에 실제로 있다(누락 0) |
| 3 | AGENTS.md 가 CLAUDE.md 와 같은 규칙 · 같은 버전 |
| 4 | 회귀 23/23 · test_readme_changelog 통과 |
| 5 | 새 링크가 모두 실제 파일 · 앵커를 가리킨다 |
| 6 | 코드 · 설정 · 범위 밖 파일 변경 0 · 개인 절대경로 · 맥 이름 추가 0 |

## 하지 말 것
규칙 삭제 · 뜻 바꾸기 · push · 코드 수정 · README.html 생성.

## 롤백
`git revert <커밋>`.

## 범위 밖
전역 CLAUDE.md · MEMORY.md(PM 이 따로 정리) · 훅 출력 줄이기.
