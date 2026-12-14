# [CC-1214-A] Wiki 목록에 「저장일」 칸 · 저장일 정렬

작업자: Codex. 이 저장소 규칙은 CLAUDE.md 가 정본이다. AGENTS.md 가 옛 사본이면 따르지 않는다. 커밋 · push · git add 를 하지 않는다.

## 배경
대표님이 Wiki 목록(`localhost:3000/wiki` · 집 안 `:3100/wiki`)에서 **장부에 저장한 날**을 보고 그 순서로 정렬하길 원한다(2026-12-14 승인). 지금 목록의 날짜는 유튜브에 「올라온 날」(`upload_date`)뿐이다.
- 저장일 원본은 장부 `videos.created_at` · `tips.created_at`(ISO 8601 UTC, 예 `2026-10-11T08:15:00.000Z`).
- 노트 프론트매터에는 저장일이 없다. **노트(Vault)는 건드리지 않고** 검색 인덱스 빌드 때 장부에서 직접 읽어 붙인다(노트 2천여 개 다시 쓰기를 피한다).
- 노트 프론트매터 `notion_id` = 장부 `record_id` (인덱스의 `id`).

## 범위
- 고칠 파일:
  - `build_search_index.py` — 장부 읽기 함수 1개 + `collect_notes` 에 `saved_date` 필드
  - `lib/wiki_search.js` — `LIST_FIELDS` 에 `'saved_date'` 추가(218줄 근처)
  - `wiki.html` — 표 칸 · 정렬 · 상세 · 카드 메타 · 엑셀 내보내기 칸
  - `scripts/test_build_wiki_index.py` · `scripts/test_wiki_search.js` — 확인 항목 추가
  - 문서: README 요약표 1행, `docs/changelog/2026-12.md` 맨 위 1항목(앵커 `<a id="v4-26-0"></a>`), `docs/changelog/README.md` 월 표(해당 시), `docs/claude_history.md` 맨 위 1줄, `CLAUDE.md` · `AGENTS.md` 「현재 버전」 줄
- 바꾸면 안 되는 것:
  - 장부(쓰기 금지 — 읽기 전용 연결만) · 장부 스키마
  - Vault 노트 · `sync_obsidian.py`
  - 임베딩 텍스트 · `hash` 계산(저장일은 hash 에 넣지 않는다 — 재임베딩 0)
  - `server.js` · `wiki_lan_server.js` (둘 다 같은 `listPayload` · `wiki.html` 을 쓰므로 고칠 필요 없음)
  - 기본 정렬(지금 기본값 그대로 둔다)

## 동작 (정확히 이대로)
1. `build_search_index.py` 에 `load_saved_dates(db_path=None)` 를 둔다.
   - `lib/library_db.py` 의 `open_existing(path, readonly=True)` 로 연다(같은 관례).
   - `SELECT record_id, created_at FROM videos` 와 `... FROM tips` 를 읽어 `{record_id: 'YYYY-MM-DD'}` 를 만든다. 날짜는 **KST(UTC+9) 기준** 날짜다(UTC 문자열을 그냥 10자 자르면 KST 00~09시 저장분이 하루 앞당겨진다).
   - 장부를 못 열면(파일 없음 · 버전 불일치 · 그 밖 예외) 경고 1줄을 출력하고 `{}` 를 돌려준다 — 저장일만 비고 인덱스 빌드는 계속한다(검색이 멈추면 안 된다). 장부를 만들거나 쓰지 않는다.
2. `collect_notes(saved_dates=None)` — 인자가 `None` 이면 `{}` 로 본다. 노트마다 `'saved_date': saved_dates.get(nid, '')` 를 넣는다. 인덱스를 만드는 진입점(main)만 `load_saved_dates()` 결과를 넘긴다. 테스트는 dict 를 직접 넘긴다(실제 장부 금지).
3. `lib/wiki_search.js` `LIST_FIELDS` 에 `'saved_date'` 추가(빈 값은 기존 규칙대로 응답에서 빠진다).
4. `wiki.html`
   - `prep()` 에 `n._saved = n.saved_date || ''`.
   - 정렬: `SORTS` 에 `['saved', '저장일 최신순', 'desc']`, `SORT_NAME.saved = '저장일'`, `sorter()` 에 `case 'saved'` — 저장일 비교, 같으면 `_date` 내림차순. 빈 저장일은 방향과 상관없이 맨 뒤.
   - 표: 「올라온 날」 칸 다음에 「저장일」 칸(`th('saved', '저장일', 'r')` — 머리글 클릭 정렬은 기존 `th` 관례). `<colgroup>` 에 `col-saved` 추가하고 폭 CSS 는 `col-date` 와 같게. `detailHtml` 의 `colspan` 을 1 늘린다(5/6 → 6/7).
   - 좁은 화면 `.mmeta` · 상세 메타 · 카드 메타에 `저장 YYYY-MM-DD` 를 붙인다(값 있을 때만).
   - 엑셀 내보내기 「목록」 시트에 「저장일」 열(「올라온 날」 다음).
   - 해시(URL) 상태 저장 · 복원이 정렬 값을 화이트리스트로 검사한다면 `saved` 를 넣는다.
5. 디자인: 기존 CSS 변수만 쓴다(DS 1.1.23). 새 색 · 글꼴 금지.

## 테스트
- `scripts/test_build_wiki_index.py`: (a) `collect_notes({...})` 에 준 id 의 `saved_date` 가 들어가고 없는 id 는 `''` (b) 저장일을 넣어도 `hash` 가 그대로 (c) `load_saved_dates` 가 임시 장부(`lib/library_schema.sql` 로 만든 사본, 행 2개 — `2026-12-13T16:30:00.000Z` → `2026-12-14`, `2026-12-14T02:00:00.000Z` → `2026-12-14`)에서 KST 날짜를 돌려준다 (d) 없는 경로면 `{}` 이고 파일을 만들지 않는다.
- `scripts/test_wiki_search.js`: `listPayload` 응답에 `saved_date` 가 실린다(임시 인덱스에 값 1개 넣어서).
- `wiki.html` 은 Codex 가 화면 확인을 하지 않는다 — PM 이 한다.

## 확인(먼저)
| 확인 | 기대 |
|---|---|
| `grep -n "LIST_FIELDS" lib/wiki_search.js` | 218줄 근처 화이트리스트 1곳 |
| `grep -n "def collect_notes\|collect_notes(" build_search_index.py` | 정의 1곳 + 호출 위치 확인 |
| `grep -n "open_existing" lib/library_db.py` | `readonly` 인자 있음 |
| `grep -n "SORTS\|function sorter\|col-date" wiki.html` | 정렬 정의 · 칸 폭 위치 |

## 기준표
| # | 기준 |
|---|---|
| 1 | 인덱스 노트마다 `saved_date`(KST `YYYY-MM-DD` 또는 `''`), hash 불변 |
| 2 | 장부는 읽기 전용으로만 열고, 못 열면 빌드가 계속된다 |
| 3 | 목록 API 에 `saved_date` 가 실린다 |
| 4 | 화면: 「저장일」 칸 · 「저장일 최신순」 정렬 · 머리글 클릭 정렬 · 빈 값 맨 뒤 · 엑셀 열 |
| 5 | 테스트 추가분 통과 · `scripts/run_all_tests.sh` 21/21(PM 이 다시 돌린다) |
| 6 | 범위 밖 파일 변경 없음 · 개인 경로 · `.env` 값 없음 · 의존성 추가 없음 |
| 7 | 버전 **v4.26.0** MINOR — README 요약표 1행 + changelog 1항목 + CLAUDE.md · AGENTS.md 현재 버전 줄 |

## 하지 말 것
- 커밋 · push · git add
- 장부 쓰기 · Vault 노트 수정 · 실제 장부를 테스트에서 열기
- 임베딩 API 호출 · `build_search_index.py` 실제 실행(PM 이 한다)
- 기본 정렬 변경

## 적용(PM)
테스트 통과 뒤 `/opt/homebrew/bin/python3 build_search_index.py` 한 번(바뀐 hash 0 → 임베딩 호출 0 확인) → 두 서버는 인덱스 `built` 가 바뀌면 목록을 다시 읽으므로 재기동 불필요 → 화면 확인.

## 롤백
고친 파일 `git checkout` → `build_search_index.py` 다시 실행.

## 범위 밖
노트 프론트매터에 저장일 쓰기, 「저장일」 기간 필터, 기본 정렬 변경, 자동 후보 탭(CC-1214-B).
