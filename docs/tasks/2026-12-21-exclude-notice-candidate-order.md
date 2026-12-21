# [CC-1221-C] 제외 판정 텔레그램 안내 · 자동 후보 점수순

작업자: implementer. 규칙은 CLAUDE.md 가 정본. push 하지 않는다(커밋까지). 버전 v4.35.0.

## 배경
- 대표님 결정(2026-12-21 「예」 2건): (가) 정시 실행이 정상이어도 새 영상이 「제외」로 판정되면 텔레그램으로 알린다. (나) 「자동 후보」 탭을 점수 높은 순으로 보인다.
- (나)의 점수는 **채널 점수**(그 채널을 최근 90일에 저장한 수)를 쓴다. 비교 보고서(12-21)에서 하루 10편 기준 적중이 최종 점수 14/60, 채널만 13/60 으로 거의 같고, 내용 점수는 후보마다 임베딩 호출이 필요하다. 정의는 `scripts/compare_auto_candidates.py` 의 `channel_scores` 와 같다(log 는 순서를 바꾸지 않으므로 저장 수로 정렬한다).

## 범위
- 바꿀 파일: `scripts/judge_run.py` · `scripts/test_judge_run.py` · `lib/auto_candidates.js` · `scripts/test_auto_candidates.js` · `wiki.html` · 문서(README.md 요약표, docs/changelog/2026-12.md, docs/claude_history.md, CLAUDE.md·AGENTS.md 버전 줄, docs/commands.md 테스트 수, 그리고 「정상이면 알림을 보내지 않는다」·「발견일 순」으로 적힌 현행 문서 줄).
- 바꾸면 안 되는 것: 장부 스키마·장부 내용, `server.js`, `wiki_lan_server.js`, plist, `.env`, 상태 파일. 텔레그램을 실제로 보내지 않는다. launchd 를 조작하지 않는다.

## 확인(먼저)
| 확인 | 기대 |
|---|---|
| `git status --porcelain` | 이 지시서 외 없음 |
| `grep -n "LIMIT 3" scripts/judge_run.py` | excludes 조회 1곳 |
| `grep -n "alarm_text(result) if" scripts/judge_run.py` | 2곳 |
| `grep -rn "listCandidates" --include=*.js .` | 정의 · server.js · 테스트뿐 |

## 단계
1. `judge_run.py`
   - excludes 조회 `LIMIT 3` → `LIMIT 10`(한 회차에 3편을 넘으면 빠지지 않게).
   - 함수 하나를 더한다: warn 이면 지금의 `alarm_text(result)`, ok 이면서 `새 exclude: ` 로 시작하는 관찰이 있으면 안내 문구, 아니면 빈 문자열. `main()` 의 두 곳이 이 함수를 쓴다.
   - 안내 문구: 첫 줄 `ℹ️ [제외 판정] 새로 제외된 영상 N편 — 오판이면 알려 주세요`, 이어서 영상마다 `- 제목 · 이유 · 토픽` 과 다음 줄 `https://youtu.be/<video_id>`. ⚠️ 를 쓰지 않는다. 관찰 문자열의 끝 `· 대표님 오판 여부 확인 필요` 는 뺀다.
   - verdict · RESULT_JSON · 6시간 창 · 경고 문구는 그대로.
2. `test_judge_run.py`: `main_with` 로 ① ok + 새 exclude 1편 → 발송 1건, 제목·링크 포함, ⚠️ 없음, 종료 0 ② ok + 6시간보다 오래된 exclude → 발송 0 ③ warn + 새 exclude → 발송 1건(⚠️ 문구 하나에 함께) ④ `--dry-run` + 새 exclude → 발송 0, 미리보기에 문구.
3. `lib/auto_candidates.js` `listCandidates`: `videos` 의 최근 90일(`created_at`) 저장 수를 `nfc(channel)` 로 세어 각 항목에 `recent_saved` 로 넣고, `recent_saved` 내림차순 → `published_at` 내림차순으로 정렬한 **뒤** `limit` 을 적용한다(SQL 의 LIMIT 는 뺀다). `total`·`in_library` 집계는 그대로.
4. `test_auto_candidates.js`: 기존 「발견일 내림차순」 사례를 새 순서에 맞추고, ① 저장이 많은 채널이 더 늦게 발견된 다른 채널보다 위 ② 같은 수면 최근 올라온 것이 위 ③ 90일 전 저장은 세지 않음 ④ limit 이 정렬 뒤에 걸림 사례를 둔다.
5. `wiki.html` 자동 후보 표: 채널 칸 작은 글씨를 `최근 90일 저장 N편`(`recent_saved`)으로 바꾼다. 다른 칸·단추·설명 글은 더하지 않는다.
6. 문서 갱신 뒤 `scripts/run_all_tests.sh` · `python3 scripts/test_readme_changelog.py` → 커밋 1개.

## 기준표
| # | 기준 |
|---|---|
| 1 | 단계 2 의 네 사례 통과, 기존 47항목 그대로 통과 |
| 2 | 단계 4 의 네 사례 통과 |
| 3 | `/opt/homebrew/bin/python3 scripts/judge_run.py --dry-run` 종료 0 · 발송 없음 |
| 4 | 실제 장부를 읽기 전용으로 연 `listCandidates` 결과가 `recent_saved` 내림차순이고 `total` 이 변경 전과 같음 |
| 5 | 회귀 23/23 · test_readme_changelog 9/9 |
| 6 | 범위 밖 파일 변경 없음 · 개인 절대경로·시크릿 없음 |

## 하지 말 것
텔레그램 발송 · 장부 쓰기 · launchd 조작 · 임베딩/Gemini 호출 · push · 옆 코드 정리.

## 롤백
`git revert <커밋>` 뒤 PM 이 `com.irichgreen.server` 재기동.

## PM 이 하는 것(워커 범위 밖)
검수 통과 뒤 push, 분 21~49 에 `com.irichgreen.server` 재기동(`lib/auto_candidates.js` 는 기동 때 읽힌다), 화면 확인.

## 범위 밖
기간을 빨리 바꾸면 늦은 응답이 표를 덮는 경미한 결함 · 내용 점수 반영.
