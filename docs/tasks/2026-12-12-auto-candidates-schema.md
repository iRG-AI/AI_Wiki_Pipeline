# [CC-1212-A] 구독 채널 자동 후보 — 장부 스키마 v4 (테이블 2개 추가)

작업자: implementer · 커밋까지(push 는 PM)

## 배경
대표님은 지금 AI 영상을 손으로 「AI 영상목록」에 넣습니다. 이번 일은 구독 중이고 그동안 많이 저장한 채널의 새 영상을 자동 후보로 모으는 기능을 만드는 것입니다. 2026-12-12 대표님이 다음을 승인했습니다.
- 자동 후보는 재생목록을 거치지 않고 장부로 바로 들어갑니다.
- 처음 2주는 기록만 하는 비교 모드로 돌립니다.
- 하루 상한은 10편입니다.

이 지시서는 1단계로, 후보와 채널 지도를 담을 테이블 2개를 장부에 추가합니다. 수집 코드는 다음 지시서(CC-1212-B)에서 만듭니다.

## 범위
- 바꿀 파일:
  - `lib/library_schema.sql`: 테이블 2개 추가, `user_version` 3 → 4
  - `lib/library_db.py`: `SCHEMA_VERSION = 4`
  - `scripts/migrate_library.py`: `NEW_TABLES` 에 2개 추가
  - 이 변경 때문에 깨지는 테스트가 있으면 그 테스트(기대 버전 숫자만)
  - README 요약표 1행, `docs/changelog/2026-12.md` 1항목과 `docs/changelog/README.md` 월 표, `docs/claude_history.md` 이력 1줄, `CLAUDE.md` 「현재 버전」 줄
- 바꾸면 안 되는 것: `videos` · `tips` · `meta` 테이블 정의, `scheduler.js`, `sheet_mirror.py`, `sync_obsidian.py`
- 장부 쓰기: `scripts/migrate_library.py --apply` 1회(이 지시서가 승인 범위)

추가할 테이블(정확히 이 정의로):
```sql
-- v4.23 (2026-12): 구독 채널 자동 후보 — 채널 지도(주 1회 갱신)
CREATE TABLE IF NOT EXISTS auto_channels (
  channel_id   TEXT PRIMARY KEY,
  channel      TEXT NOT NULL,
  saved_count  INTEGER NOT NULL DEFAULT 0,
  subscribed   INTEGER NOT NULL DEFAULT 0,
  updated_at   TEXT NOT NULL
);
-- 자동 후보(비교 모드 기록 겸) — videos 와 video_id 로 잇는다
CREATE TABLE IF NOT EXISTS auto_candidates (
  video_id      TEXT PRIMARY KEY,
  channel_id    TEXT NOT NULL,
  channel       TEXT,
  title         TEXT,
  description   TEXT,
  published_at  TEXT,
  duration_sec  INTEGER,
  found_at      TEXT NOT NULL,
  score         REAL,
  decision      TEXT NOT NULL DEFAULT 'recorded',
  decided_at    TEXT,
  note          TEXT
);
```

## 확인(먼저)
| 확인 | 기대 |
|---|---|
| `git status --porcelain` | 비어 있음 |
| `sqlite3 data/library.db "PRAGMA user_version"` | 3 |
| `grep -rn "SCHEMA_VERSION\|user_version" lib scripts *.js *.py` | 숫자 3 이 박힌 곳 목록 — 위 범위 밖이면 멈추고 보고 |
| `pgrep -f "scheduler.js\|wiki_ingest.py\|sync_obsidian.py"` | 없음 |

## 단계
1. 스키마 · 버전 · `NEW_TABLES` 를 고친다. Node 쪽은 `lib/library.js` 가 sql 파일에서 버전을 읽으므로 손대지 않는다.
2. 사본으로 시험한다: `cp data/library.db /tmp/lib-copy.db` 뒤, 사본을 대상으로 `migrate_library.py` 를 dry-run 하고 이어서 apply 한다. 사본 지정 방법은 스크립트 인자를 읽고 따른다. 없으면 환경변수나 인자를 새로 만들지 말고 멈춰 보고한다.
   - 기대: 새 테이블 2개, `user_version` 4, videos · tips 건수 변화 없음.
3. 실제 장부에 적용한다. **매시 분 21~49 사이, 정시 실행(00 · 06 · 12 · 18시 −10/+20분) 밖에서만** 한다.
   - 순서: `sqlite3 data/library.db ".backup data/library.db.bak.manual-20261212-schema4"` → `migrate_library.py --apply` → `PRAGMA integrity_check` = ok → `scripts/verify_library.py` ok.
   - **1·2단계의 코드 변경과 3단계 적용 사이를 길게 두지 않는다.** 코드만 4가 되고 장부가 3인 채로 정시 실행이 오면 실행이 멈춘다(fail-closed). 1단계 편집은 3단계 바로 앞 같은 창에서 한다.
4. `sync_obsidian.py --dry-run` 과 `sheet_mirror.py --dry-run` 결과에서 변경 0을 확인한다(새 테이블은 무시돼야 한다).
5. `scripts/run_all_tests.sh` 가 20/20 이어야 한다.
6. 문서를 맞추고 커밋한다. 버전은 v4.23.0 MINOR(장부 저장소 확장, 동작 무변경)이고 커밋 메시지 머리는 `[CC-1212-A] v4.23.0 …`.

## 기준표
| # | 기준 |
|---|---|
| 1 | 장부 `user_version` = 4, `auto_channels` · `auto_candidates` 가 있고 0건 |
| 2 | videos · tips 건수가 적용 전과 같다(숫자를 보고서에 적는다) |
| 3 | 백업 파일 `data/library.db.bak.manual-20261212-schema4` 가 있다 |
| 4 | integrity ok · verify_library ok · sync/sheet dry-run 변경 0 |
| 5 | 회귀 20/20 |
| 6 | 범위 밖 파일 변경 없음 · README 1행 + changelog 1항목 · 개인 경로 없음 |

## 하지 말 것
- push
- 다른 테이블 정의 변경
- 장부를 지우거나 새로 만들기
- 정시 실행 창 안에서 3단계 하기

## 롤백
`cp data/library.db.bak.manual-20261212-schema4 data/library.db` 뒤 코드 변경을 `git checkout`.

## 범위 밖
수집 코드, 점수 계산, 정시 실행 연결은 CC-1212-B 이후에 한다.
