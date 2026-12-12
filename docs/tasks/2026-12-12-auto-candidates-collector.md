# [CC-1212-B] 구독 채널 자동 후보 — 수집기 (비교 모드 · 기록만)

작업자: Codex. 이 저장소 규칙은 CLAUDE.md 가 정본이다. AGENTS.md 가 옛 사본이면 따르지 않는다. 커밋 · push · git add 를 하지 않는다.
선행: CC-1212-A 완료(장부 `user_version` 4, 테이블 `auto_channels` · `auto_candidates` 있음).

## 배경
대표님이 손으로 「AI 영상목록」에 넣던 일을 덜어 주려고, 구독 중이면서 그동안 3편 이상 저장한 채널의 새 영상을 자동 후보로 모은다.
- 이번 단계는 **기록만** 한다. 재생목록 쓰기, videos 쓰기, Gemini 호출은 하지 않는다.
- 2주 동안 「자동이라면 넣었을 영상」과 대표님이 실제로 넣은 영상을 비교한다. 점수 계산은 다음 지시서에서 하고 `score` 는 NULL 로 둔다.

조사 근거(2026-12-12):
- 대표님 저장의 83%는 업로드 3일 안에 일어났다.
- 쇼츠(3분 이하)는 저장분 중 26편뿐이다.
- 채널 RSS `https://www.youtube.com/feeds/videos.xml?channel_id=<ID>` 는 인증 없이 최근 15편을 준다.

## 범위
- 새 파일:
  - `lib/auto_candidates.js` — 수집 모듈
  - `scripts/test_auto_candidates.js` — 오프라인 테스트, 네트워크 금지
  - 테스트용 RSS 고정 파일(테스트 파일 안의 문자열로 둬도 된다)
- 고칠 파일:
  - `scheduler.js` — 후처리 단계에 호출 1곳
  - `lib/youtube_oauth.js` — 구독 목록 읽기 함수가 없을 때만 최소 1개 추가
  - `scripts/run_all_tests.sh` — `JS_TESTS` 에 `test_auto_candidates` 추가
  - README 요약표 1행과 README 본문 파이프라인 그림 1줄
  - `docs/changelog/2026-12.md` 1항목과 `docs/changelog/README.md` 월 표
  - `docs/claude_history.md` 1줄, `CLAUDE.md` 「현재 버전」 줄과 「전체 파이프라인」 그림 1줄
- 바꾸면 안 되는 것:
  - 장부 스키마
  - `videos` · `tips` 쓰기
  - 재생목록 추가 · 대기 큐 코드
  - `lib/video_summary.js` · `lib/resummarize.js` · `lib/classifier.js`
  - `.env`, launchd

## 동작 (정확히 이대로)
1. **하루 1회.** `scheduler.js` 의 파이썬 후처리 묶음(`runKakaoIngest` → `runTipsBot` → `runSheetMirror` …) 바로 앞에서 `await runAutoCandidates()` 를 부른다.
   - 장부 `meta` 키 `auto_candidates_last_day` 가 오늘 KST 날짜(`YYYY-MM-DD`)면 건너뛴다.
   - 끝까지 돌았을 때만 그 키를 오늘로 쓴다.
   - 어떤 오류도 throw 하지 않는다. 로그만 남기고 다음 단계로 간다(`runTipsBot` 과 같은 관례).
2. **채널 지도 갱신 (주 1회).** `meta` 키 `auto_channels_refreshed_at` 이 7일보다 오래됐거나 없을 때 한다.
   - a. 장부 videos 에서 `grade IS NOT 'exclude'` 인 영상을 `channel`(NFC)별로 센다. 3편 이상인 채널마다 대표 video_id 1개를 고른다.
   - b. 대표 video_id 들로 YouTube Data API `videos.list part=snippet` 를 50개씩 부른다. 기존 API 키 방식(`scheduler.js` 의 `ytFetch` 를 인자로 받는다)을 쓰고, `snippet.channelId` 를 얻는다.
   - c. OAuth(`lib/youtube_oauth.js` 의 토큰)로 `subscriptions.list part=snippet mine=true maxResults=50` 를 쪽마다 부른다. 상한은 30쪽이고, `snippet.resourceId.channelId` 집합을 만든다.
   - d. `auto_channels` 를 upsert 한다(channel_id, channel, saved_count, subscribed 0/1, updated_at ISO). 이번에 안 나온 기존 행은 `subscribed=0` 으로 내린다.
   - e. 401 · 403 · `invalid_grant` 가 나오면 즉시 이 모듈을 멈춘다. 기존 지도는 유지하고, 로그에 `⚠️ 자동 후보: 인증 오류로 중단` 을 남긴다. 재시도하지 않는다.
   - f. 쓴 유닛 수를 로그에 남긴다. `youtube_oauth.js` 에 할당량 기록 함수가 있으면 그 관례를 따른다.
3. **새 영상 수집 (매일).** 대상은 `auto_channels` 에서 `subscribed=1 AND saved_count>=3` 인 채널이다.
   - RSS 를 **순차로** 받는다. 채널 사이 1초를 쉬고, 요청 제한 시간은 15초다.
   - 429 · 5xx 는 지수 백오프(2 · 4 · 8초)로 최대 3회 다시 시도한다. 404 · 그 밖의 4xx 는 그 채널만 건너뛴다.
   - **연속 실패 5채널**이면 수집을 멈추고 로그를 남긴다.
   - XML 은 의존성 추가 없이 정규식으로 파싱한다. 항목마다 `yt:videoId`, `title`, `published`, `yt:channelId`, `media:description` 을 뽑는다. XML 엔티티를 디코드하고 NFC 로 맞춘다.
4. **거르기**
   - `published` 가 지금부터 7일 안인 것만 남긴다.
   - videos 에 없고 `auto_candidates` 에 없는 것만 남긴다.
   - 남은 것은 `videos.list part=contentDetails` 를 50개씩 불러 `duration_sec` 를 구한다(ISO8601 → 초). **180초 이하는 버린다.**
5. **기록.** 남은 영상을 `auto_candidates` 에 INSERT OR IGNORE 한다.
   - 값: decision `'recorded'`, found_at 은 지금 ISO, score NULL.
   - 하루 상한은 없다. 비교 모드라 다 기록한다. 상한 10편은 실제 추가 단계에서 쓴다.
6. **로그와 결과.**
   - 로그 한 줄: `🤖 자동 후보: 채널 N · RSS 성공 S/실패 F · 새 영상 M · 기록 K (API 유닛 U)`.
   - 결과 객체를 반환한다: `{ ok, skipped, channels, rss_ok, rss_fail, recorded, units, error }`.
   - `scheduler.js` 는 이 결과를 로그로만 쓴다. 텔레그램 발송은 하지 않는다.
7. 모듈 맨 위에 `MODE = 'record'` 상수를 둔다. 주석: 「다른 값은 아직 없음 — 실제 추가는 다음 지시서」.

## 테스트 `scripts/test_auto_candidates.js` (네트워크 · 실제 장부 금지)
- 임시 sqlite 장부: `lib/library_schema.sql` 로 만든다.
- 가짜 `ytFetch` 와 가짜 RSS fetch 를 주입한다. 아래를 확인한다.
  - (1) RSS 파싱: 엔티티 · NFC 처리
  - (2) 7일 밖 · 이미 videos 에 있음 · 이미 후보 · 180초 이하가 걸러진다
  - (3) 같은 날 두 번째 호출은 skipped
  - (4) 403 이면 즉시 중단하고 기존 지도가 유지된다
  - (5) 연속 실패 5이면 중단
  - (6) 구독 해제 채널은 `subscribed=0`
- 끝에 `RESULT: n/n 통과` 를 출력한다(다른 테스트와 같은 형식).

## 확인(먼저)
| 확인 | 기대 |
|---|---|
| `sqlite3 data/library.db "PRAGMA user_version"` | 4 (아니면 멈춤) |
| `scheduler.js` 에서 `runTipsBot` 정의 · 호출 위치 | 후처리 묶음 확인 |
| `lib/youtube_oauth.js` 의 `getAccessToken` · `ytFetch` | OAuth 호출 방식 확인 |

## 기준표
| # | 기준 |
|---|---|
| 1 | 테스트 6항목 통과, `scripts/run_all_tests.sh` 21/21 (PM 이 다시 돌린다) |
| 2 | videos · tips · 재생목록 쓰기 코드가 새 모듈에 없다 |
| 3 | 401/403 즉시 중단 · 백오프 · 연속 실패 중단이 코드와 테스트로 확인된다 |
| 4 | 하루 1회 판정이 `meta` 로 되고, 실패 시 키를 쓰지 않는다 |
| 5 | 의존성 추가 없음(`package.json` 무변경) |
| 6 | 범위 밖 파일 변경 없음 · 개인 경로 · `.env` 값 없음 |
| 7 | 버전 v4.24.0 MINOR(정시 실행에 단계 추가) — README 요약표 1행 + 본문 그림 · changelog 1항목 |

## 하지 말 것
- 커밋 · push · git add
- 실제 장부나 YouTube API 를 테스트에서 부르기
- 재생목록 쓰기
- Gemini 호출
- `.env` 편집

## 롤백
새 파일을 삭제하고 고친 파일을 `git checkout` 한다. 장부의 `auto_*` 행은 `DELETE FROM auto_candidates; DELETE FROM auto_channels;` 로 지운다(PM 판단).

## 범위 밖
점수 계산과 2주 정밀도 · 재현율 보고(CC-다음), 실제 장부 직행과 하루 10편 상한, 되돌리기 스크립트.
