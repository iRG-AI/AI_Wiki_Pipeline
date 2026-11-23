# [CC-1123-A] 등급 되돌림 1건 — `wpKEY8OOfOI` exclude → keep (장부 값만) · v4.22.6

- 작성: 2026-11-23 12:4x · pm-wiki
- 실행: `implementer`(Sonnet · medium) → 검수 `verifier`
- 승인 범위: 장부 `data/library.db` 의 `videos` 1행 조건부 UPDATE(쓰기 전 백업) · 이 지시서 + README 요약표 1행 + `docs/changelog/2026-11.md` 1항목 커밋 1건. push 는 PM 이 검수 뒤 한다.
- 코드·스키마·`.env`·launchd·Vault·시트 무변경 — 노트·시트·검색 인덱스는 다음 정시 실행이 `updated_at` 을 보고 맞춘다.
- 방식은 `[CC-1104-C]`(`docs/tasks/2026-11-04-grade-revert-mW5k5CbO4sA.md`)와 같고 방향만 반대(`[CC-1101-B]` 와 같은 방향)다.

## 배경

- 11-23 00:01 실행(2.5 Flash 영상 요약)에서 `wpKEY8OOfOI` 「클로드 코드 잘하는 사람은 뭐가 다를까? 바이크 코딩 실전 워크플로우 공개」가 `promo_main AND promo_subject` 로 exclude 됐다(`promo_share` 0.08).
- 신호 reason 스스로 「영상 내용의 대부분이 AI 프로그램 개발 방법론 정보성 콘텐츠」라고 적었다 — 끝에 제작자 외주 서비스를 알린 것뿐이다(v4.12 가 막으려던 오판 유형).
- 대표님 결정 11-23 12:3x: keep 으로 되돌린다. 규칙(v4.12)은 그대로 둔다.

## 범위

- 바꿀 것: `data/library.db` `videos` 의 위 1행(`grade`·`quality`·`updated_at`) · 이 지시서 · README 「🕒 요약 이력」 맨 위 1행 · `docs/changelog/2026-11.md` 맨 위 1항목(규칙 `docs/changelog/README.md`)
- 바꾸면 안 되는 것: 코드 · CLAUDE.md·AGENTS.md · 다른 장부 행 · `topics` · `wiki_extract` · Vault 파일 · 시트 · `sync_obsidian.py`·`sheet_mirror.py` 는 `--dry-run` 으로만

## 확인(먼저) — 하나라도 다르면 멈추고 보고

PM 이 11-23 12:36 에 실제 장부에서 본 값이다.

| # | 명령 | 기대값 |
|---|---|---|
| 0-1 | `git log --oneline -1` | `5929085 [XP-MAC-1115-01] …` |
| 0-2 | `git status --porcelain -uall` | `?? docs/tasks/2026-11-23-grade-revert-wpKEY8OOfOI.md` 한 줄 |
| 0-3 | `sqlite3 "file:data/library.db?mode=ro" "select video_id, grade, summary_src, updated_at, json_extract(quality,'\$.manual_grade') is null, json_extract(quality,'\$.why') from videos where video_id='wpKEY8OOfOI'"` | `wpKEY8OOfOI\|exclude\|video\|2026-11-22T15:01:59.139Z\|1\|["promo_main"]` |
| 0-4 | `sqlite3 "file:data/library.db?mode=ro" "select count(*) from videos"` | `3440` (정시 실행이 끼면 늘 수 있다 — 값을 적어 보고하고 그 값을 기준으로) |
| 0-5 | `/opt/homebrew/bin/python3 sheet_mirror.py --dry-run \| tail -1` | `videos_sent: 0` · `tips_sent: 0` (다르면 숫자를 적어 보고하고 아래 기대값에 더한다) |
| 0-6 | `/opt/homebrew/bin/python3 sync_obsidian.py --dry-run \| grep RESULT_JSON` | `refreshed: 0` · `refresh_skipped: 0` · `tips_added: 0` (다르면 0-5 와 같이) |
| 0-7 | `ls data/library.db.bak.manual-20261123` | 없음 |

## 단계

### 1. 시간 창·실행 중 확인

조건(둘 다): 분이 21~49 · `pgrep -f "scheduler.js|wiki_ingest.py|sync_obsidian.py"` 출력 없음. 아니면 멈추고 보고(PM 이 기다렸다가 이어 붙인다 — 워커는 foreground sleep 이 막힌다). 17:25~17:50 은 wiki-ingest 창이다.

### 2. 백업 (온라인 백업 API — `cp` 금지)

```bash
sqlite3 data/library.db ".backup data/library.db.bak.manual-20261123"
sqlite3 "file:data/library.db.bak.manual-20261123?mode=ro" "pragma integrity_check; select count(*) from videos"
```
→ `ok` · 0-4 값과 같음. 파일이 이미 있으면 덮지 말고 `…-20261123b` 로.

### 3. 조건부 UPDATE

```bash
sqlite3 data/library.db "
UPDATE videos SET grade='keep',
  quality=json_set(quality,'\$.manual_grade','keep: 대부분 클로드 코드 개발 방법론 정보, 끝에 외주 서비스 소개 (promo_share 0.08 · promo_subject 오판, 대표님 결정 11-23)'),
  updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
WHERE video_id='wpKEY8OOfOI' AND grade='exclude' AND summary_src='video';
SELECT changes();"
```
→ `1`. `0` 이면 멈추고 보고. `quality` 의 다른 키는 그대로 남아야 한다.

### 4. 사후 확인 (전부 읽기만)

| # | 명령 | 기대값 |
|---|---|---|
| 4-1 | `sqlite3 "file:data/library.db?mode=ro" "select grade, summary_src, updated_at, json_extract(quality,'\$.manual_grade') from videos where video_id='wpKEY8OOfOI'"` | `keep` · `video` · `updated_at` 이 지금 시각(UTC) · manual_grade 위 문구 |
| 4-2 | `sqlite3 "file:data/library.db?mode=ro" "pragma integrity_check"` | `ok` |
| 4-3 | `sqlite3 "file:data/library.db?mode=ro" "select count(*) from videos"` | 백업 행 수와 같음 |
| 4-4 | `sqlite3 "file:data/library.db?mode=ro" "select (json_type(quality,'\$.promo_main') is null) + (json_type(quality,'\$.ai_related') is null) + (json_type(quality,'\$.model') is null) from videos where video_id='wpKEY8OOfOI'"` | `0` (신호 보존) |
| 4-5 | 백업과 현재의 `quality` 키 비교: `for d in data/library.db.bak.manual-20261123 data/library.db; do sqlite3 "file:$d?mode=ro" "select group_concat(key) from (select key from json_each((select quality from videos where video_id='wpKEY8OOfOI')) order by key)"; done` | 두 줄 차이는 `manual_grade` 하나 |
| 4-6 | `/opt/homebrew/bin/python3 scripts/verify_library.py \| grep RESULT_JSON` | `ok: true` · `vault_missing 0` · `tips_missing 0` |
| 4-7 | `/opt/homebrew/bin/python3 sync_obsidian.py --dry-run \| grep RESULT_JSON` | `refreshed: 1` (0-6 값 + 1) · `refresh_skipped: 0` |
| 4-8 | `/opt/homebrew/bin/python3 sheet_mirror.py --dry-run \| tail -1` | `videos_sent: 1` (0-5 값 + 1) · `tips_sent` 는 0-5 그대로 |

### 5. 버전 기록 (v4.22.6 · PATCH)

- README 「🕒 요약 이력」 맨 위에 1행: `| **[v4.22.6](docs/changelog/2026-11.md#v4-22-6)** | 2026-11-23 | **등급 되돌림 1건 wpKEY8OOfOI exclude → keep (장부 값만)** |`
- `docs/changelog/2026-11.md` 맨 위에 앵커 `<a id="v4-22-6"></a>` + 항목(배경 2줄 · 바뀐 것 = 장부 1행 · 코드 무변경). 형식은 바로 아래 v4.22.5 항목을 따른다.
- `CLAUDE.md` 의 「현재 버전」 줄은 바꾸지 않는다(범위 밖 — PM 이 따로).
- `/opt/homebrew/bin/python3 scripts/test_readme_changelog.py` → 전부 통과.

### 6. 커밋

```bash
git add docs/tasks/2026-11-23-grade-revert-wpKEY8OOfOI.md README.md docs/changelog/2026-11.md
git commit -m "[CC-1123-A] v4.22.6 등급 되돌림 1건 wpKEY8OOfOI exclude → keep (장부 값만, 코드 무변경 · test_readme_changelog N/N)"
```
이 세 파일만 add 한다. `data/` 가 보이면 멈추고 보고.

## 기준표

| # | 기준 |
|---|---|
| 1 | 0-1~0-7 기대값 일치(또는 다른 값을 보고하고 기대값을 그만큼 옮김) |
| 2 | 장부 쓰기가 분 21~49 · 파이프라인 실행 없음에서 이루어짐(시각 보고) |
| 3 | 백업 `data/library.db.bak.manual-20261123` 존재 · integrity ok · 행 수 같음 |
| 4 | UPDATE `changes()` = 1 |
| 5 | 4-1~4-8 기대값 일치 |
| 6 | 이 행 밖의 장부 변경 없음(행 수 같음 · 0-5/4-8 영상 차이 = 1) |
| 7 | README 1행 + changelog 1항목(앵커) · `test_readme_changelog.py` 통과 |
| 8 | 커밋 1건, 변경 파일은 위 세 개 · `data/` 미포함 · push 안 함 |
| 9 | `sync_obsidian.py`·`sheet_mirror.py` 는 `--dry-run` 으로만 실행 |

## 하지 말 것

- 이 `video_id` 밖의 행 수정, `topics`·`wiki_extract` 수정, 등급 규칙 코드·프롬프트 수정
- `cp` 로 장부 백업, 장부 새로 만들기·삭제
- `sync_obsidian.py`·`sheet_mirror.py` 를 dry-run 없이 실행, 시트 `--full`
- `git push`

## 롤백

```bash
# 시간 창 밖·파이프라인 실행 없음에서
sqlite3 data/library.db "UPDATE videos SET grade='exclude', quality=json_remove(quality,'\$.manual_grade'), updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE video_id='wpKEY8OOfOI' AND grade='keep'; SELECT changes();"
```
→ `1`. 통째 복원이 필요하면 README 「장부 백업」 절차로 `data/library.db.bak.manual-20261123`. 커밋은 `git revert`.

## 범위 밖

- 다음 정시 실행 뒤 노트 `grade: keep` · 시트 영상 1행 · 검색 인덱스 포함 — 18:20 이후 PM 확인.
- `promo_subject` 판정 규칙 조정 — 같은 오판이 반복되면 별도 지시서.
