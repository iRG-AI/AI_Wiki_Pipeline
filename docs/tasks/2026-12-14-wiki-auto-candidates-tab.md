# [CC-1214-B] Wiki 화면 「자동 후보」 탭 (읽기 전용 · 이 맥에서만)

작업자: Codex. 이 저장소 규칙은 CLAUDE.md 가 정본이다. AGENTS.md 가 옛 사본이면 따르지 않는다. 커밋 · push · git add 를 하지 않는다.
선행: CC-1214-A(저장일 칸) 완료 — 같은 `wiki.html` 을 고치므로 A 가 반영된 HEAD 위에서 한다.

## 배경
구독 채널 자동 후보 수집기(v4.24.0~)가 장부 `auto_candidates` 에 후보를 기록만 하고 있다(비교 모드, 12-20 무렵 판정). 대표님은 그 목록을 볼 곳이 없다 — Wiki 화면에 **읽기 전용 탭**으로 보여 준다(2026-12-14 승인).
- 장부를 읽는 API 가 `server.js` 에 아직 없다. 새 API 는 **`server.js`(127.0.0.1 전용)에만** 둔다 — 「제안함」(`/api/proposals`)과 같은 관례.
- 후보 중 이미 장부 `videos` 에 있는 것(= 대표님이 고른 것)을 표시해 비교에 쓴다.

## 범위
- 고칠 파일:
  - `lib/library.js` — `openLibrary(dbPath, opts)` 에 `opts.readOnly` 하나만 추가(`new DatabaseSync(dbPath, { readOnly: true })`). 기본 동작 불변.
  - `lib/auto_candidates.js` — 읽기 함수 `listCandidates(db, { days = 14, limit = 1000 })` 1개 추가·export
  - `server.js` — `GET /api/auto-candidates` 1개
  - `wiki.html` — 「자동 후보」 버튼 · 섹션 · 탭 전환
  - `scripts/test_auto_candidates.js` — 확인 항목 추가
  - 문서: README 요약표 1행 + 본문 Wiki 화면 설명 1줄, `docs/changelog/2026-12.md` 맨 위 1항목(앵커 `<a id="v4-27-0"></a>`), `docs/claude_history.md` 맨 위 1줄, `CLAUDE.md` · `AGENTS.md` 「현재 버전」 줄
- 바꾸면 안 되는 것:
  - **`wiki_lan_server.js`(집 안 공유 서버) — 이 라우트를 넣지 않는다**
  - 장부 쓰기 · 스키마 · 수집기 동작(`run` 등 기존 함수)
  - 기존 제안함 동작 · 목록 · 검색

## 동작 (정확히 이대로)
1. `listCandidates(db, { days, limit })` — 읽기만.
   - `found_at >= 지금 - days일` 인 `auto_candidates` 행. `auto_channels` 를 `channel_id` 로 LEFT JOIN 해 `saved_count`, `videos` 를 `video_id` 로 LEFT JOIN 해 `in_library`(있으면 true) · `saved_date`(`videos.created_at` 의 KST 날짜 `YYYY-MM-DD`).
   - 정렬 `found_at DESC, published_at DESC`, `limit` 행까지.
   - 반환 `{ days, total, in_library, items: [{ video_id, title, channel, saved_count, published_at, duration_sec, found_at, decision, in_library, saved_date }] }` — `total` · `in_library` 는 limit 전 전체 건수. 글자는 NFC.
2. `server.js` `GET /api/auto-candidates?days=N`
   - Host 가 `localhost:PORT` · `127.0.0.1:PORT` 가 아니면 403(`/api/proposals` 블록과 같은 코드 모양).
   - `days` 는 정수 1~60, 그 밖이면 14.
   - 요청마다 `openLibrary(undefined, { readOnly: true })` → `listCandidates` → `finally` 에서 close. 오류면 500 + `{ error: '자동 후보를 읽지 못했습니다.' }`(메시지 원문 · 경로를 응답에 싣지 않는다, 로그에만).
   - `Cache-Control: no-store`.
3. `wiki.html`
   - 상단 버튼 「자동 후보」(`#btnAuto`, `hidden` 으로 시작, `IS_LOCAL` 일 때만 보임 — 제안함 버튼과 같은 관례). 섹션 `<section id="autocand" hidden>`.
   - 탭 값 `S.tab = 'auto'`. `readHash` 는 `IS_LOCAL` 일 때 `tab=proposals|auto` 만 받는다. `applyTab` 이 두 탭을 다 처리하고(CSS `main.tabauto > :not(#autocand)` 숨김 — 제안함 규칙과 같은 모양), 버튼은 누르면 켜고 다시 누르면 목록으로.
   - 처음 탭을 열 때 `/api/auto-candidates` 를 한 번 부른다(탭 안 「새로고침」 버튼으로 다시).
   - 머리: 「최근 N일 후보 T편 · 이미 장부에 있음 M편」 + 기간 고르기(7 · 14 · 30일) + 「장부에 없는 것만」 체크(브라우저 안 필터).
   - 표: 발견일(KST `MM-DD HH:mm`) · 채널(`저장 n편` 작게) · 제목(유튜브 `https://www.youtube.com/watch?v=<id>` 새 탭 링크) · 올라온 날 · 길이(`m:ss` / `h:mm:ss`) · 상태(장부에 있으면 `<span class="st done">장부 YYYY-MM-DD</span>`, 없으면 `-`). 좁은 화면은 기존 표 관례(`hide-sm`).
   - 쓰기 버튼은 없다(읽기 전용). 모든 글자는 `esc()` 를 거친다. 빈 목록 · 오류는 기존 `.card.empty` 모양.
   - 디자인은 기존 CSS 변수 · 클래스만(DS 1.1.23).

## 테스트 `scripts/test_auto_candidates.js`에 추가 (임시 장부 · 네트워크 금지)
- (a) `listCandidates` 가 days 밖 행을 빼고 `found_at` 내림차순 (b) videos 에 있는 후보는 `in_library: true` · `saved_date` 가 KST 날짜(`2026-12-13T16:30:00.000Z` → `2026-12-14`) (c) `saved_count` 조인 (d) `total` · `in_library` 가 limit 전 건수 (e) `openLibrary(path, { readOnly: true })` 로 연 연결에서 INSERT 가 실패한다 (f) `wiki_lan_server.js` 소스에 `auto-candidates` 문자열이 없다.
- `RESULT: n/n 통과` 형식 유지.

## 확인(먼저)
| 확인 | 기대 |
|---|---|
| `git log --oneline -1` | CC-1214-A 커밋(v4.26.0) |
| `grep -n "/api/proposals'" server.js` | Host 검사 블록 위치 |
| `grep -n "function applyTab\|tabprop\|btnProposals" wiki.html` | 탭 전환 위치 |
| `grep -n "function openLibrary" lib/library.js` | 1곳 |

## 기준표
| # | 기준 |
|---|---|
| 1 | `/api/auto-candidates` 가 server.js 에만 있고 Host 검사 · no-store · 읽기 전용 연결 · close |
| 2 | `wiki_lan_server.js` 무변경 · LAN 화면에서 버튼이 안 보인다(`IS_LOCAL`) |
| 3 | 탭: 열기 · 닫기 · 해시 복원 · 기간 · 「장부에 없는 것만」 · 표 칸이 위대로 |
| 4 | `openLibrary` 기본 동작 불변(opts 없으면 예전과 같다) |
| 5 | 테스트 추가분 통과 · `scripts/run_all_tests.sh` 21/21(PM 이 다시 돌린다) |
| 6 | 범위 밖 파일 변경 없음 · 개인 경로 · `.env` 값 없음 · 의존성 추가 없음 |
| 7 | 버전 **v4.27.0** MINOR — README 요약표 1행 + 본문 1줄 + changelog 1항목 + CLAUDE.md · AGENTS.md 현재 버전 줄 |

## 하지 말 것
- 커밋 · push · git add
- 장부 쓰기 · 실제 장부를 테스트에서 열기
- 서버 기동 · 재기동 · launchctl(PM 이 한다)
- 후보를 고르거나 재생목록에 넣는 버튼(다음 단계)

## 적용(PM)
테스트 통과 뒤 분 21~49 에 `launchctl kickstart -k gui/$(id -u)/com.irichgreen.server` → `curl -s localhost:3000/api/auto-candidates | head -c 300` → 화면 확인.

## 롤백
고친 파일 `git checkout` → server 재기동.

## 범위 밖
점수 표시(score 는 지시서 C 에서), 후보 골라 넣기 · 거절 버튼, 집 안 LAN 노출.
