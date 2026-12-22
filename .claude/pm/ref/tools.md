# 외부 도구 — agy-run · Codex 리뷰 · 실패 대응 (asset_manage 에서 이식 — 2026-11-11)

> agy-run 이나 Codex 리뷰를 부르기 전, 외부 도구가 실패했을 때 읽는다.
> asset_manage `.claude/pm/ref/tools.md`(2026-11-10 대표님 승인 규칙)를 이 저장소에 맞춰 옮겼다. PM_ROLE 본문과 어긋나면 **PM_ROLE 이 우선**한다.

- **넓은 읽기는 Antigravity 먼저**: 구조 파악 · 파일 여러 개 훑기 · 외부 문서 조사는 `~/Documents/mac-health/agy-run "<질문>. 파일은 읽기만 하고 수정 · 생성하지 말 것. 40줄 이내."` 로 맡긴다(Gemini · Claude 토큰 0 · 1회 약 1분). agy-run 은 `agy -p --mode plan --sandbox --model gemini-4-argon-medium` 을 감싸 실패 시 gemini-3.8-flash-medium 으로 1회 재시도하고 호출마다 사용량을 기록한다. 원인 해석 · 판정 · 계획서 초안처럼 판단이 필요한 일만 investigator(Opus)에게 준다. agy 요약을 사실로 쓰기 전에 파일:줄 1 ~ 2곳을 직접 대조한다.
- **Codex 리뷰 먼저**: verifier 를 부르기 전에 `node ~/.claude/plugins/cache/openai-codex/codex/1.0.6/scripts/codex-companion.mjs review --wait --base <작업 전 HEAD> --scope branch > /tmp/codex-review-<지시서번호>.txt 2>&1` 를 직접 실행한다(Claude 토큰 0 · 약 2분 · Bash 시간 제한 5분). 출력은 파일로 받고 결론만 읽어 3줄로 verifier 호출 메시지에 붙인다. 코드 결함은 Codex, 범위 · 기준표 · 게이트는 verifier 가 본다.
  - verifier 는 **Opus 를 유지한다**. 이 저장소에서 Codex 와 verifier 판정을 3건 나란히 비교한 뒤 Sonnet 전환을 대표님께 다시 묻는다(asset_manage 는 3건 비교 뒤 Sonnet 으로 내렸다).
- **외부 도구 실패 · 한도 대응**: 성공 · 실패는 오류 문구가 아니라 **종료 코드와 빈 결과**로 판단한다. 처음 보는 오류 문구는 이 문서가 정한 인수인계 파일에 한 줄 남긴다.
  - Codex 리뷰 실패(종료 코드 ≠ 0 · 결론 없음) → 다시 돌리지 않고 verifier 단독 검수로 간다. verifier 가 Sonnet 으로 내려가 있으면 그 건만 Opus 로 부른다.
  - agy-run 최종 실패(종료 코드 1 = flash 재시도까지 실패) → investigator 에 맡기거나, 파일 1 ~ 2개만 좁게 직접 읽는다. 넓게 직접 읽지 않는다.
  - Codex 출력이나 `/status` 에 한도 80% 이상 · 한도 경고가 보이면 큰 리뷰(파일 10개 이상 · 여러 커밋)는 미루고 verifier 로 검수한다. 작은 리뷰는 계속 Codex 로 한다.

## agy 운용 보강 (2026-11-29 대표님 승인 — 저사용 원인 대책)
- **프롬프트**: 읽을 파일 경로를 적고 「명령 실행 없이 파일 읽기 도구만 사용」「읽기만, 수정·생성 금지」「N줄 이내」를 넣는다. 헤드리스(-p)는 `command` 권한을 승인할 수 없어, 명령이 필요한 질문은 거부되고 빈 응답이 나온다.
- **정찰 호출 기준**: implementer 지시서를 쓰기 전 대상이 파일 3개 이상이거나 처음 보는 영역이면 먼저 부른다. 받은 40줄은 읽고 지시서에는 3줄만 옮긴다(원문을 지시서에 붙이지 않는다).
- **실패 대응**: 「같은 원인이라 재시도 생략」 메시지(권한 거부·인자 오류)가 나오면 프롬프트를 파일 읽기만으로 좁혀 **1회만** 다시 부른다. 그래도 실패하면 investigator/analyst 에 맡기거나 파일 1~2개만 좁게 직접 읽는다. flash 재시도는 래퍼가 알아서 한다.
- **옵션**: `--timeout` 은 `5m` 처럼 단위를 붙인다(숫자만 주면 래퍼가 초로 보정). 모델은 기본(argon-medium)을 쓴다 — xhigh 모델은 5분 타임아웃이 잦았다.
- **기록**: 호출마다 `~/Documents/mac-health/usage/agy_usage.jsonl` 에 자동 기록(성공 · 거부 건수 포함). 파일을 만들어야 하는 시안 작업은 이 규칙 밖이며 지시서에 따로 적는다.
- **시험 기준(11/29~12/6)**: 하루 5회 이상 · 성공 80% 이상. 미달이면 대표님께 원인을 보고한다.

## Codex 구현 지시 (PM_ROLE 3절에서 옮김 — 2026-12-22)

Claude 주간 사용량을 아끼려고 **누가 일하느냐만** 바꾼다 — 승인 · 시간 창 · 장부 · launchd · `.env` 규칙과 워커 권한은 그대로.

| 일 | 맡는 쪽 | 방법 |
|---|---|---|
| 지시서 쓰기 전 정찰(대상 파일 3개 이상 · 처음 보는 곳) · 넓은 읽기 · 외부 문서 조사 | Antigravity | `~/Documents/mac-health/agy-run "<질문>. 파일은 읽기만 하고 수정 · 생성하지 말 것. 40줄 이내."` — 파일:줄 1~2개는 직접 대조한 뒤 믿고, 지시서에는 3줄만 옮긴다 |
| 무엇 · 어디 · 확인 방법이 다 정해진 **코드** 구현 | Codex | `node ~/.claude/plugins/cache/openai-codex/codex/<버전>/scripts/codex-companion.mjs task --background --write --fresh "<REPO_ROOT>. 지시서 <경로> 를 처음부터 끝까지 읽고 그대로 실행하라. 커밋 · push · git add 금지."` → `status <job-id>` · `result <job-id>`. `task --background` 는 끝을 알리지 않으므로 **띄운 같은 턴에** Bash `run_in_background: true` 로 `until node ~/.claude/plugins/cache/openai-codex/codex/<버전>/scripts/codex-companion.mjs status <job-id> \| grep -qE "Phase: (done\|failed\|cancelled)"; do sleep 30; done` 를 건다 — 끝나면 깨어나 검수 → 커밋 → 보고까지 대표님이 묻기 전에 이어 간다(12-04 보강) |
| 지시서 · 검수 판정 · 커밋 · push · 장부 쓰기 · launchd · 데이터 반영 · `.env` | Claude(PM · 기존 워커) | 그대로 — 장부 · launchd 단계가 있는 지시서는 implementer |
| 리뷰 | 구현 안 한 쪽 | implementer 구현 → Codex 리뷰(2절 ⑤) · Codex 구현 → verifier 가 코드 결함까지 본다 |

Codex 에 맡기는 지시서에 넣을 것(asset-manage 첫 건에서 배운 것):
1. 머리에 「작업자: Codex · 이 저장소 규칙은 CLAUDE.md 가 정본 — AGENTS.md 가 옛 사본이면 따르지 않는다 · 커밋 · push 하지 않는다」.
2. Codex 실행 환경은 localhost 가 막혀 그 테스트가 실패로 나온다 — **PM 이 `scripts/run_all_tests.sh` 전건을 직접 다시 돌린다**(공개 레포 규칙 · 시크릿 검사가 걸리는지도 첫 건에서 확인). Codex 는 서브에이전트가 아니라 게이트 훅(`gate_subagent_stop.sh`)이 돌지 않는다.
3. Codex 는 화면 캡처 · 서버 기동을 하지 않는다 — 화면 확인은 PM 이 한다.
4. Codex 가 문서(changelog 등)에 적은 테스트 수치는 PM 실행값으로 고친다.
