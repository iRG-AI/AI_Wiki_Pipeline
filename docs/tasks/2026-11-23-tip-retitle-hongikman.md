# [CC-1123-B] 꿀팁 제목 2건 보정 — 「홍익인간 — 자료 여는 중」 (장부 값만) · v4.22.7

- 작성: 2026-11-23 12:5x · pm-wiki
- 실행: `implementer` → 검수 `verifier`
- 승인 범위: 장부 `data/library.db` 의 `tips` 2행 조건부 UPDATE(쓰기 전 백업) · 이 지시서 + README 요약표 1행 + `docs/changelog/2026-11.md` 1항목 커밋 1건. push 는 PM 이 검수 뒤 한다.
- 코드·스키마·`.env`·launchd·Vault·시트 무변경. 두 행은 12:45 에 막 들어와 「AI 꿀팁」 노트가 아직 없다 → 다음 정시 실행(`sync_obsidian`·`sheet_mirror`)이 새 제목으로 처음 만든다. 그래서 노트까지 고치는 `scripts/retitle_tips.py` 는 쓰지 않는다(노트 1개 검증에서 멈춘다).

## 배경

- 11-23 12:45 옛 봇 오발송 10건을 꿀팁 봇으로 전달해 넣었다(`telegram_tips_ingest.py --apply`, tips 201 → 211).
- 그중 `hongikman-dashboard.pages.dev/g/…` 2건은 제목 조회가 페이지가 그리기 전의 자리표시 「홍익인간 — 자료 여는 중」을 가져왔다.
- PM 이 브라우저로 열어 본 실제 페이지 제목은 둘 다 「홍익인간 — AI 빌드 아카이브」(가입해야 보이는 자료실, 자료별 제목 없음). 10-09 에 들어온 같은 사이트 행도 이 제목이다. 둘을 구별하려고 공유 날짜를 붙인다.
- 대표님 결정 11-23 12:4x: 고친다.

## 범위

- 바꿀 것: `tips` 의 아래 2행(`title`·`updated_at`) · 이 지시서 · README 「🕒 요약 이력」 맨 위 1행 · `docs/changelog/2026-11.md` 맨 위 1항목(규칙 `docs/changelog/README.md`)
- 바꾸면 안 되는 것: 코드 · CLAUDE.md·AGENTS.md · 다른 장부 행 · `category`·`tags`·`memo` · Vault · 시트 · `sync_obsidian.py`·`sheet_mirror.py` 는 `--dry-run` 으로만

| URL 끝 | 공유한 날(옛 봇) | 새 제목 |
|---|---|---|
| `g-85d623f7e332` | 11-20 | `홍익인간 — AI 빌드 아카이브 자료 (11-20 공유)` |
| `g-7da00330f42d` | 11-23 | `홍익인간 — AI 빌드 아카이브 자료 (11-23 공유)` |

## 확인(먼저) — 하나라도 다르면 멈추고 보고

| # | 명령 | 기대값 |
|---|---|---|
| 0-1 | `git log --oneline -1` | `88ff31e [CC-1123-A] …` |
| 0-2 | `git status --porcelain -uall` | `?? docs/tasks/2026-11-23-tip-retitle-hongikman.md` 한 줄 |
| 0-3 | `sqlite3 "file:data/library.db?mode=ro" "select record_id, substr(url,-14), title, saved_date from tips where title='홍익인간 — 자료 여는 중' order by url"` | 2행: `g-7da00330f42d` · `g-85d623f7e332`, 둘 다 saved_date `2026-11-23` (record_id 를 보고에 적는다) |
| 0-4 | `sqlite3 "file:data/library.db?mode=ro" "select count(*) from tips"` | `211` |
| 0-5 | `/opt/homebrew/bin/python3 sheet_mirror.py --dry-run \| tail -1` | `videos_sent: 1` · `tips_sent: 10` (CC-1123-A 영상 1 + 새 꿀팁 10, 정시 실행 전 — 다르면 값을 적어 보고하고 그 값을 기준으로) |
| 0-6 | `/opt/homebrew/bin/python3 sync_obsidian.py --dry-run \| grep RESULT_JSON` | `tips_added: 10` (다르면 0-5 와 같이) |
| 0-7 | Vault 에 두 record_id 노트 없음: `grep -rl "<record_id>" "<sync_obsidian.VAULT>" \| wc -l` (경로는 실행 시점에 `python3 -c 'import sync_obsidian as s; print(s.VAULT)'` 로 읽는다) | 두 id 모두 `0` |

## 단계

### 1. 시간 창·실행 중 확인

조건(둘 다): 분이 21~49 · `pgrep -f "scheduler.js|wiki_ingest.py|sync_obsidian.py"` 출력 없음. 아니면 멈추고 시각을 보고(PM 이 기다렸다가 이어 붙인다).

### 2. 백업 (온라인 백업 API — `cp` 금지)

```bash
sqlite3 data/library.db ".backup data/library.db.bak.manual-20261123b"
sqlite3 "file:data/library.db.bak.manual-20261123b?mode=ro" "pragma integrity_check; select count(*) from tips"
```
→ `ok` · `211`. 파일이 이미 있으면 덮지 말고 `…-20261123c` 로.

### 3. 조건부 UPDATE (한 트랜잭션)

```bash
sqlite3 data/library.db "
BEGIN;
UPDATE tips SET title='홍익인간 — AI 빌드 아카이브 자료 (11-20 공유)', updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
 WHERE url LIKE '%hongikman-dashboard.pages.dev/g/g-85d623f7e332%' AND title='홍익인간 — 자료 여는 중';
SELECT changes();
UPDATE tips SET title='홍익인간 — AI 빌드 아카이브 자료 (11-23 공유)', updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
 WHERE url LIKE '%hongikman-dashboard.pages.dev/g/g-7da00330f42d%' AND title='홍익인간 — 자료 여는 중';
SELECT changes();
COMMIT;"
```
→ `1` · `1`. 하나라도 `1` 이 아니면 `COMMIT` 전에 멈춰야 하므로, 먼저 두 UPDATE 를 `BEGIN; … ROLLBACK;` 으로 한 번 돌려 `1`·`1` 을 확인한 뒤 위 명령을 실행한다.

### 4. 사후 확인 (전부 읽기만)

| # | 명령 | 기대값 |
|---|---|---|
| 4-1 | `sqlite3 "file:data/library.db?mode=ro" "select substr(url,-14), title, category, memo='' from tips where url like '%hongikman-dashboard.pages.dev/g/%' order by url"` | 위 표의 새 제목 2행 · category `기타` 그대로 |
| 4-2 | `sqlite3 "file:data/library.db?mode=ro" "pragma integrity_check; select count(*) from tips; select count(*) from tips where title='홍익인간 — 자료 여는 중'"` | `ok` · `211` · `0` |
| 4-3 | 백업과 현재 비교(이 두 행 밖 변경 없음): `sqlite3 data/library.db "attach 'file:data/library.db.bak.manual-20261123b?mode=ro' as b; select count(*) from (select * from main.tips except select * from b.tips); select count(*) from (select * from main.videos except select * from b.videos)"` | `2` · `0` |
| 4-4 | `/opt/homebrew/bin/python3 scripts/verify_library.py \| grep RESULT_JSON` | `ok: true` |
| 4-5 | `/opt/homebrew/bin/python3 sheet_mirror.py --dry-run \| tail -1` | 0-5 값 그대로(새 행이라 이미 보낼 목록에 있다) |
| 4-6 | `/opt/homebrew/bin/python3 sync_obsidian.py --dry-run \| grep RESULT_JSON` | 0-6 값 그대로 |

### 5. 버전 기록 (v4.22.7 · PATCH)

- README 「🕒 요약 이력」 맨 위에 1행: `| **[v4.22.7](docs/changelog/2026-11.md#v4-22-7)** | 2026-11-23 | **꿀팁 제목 2건 보정 — 홍익인간 자리표시 제목 (장부 값만)** |`
- `docs/changelog/2026-11.md` 맨 위에 앵커 `<a id="v4-22-7"></a>` + 항목(배경 2줄 — 옛 봇 오발송 10건 전달·적재, 그중 2건 자리표시 제목 · 바뀐 것 = 장부 tips 2행 · 코드 무변경). 형식은 바로 아래 v4.22.6 항목을 따른다.
- `CLAUDE.md` 「현재 버전」 줄을 `**현재 버전: v4.22.7** (2026-11-23)` 로.
- `/opt/homebrew/bin/python3 scripts/test_readme_changelog.py` · `/opt/homebrew/bin/python3 scripts/test_claude_md_budget.py` → 전부 통과.

### 6. 커밋

```bash
git add docs/tasks/2026-11-23-tip-retitle-hongikman.md README.md docs/changelog/2026-11.md CLAUDE.md
git commit -m "[CC-1123-B] v4.22.7 꿀팁 제목 2건 보정 — 홍익인간 자리표시 제목 (장부 값만, 코드 무변경 · test_readme_changelog N/N)"
```
이 네 파일만 add 한다. `data/` 가 보이면 멈추고 보고.

## 기준표

| # | 기준 |
|---|---|
| 1 | 0-1~0-7 기대값 일치(또는 다른 값을 보고하고 기대값을 그만큼 옮김) |
| 2 | 장부 쓰기가 분 21~49 · 파이프라인 실행 없음에서 이루어짐(시각 보고) |
| 3 | 백업 존재 · integrity ok · tips 211 |
| 4 | UPDATE `changes()` 각 1 · 한 트랜잭션 |
| 5 | 4-1~4-6 기대값 일치 |
| 6 | 이 두 행 밖의 장부 변경 없음(4-3) |
| 7 | README 1행 + changelog 1항목(앵커) + CLAUDE.md 현재 버전 · 두 테스트 통과 |
| 8 | 커밋 1건, 변경 파일은 위 네 개 · `data/` 미포함 · push 안 함 |
| 9 | `sync_obsidian.py`·`sheet_mirror.py` 는 `--dry-run` 으로만 실행 · `retitle_tips.py` 실행 안 함 |

## 하지 말 것

- 두 행 밖의 수정, `category`·`tags`·`memo` 수정, 제목 조회 코드 수정
- `cp` 로 장부 백업, 장부 새로 만들기·삭제
- `sync_obsidian.py`·`sheet_mirror.py` 를 dry-run 없이 실행, 시트 `--full`
- `git push`

## 롤백

```bash
# 시간 창 밖·파이프라인 실행 없음에서
sqlite3 data/library.db "UPDATE tips SET title='홍익인간 — 자료 여는 중', updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE url LIKE '%hongikman-dashboard.pages.dev/g/g-%' AND title LIKE '홍익인간 — AI 빌드 아카이브 자료 (11-2_ 공유)'; SELECT changes();"
```
→ `2`. 통째 복원은 `data/library.db.bak.manual-20261123b`. 커밋은 `git revert`. 정시 실행이 이미 노트를 만들었다면 노트 쪽은 `scripts/retitle_tips.py` 로 되돌린다.

## 범위 밖

- 제목 조회가 자리표시(「… 여는 중」 등)를 거부하게 하는 규칙 — 같은 일이 반복되면 별도 지시서.
- 18:20 이후 노트 2개·시트 2행이 새 제목으로 생겼는지 PM 확인.
