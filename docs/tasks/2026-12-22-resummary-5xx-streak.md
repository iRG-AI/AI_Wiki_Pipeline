# [CC-1222-B] v4.36.0 — 재요약: 5xx 는 그 영상만 넘기고 3편 연속이면 중단 · 401 즉시 중단

> 작업자: Codex · 이 저장소 규칙은 `CLAUDE.md` 가 정본(`AGENTS.md` 가 옛 사본이면 따르지 않는다) · **git add · 커밋 · push 하지 않는다**(PM 이 한다).
> 승인: 2026-12-22 대표님 「예」(아래 1~3). 기준 HEAD `036f9b0`.

## 1. 배경
- v4.11 부터 재요약은 5xx 한 번이면 그 실행을 끝낸다. 10-16~12-22 재요약 258회차 중 162회(63%)가 이렇게 멈췄다. 후보가 최신 업로드순이라 실패한 영상이 다음 실행 맨 앞에 다시 와서 또 막는다.
- 재요약 503 응답은 지금 중앙값 19초 · 90% 가 59초 이내다(v4.11 때는 1~2분).
- 재요약에서 401 은 「그 영상 실패」로 분류돼 다음 영상으로 계속 간다(발생 0건이지만 보안 원칙 1 위반).

## 2. 설계 (바꾸지 말 것)
| 항목 | 결정 |
|---|---|
| 5xx | 그 영상만 넘기고 다음 후보로. 성공 없이 **3편**(`MAX_5XX_STREAK`)째면 그 실행 재요약 중단(`stopped` = 그 사유) |
| 대기 | 1편째 뒤 6초, 2편째 뒤 12초(`3000 * 2 ** streak`), 3편째는 대기 없이 중단 |
| 연속 수 초기화 | **성공했을 때만** 0. 건너뜀·형식 실패·403 은 연속 수를 바꾸지 않는다 |
| `resummary_5xx` 표시 | 연속 구간의 **첫 영상에만** +1 (과부하 때 영구 건너뜀이 3배로 늘지 않게). 3회면 건너뜀은 그대로 |
| 영상 1편 안 재시도 | `RESUMMARY_MAX_5XX`(기본 1) 그대로 |
| 401 | `classify` 가 `stop` — 그 실행 재요약 즉시 중단, 영상에 표시 안 함 |
| 403 | 지금 그대로(그 영상만 실패 1회, 연속 2회면 중단). 규칙 문서에 예외로 적는다 |
| 무변경 | `lib/video_summary.js` · `scheduler.js`(신규 영상 경로) · 429 · 네트워크 오류 · 분량/편수 상한 · 장부 스키마 · `.env` |

## 3. 바꿀 파일 (이 밖은 바꾸지 않는다)
`lib/resummarize.js` · `lib/library.js`(주석 1줄만) · `scripts/test_resummarize.js` · `.claude/rules/architecture.md` · `.claude/rules/constraints.md` · `CLAUDE.md` · `AGENTS.md` · `README.md` · `docs/changelog/2026-12.md` · `docs/claude_history.md` · `docs/commands.md`(62행 테스트 설명 — 검수 뒤 PM 추가)

## 4. 확인 (먼저)
| 명령 | 기대 |
|---|---|
| `git rev-parse --short HEAD` | `036f9b0` |
| `git status --porcelain` | 이 지시서 1줄만(`??`) |
| `node scripts/test_resummarize.js` | 전부 PASS |
| 실행 중인 작업 없음(`pgrep`) | **PM 이 띄우기 직전에 확인한다** — Codex 는 샌드박스라 볼 수 없으니 건너뛴다 |

다르면 멈추고 보고한다.

## 5. 단계
### 5-1. `lib/resummarize.js`
1. `DEFAULTS` 아래에 `const MAX_5XX_STREAK = 3;   // (v4.36) 성공 없이 5xx 가 이만큼 이어지면 그 실행 중단`.
2. `classify`: `code === 0 || code === 401 || code === 429 || code >= 500 ? 'stop' : 'fail'`.
3. 후보 루프 앞에 `let streak5xx = 0;`, 성공 분기(`if (r && r.ok) {`) 첫 줄에 `streak5xx = 0;`.
4. 마지막 `else` 를 아래로:
```js
    } else {
      if (/^video_http_5\d\d$/.test(reason)) {
        if (++streak5xx === 1) library.markResummary(db, c.record_id, { server: reason });   // 연속 구간의 첫 영상만
        if (streak5xx < MAX_5XX_STREAK) { await sleep(3000 * 2 ** streak5xx); continue; }
      }
      res.stopped = reason;
      break;
    }
```
5. `module.exports` 에 `MAX_5XX_STREAK`. 머리 주석의 5xx·중단 설명(「429·5xx 소진…」·「(v4.11) 5xx 는…」)과 `classify` 위 주석을 새 동작에 맞춘다.
### 5-2. `lib/library.js`
`markResummary` 위 주석의 「5xx 로 멈춘 횟수」를 새 뜻(연속 5xx 구간의 첫 영상이었던 횟수)으로. 코드는 안 바꾼다.
### 5-3. `scripts/test_resummarize.js`
- `harness` 가 `sleep` 인자를 `h.sleeps` 에 모으게 한다. 머리 주석 4)·7) 을 맞춘다.
- 「중단: …」 사례: 목록에서 `video_http_503` 을 빼고 `video_http_401` 을 넣는다. 5xx 표시는 모두 없음(undefined). `classify('video_http_401') === 'stop'` 추가.
- 「(v4.11) 5xx: …」 사례: 실행마다 503 3건 → 요약 시도 3편(NEW·MID·BADQ) · `stopped` = `video_http_503` · `resummary_5xx` 는 r-new 만 1→2→3, r-mid·r-bad 는 없음 · 3회째 건너뜀 · `updated_at`·요약 그대로. 뒤의 다음 후보 확인은 유지.
- 새 사례 추가: ① 503 뒤 성공이면 계속(`stopped` 빈 값, 503 영상만 표시 1) ② 503·성공·503·503(후보 4편)이면 중단 안 함, 표시는 1번째와 3번째 영상 ③ 503 3연속의 대기가 정확히 `[6000, 12000]` ④ 503·403·503·503 → 403 은 연속 수를 바꾸지 않아 4편째에서 중단.
### 5-4. 문서
- `architecture.md` 「실패하면 설명란 요약으로 대체하지 않는다」 항목: 5xx·401 새 동작을 적고 옛 「5xx 면 그 실행 중단」을 고친다. v4.11 의 이유(8회면 약 13분)와 「신규 쪽 상한을 줄이지 말 것」은 남긴다.
- `constraints.md` 「Gemini 분류 경로」 절의 401/403 줄 아래 한 줄: `- (v4.36) 예외: **영상 입력 403 은 영상 단위 거부**(일부공개·회원 전용 등)라 그 영상만 실패로 두고 계속하되, 연속 2회면 그 실행의 영상 입력을 끈다(\`lib/video_summary.js\` \`MAX_403_IN_A_ROW\`). 재요약의 401 은 즉시 중단한다. 다른 API 의 403 에 이 예외를 넓히지 말 것.`
- `CLAUDE.md`·`AGENTS.md`: 「401/403 은 즉시 중단(재시도 아님).」 → 「401/403 은 즉시 중단(재시도 아님, 영상 403 예외=constraints).」. `CLAUDE.md` 는 8,192바이트 상한 — 다른 문장을 더하지 않는다.
- `README.md`: 2a 행(「5xx·분량 상한이면 그 실행 재요약 중단」)과 `RESUMMARY_MAX_5XX` 행(횟수에 이르면 그 영상을 넘기고, 3편 연속이면 중단)을 새 동작으로.
- 버전 **v4.36.0 · 2026-12-25**(커밋일): README·CLAUDE.md·AGENTS.md 「현재 버전」, README 요약표 맨 위 1행(「🔁 재요약 5xx 는 그 영상만 넘기기 (CC-1222-B)」), changelog 맨 위 1항목(앵커 `v4-36-0`), claude_history 맨 위 1줄. 형식은 바로 아래 v4.35.3 항목을 따른다. 테스트 수치는 실제 실행값만 적는다.

## 6. 기준표
| # | 기준 | 확인 |
|---|---|---|
| 1 | 2절 표의 동작이 코드와 테스트에 그대로 있다 | `git diff lib/resummarize.js scripts/test_resummarize.js` |
| 2 | 새 테스트가 옛 코드에서 실패하고 새 코드에서 통과한다 | `lib/resummarize.js` 를 HEAD 판으로 둔 임시 사본에서 실행 |
| 3 | `node scripts/test_resummarize.js` 전부 PASS | 출력 |
| 4 | 회귀 23종 통과 · `test_readme_changelog` 통과 · CLAUDE.md ≤ 8,192바이트 | `scripts/run_all_tests.sh` · `/opt/homebrew/bin/python3 scripts/test_readme_changelog.py` · `wc -c` |
| 5 | 3절 목록과 이 지시서 밖 변경 0 | `git status --porcelain` |
| 6 | 문서가 새 동작과 맞고, 옛 「5xx 한 번이면 중단」 설명이 현행 문서에 안 남았다(changelog·옛 지시서 제외) | grep |

Codex 환경에서는 localhost 를 쓰는 테스트가 실패할 수 있다 — 고치려 하지 말고 이름만 보고한다. PM 이 전건을 다시 돌린다.

## 7. 하지 말 것
장부·Vault 쓰기, 실제 Gemini/YouTube 호출, launchd·`.env`·상태 파일 변경, 범위 밖 정리, 커밋.

## 8. 롤백
`git revert <커밋>`. 스키마·데몬 변경이 없어 다음 정시 실행부터 옛 동작으로 돌아간다.

## 9. 범위 밖
이미 `5xx:` 로 건너뜀이 된 21편 되살리기(장부 쓰기 — 1주 관찰 뒤 별도 승인) · 신규 영상 경로의 401 처리.
