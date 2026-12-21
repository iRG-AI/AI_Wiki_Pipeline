# [CC-1221-B] 정시 실행 판정을 스크립트로 — `wiki-run-judge` 교체 (XP-AM-1221-08)

> **작업자: Codex**(1~6단계 · 코드와 문서) · **PM**(7~9단계 · 설치와 전환). 이 저장소 규칙은 `CLAUDE.md` 가 정본이다 — `AGENTS.md` 가 다르면 `CLAUDE.md` 를 따른다.
> Codex 는 커밋 · push · `git add` · launchd 조작 · 텔레그램 발송 · 장부 쓰기를 하지 않는다.
> 앞선 지시서 [CC-1221-A](v4.33.0 · 회귀 22종)가 커밋된 뒤에 시작한다.

## 배경
- 정시 실행(00 · 06 · 12 · 18시) 25분 뒤마다 Claude 데스크톱 예약 작업 `wiki-run-judge` 가 로그와 상태를 읽어 정상 · 이상을 판정한다. 기준이 거의 모두 숫자와 문자열 비교라 스크립트로 옮긴다.
- 대표님 승인(2026-12-21): 정상이면 알림 없이 기록만, 이상일 때만 알림. 새 방식이 예약으로 한 번 정상 실행된 것을 확인한 뒤 옛 예약을 끈다(지우지 않는다).
- 옛 판정 기준 원문: `~/.claude/scheduled-tasks/wiki-run-judge/SKILL.md` — **읽기만 한다.** 아래 표와 원문이 다르면 원문을 따르고 보고에 적는다.
- 옛 판정 기록 167회(2026-11-09~12-21, 정상 162 · 이상 5)가 이 맥에 남아 있다. PM 이 새 판정과 대조한다(8단계). 그래서 **수집과 판정을 반드시 나눈다.**

## 범위
**새로 만든다**
- `scripts/judge_run.py` — 수집 + 판정 + 기록 + 이상 알림
- `scripts/run_judge.sh` — launchd 가 부르는 껍데기(파이썬이 뜨지도 못한 경우의 알림)
- `scripts/test_judge_run.py`
- `com.irichgreen.run-judge.plist` — 레포 원본

**고친다**
- `scripts/run_all_tests.sh` — `PY_TESTS` 에 `test_judge_run`, 22종 → 23종
- 「22종」이라고 현재 상태를 적은 문서(`CLAUDE.md` · `AGENTS.md` · `README.md` · `docs/commands.md` · `.claude/pm/PM_ROLE.md`) → 23종. 버전 이력 속 옛 숫자는 그대로 둔다.
- `.claude/rules/launchd.md` 표에 1행, `docs/commands.md` 에 수동 실행 · 되돌리기 명령
- `README.md`(본문의 예약 작업 설명 + 요약 이력 1행) · `docs/changelog/2026-12.md` · `docs/claude_history.md` · `CLAUDE.md`·`AGENTS.md` 의 현재 버전 → **v4.34.0**

**바꾸면 안 되는 것**
- `scheduler.js` · `lib/` · `skill_review.py` · `sheet_mirror.py` · `sync_obsidian.py` · `backup_library.py` · `scripts/verify_library.py` 의 동작
- 다른 plist, 옛 예약 작업의 파일, 판정 기준 자체, 장부 · Vault · `.env` · 운영 상태 파일
- 새 의존성(표준 라이브러리만)

## 확인(먼저)
| # | 확인 | 기대 |
|---|---|---|
| 1 | `git log --oneline -1` · `git status --porcelain` | v4.33.0 커밋 · 이 지시서 말고 깨끗함 |
| 2 | `scripts/run_all_tests.sh` | 22/22(Codex 환경에서 localhost 가 막혀 실패하는 것은 이름을 적고 계속) |
| 3 | `grep -n "def send_telegram" skill_review.py` | 있음 — 이 함수를 가져다 쓴다 |
| 4 | 옛 기준 원문 읽기 | 읽힘. 못 읽으면 멈추고 보고 |

## 단계

### 1. 수집 — `collect() -> raw`
`raw` 는 JSON 으로 저장할 수 있는 dict 이고 **값은 명령 출력 원문**이다(해석은 판정 쪽에서). 하나가 실패해도 나머지는 계속 모으고 `raw['errors'][키]` 에 사유를 남긴다. 외부 명령에는 모두 시간 제한(기본 120초)을 건다.

| 키 | 내용 |
|---|---|
| `now` | KST ISO 시각 |
| `log` | `scheduler.log` 의 마지막 「자동 요약 스케줄러 시작」 줄부터 끝까지. 파일이 수 MB 라 뒤에서부터 읽고, 「Skip (이미」 줄은 버린다. 회전 직후라 시작 줄이 없으면 빈 문자열 |
| `run_state` · `video_quota` | `.run_state.json` · `.video_quota.json` 원문 |
| `sheet` | `sheet_mirror.py --check` 의 마지막 줄. `match` 가 false 면 `sheet_dry` 에 `--dry-run` 출력도 |
| `verify` · `backup` · `obsidian` | `scripts/verify_library.py` · `backup_library.py --status` · `sync_obsidian.py --dry-run` 출력 |
| `excludes` | 장부(`mode=ro`)의 최근 exclude 3행 — video_id · 제목 · 사유 · 토픽 · summarized_at |
| `launchctl` | `launchctl list` 중 server · ytsummarizer · wiki-ingest · wiki-lan · skill-review · log_rotate |
| `err_logs` | `~/Library/Logs/irichgreen/*-err.log` 이름 · 수정 시각. **이 레포 데몬의 것 중 오늘 바뀐 파일**만 끝 20줄 |
| `skill_review` | `skill-review.log` 의 마지막 `RESULT_JSON` 줄과 그 파일 수정 시각 |
| `proposals` | `data/proposals/` 의 날짜 파일 이름 |
| `xp_open` | `~/Documents/Claude/XP/open/*.md` 중 `to: pm-wiki` 인 파일 이름 |
| `scheduler_alive` | `scheduler.js` 프로세스가 도는지 |

파이썬 명령은 `/opt/homebrew/bin/python3` 로 부른다.

### 2. 판정 — `judge(raw) -> {"verdict", "slot", "started_at", "summary", "problems", "observations"}`
순수 함수다. 파일 · 네트워크 · 현재 시각을 읽지 않고 `raw['now']` 만 쓴다. `verdict` 는 `ok` · `warn`. 줄 끝이 잘린 출력과 로그 날짜 두 꼴(`2026/12/21 오후 12:00:05` · `2026. 12. 21. 오후 12:00:05`)도 읽는다. **오전 12시 = 0시, 오후 12시 = 12시.**

**이상(`problems` — 하나라도 있으면 `warn`)**
1. 마지막 시작 시각이 이번 정시(`now` 이전의 가장 가까운 00 · 06 · 12 · 18시)보다 앞이거나 시작 줄이 없음 → 「정시 실행이 시작되지 않음」. 오늘 바뀐 err.log 에 `dyld` 가 있으면 함께 적는다. 잠에서 깨어 늦게 시작한 실행은 정상이다.
2. `outcome` 이 `ok` 가 아님(사유 앞 150자) · `pending` 이 비어 있지 않음(문구 그대로)
3. 「완료! 저장」 줄 없음
4. 저장 15 · Skip 0(캐시 이상 의심) / 저장 0 · Skip 0 · 오류 1 이상(통째 실패). 숫자의 쉼표를 처리한다
5. 장부 검증 ok 가 아님 / 백업(로컬 · 드라이브 각각)이 1일을 넘음 / 이번 실행 로그에 「장부 백업 오류」가 있음 / `refresh_skipped` 가 1 이상
6. 시트 `match` 가 false → 보낼 건수와 차이를 함께 적고 「직전 수동 반영분일 수 있음」 을 덧붙인다(원문의 정상 문구가 「시트 match」 를 전제하므로 이상으로 둔다)
7. server · wiki-lan 의 PID 없음 / ytsummarizer · wiki-ingest · log_rotate 의 종료 코드가 0 이 아님 / 목록에서 빠짐. PID 가 있는 상주 데몬의 종료 코드(-15 등)는 재기동 흔적이라 무시한다. skill-review 의 종료 코드는 보지 않고 8번으로만 판정한다
8. 오늘 skill-review 결과가 실패(`error` 가 `exists` 면 정상) / **12시 회차에** 오늘 `data/proposals/YYYYMMDD.json` 없음(「맥이 08:30 에 잠들어 늦게 돌았을 수 있음」 을 덧붙인다)
9. **자료 없음** — 위 판정에 필요한 키가 비었거나 읽지 못함. 어떤 항목인지 적는다. **모르는 것을 정상으로 치지 않는다.**

「장부 백업 오류」는 원문 표에 없지만 2026-11-24 06시 옛 판정이 이 줄로 이상을 냈다. 그 판정을 이어받는다.

**관찰(`observations` — 알림을 부르지 않는다)**
재요약 편수 · 중단 사유(5xx · 429 · `daily_video_cap` 포함) / 최근 6시간 안의 새 exclude(video_id · 제목 · 사유) / `not_ai_minor` · 🎚 줄 / 텔레그램 꿀팁의 허용 밖 · 오류 건수 / pm-wiki 앞 열린 XP 파일 이름(XP-1103-C 제외) / 12시 회차의 Wiki 검토 제안 수(`exists` 면 오늘 파일의 `proposals` 개수)

원문에서 **스크립트로 옮길 수 없는 판단**이 있으면 억지로 만들지 말고 보고에 목록으로 적는다.

### 3. 실행 — `main(argv)`
- 인자 없음: 수집 → 판정. 「완료!」가 없거나 이번 정시의 시작 줄이 없으면 **2분 뒤 다시 수집**한다. 그때도 `scheduler_alive` 면 2분 간격으로 최대 10번까지 더 기다린다(잠에서 깨면 실행과 판정이 함께 시작되기 때문). 끝까지 없으면 이상이다.
- 기록: 사람이 읽는 요약 몇 줄 + 마지막 줄 `RESULT_JSON {...}` 를 stdout 에 쓴다(launchd 가 로그 파일로 보낸다). 별도 상태 파일을 만들지 않는다.
- `ok` → 알림 0. `warn` → 텔레그램 1건: 첫 줄 `⚠️ [정시 실행 판정] HH시 확인 필요`, 이어서 problems, 마지막에 저장 · Skip · 오류 요약과 observations. `skill_review.send_telegram` 과 `lib/env_util.load_env`(`TELEGRAM_BOT_TOKEN` · `TELEGRAM_CHAT_ID`)를 쓴다.
- 수집이나 판정에서 예외가 나면 `⚠️ [정시 실행 판정 실패] <예외 종류: 앞 150자>` 를 보내고 **종료 코드 0**. 알림까지 실패했으면 종료 코드 1. `ok` · `warn` 은 0.
- `--dry-run`: 기다리지 않고 1회 수집 · 판정하고, 보낼 문구를 출력만 한다.
- `--from-raw=<json>`: 수집하지 않고 그 파일로 판정만 한다. **절대 보내지 않는다.** `--save-raw=<json>` 은 수집한 raw 를 저장한다(`--dry-run` 과 함께).
- `--crashed=<코드>`: `⚠️ [정시 실행 판정 실패] 판정 스크립트가 종료 코드 <코드> 로 끝남` 1건만 보낸다. **macOS 기본 `/usr/bin/python3`(3.9)로 돌아야 한다** — 이 경로에서는 필요한 것만 늦게 import 하고, `skill_review` 가 3.9 에서 import 되지 않으면 보고한다. `--dry-run` 과 함께면 문구만 출력한다.
- 토큰 · chat id · 발송 URL 은 어디에도 출력하지 않는다. Claude · Gemini 를 부르지 않는다.

### 4. 껍데기 — `scripts/run_judge.sh`
`/opt/homebrew/bin/python3 scripts/judge_run.py` 를 부르고, 종료 코드가 0 이 아니면 `/usr/bin/python3 scripts/judge_run.py --crashed=<코드>` 를 부른다. 시험용으로 두 인터프리터를 `JUDGE_PY` · `JUDGE_FALLBACK_PY` 로 바꿀 수 있게 한다. 이보다 길게 만들지 않는다.

### 5. plist 원본
`com.irichgreen.skill-review.plist` 를 본으로 한다. 라벨 `com.irichgreen.run-judge`, `ProgramArguments` = `/usr/bin/caffeinate -i /bin/bash <REPO_ROOT 절대경로>/scripts/run_judge.sh`, `StartCalendarInterval` 은 0 · 6 · 12 · 18시 25분 4개 배열, `RunAtLoad` false, 로그는 `run-judge.log` · `run-judge-err.log`. `plutil -lint` 통과. **설치하지 않는다.**

### 6. 테스트와 문서
`scripts/test_judge_run.py` 는 네트워크 0 · 실제 장부와 로그 무관. 발송 함수와 수집을 가짜로 바꾼다.
- 정상 → 발송 0
- 위 이상 1~9 를 각각 하나씩 만들어 `warn` 과 문구 확인, 발송 1
- 자료 없음 → `warn`
- 수집 예외 → 발송 1 · 종료 0 / 발송까지 실패 → 종료 1
- `run_judge.sh`: 가짜 인터프리터가 1 로 끝나면 예비 인터프리터가 `--crashed=1` 로 불림
- 자정 회차(오전 12:00:05) · 늦게 시작한 실행 · 재요약 503 만 있는 실행 → `ok`
- `--from-raw` 는 `warn` 이어도 발송 0

**보고에 넣을 것:** 원문의 판정 기준 ↔ 스크립트 항목 **대응표**(빠진 것 0 인지) · 바뀐 파일 · 테스트 출력 · `judge_run.py --dry-run` 출력(실제 자료, 발송 없음).

### 7. (PM) 회귀 · 검수 · 커밋 · push
`scripts/run_all_tests.sh` 23/23 · `python3 scripts/test_readme_changelog.py` · verifier.

### 8. (PM) 옛 판정과 대조
이 맥에 남은 옛 판정 기록에서 명령 출력을 뽑아 raw 로 바꾸고 `--from-raw` 로 판정해 옛 결과와 비교한다. 옛 기록에는 raw 의 일부 키가 없으므로 그 항목은 비교에서 빼고 **몇 회를 비교했고 몇 회를 뺐는지** 적는다. 이상 5회(11-19 12시 · 11-24 06시 · 12-03 12시 · 12-17 00시 · 12-17 06시)는 모두 확인한다. 개인 기록이라 변환 스크립트와 결과는 커밋하지 않는다.

### 9. (PM) 설치 · 전환 — 분 21~49 에만
1. plist 를 `~/Library/LaunchAgents/` 에 복사 · `launchctl bootstrap gui/$(id -u) <plist>` → 설치본 = 레포 원본 · `launchctl print` 의 arguments 확인
2. 다음 정시 +25분에 **예약으로** 1회 돈 기록 확인(`run-judge.log` 의 `RESULT_JSON`). 같은 회차의 옛 판정과 결과가 같은지 본다
3. 옛 지시문 원문을 `.claude/pm/local/` 에 복사한 뒤 옛 예약을 끈다(삭제 금지)
4. 다음 회차에 옛 예약이 돌지 않았는지 확인 → XP 회신

## 기준표
| # | 기준 | 확인 방법 |
|---|---|---|
| 1 | 옛 기준이 빠짐없이 옮겨짐 | 대응표 vs 옛 지시문 원문 |
| 2 | 정상이면 발송 0 · 이상 / 자료 없음 / 스크립트 실패면 발송 1 | `scripts/test_judge_run.py` |
| 3 | `judge()` 가 순수 함수 | 코드 읽기 |
| 4 | `--from-raw` · `--dry-run` 이 보내지 않음 | 코드 · 테스트 |
| 5 | Claude · Gemini 호출 0 · 장부는 `mode=ro` | `grep` · 코드 |
| 6 | 토큰 · chat id 를 출력하지 않음 | 코드 |
| 7 | `/usr/bin/python3 scripts/judge_run.py --crashed=1 --dry-run` 이 문구를 출력하고 종료 0 | 실행 |
| 8 | 회귀 23/23 · `plutil -lint` · changelog 테스트 통과 | 실행 |
| 9 | 범위 밖 파일 변경 없음 · 공개 레포 규칙(개인 절대경로는 plist 만) | `git diff --stat` · grep |

## 하지 말 것
- 텔레그램 실제 발송(시험 발송 포함) · launchd 설치 · 옛 예약 작업 수정
- 판정 기준 완화 · 강화, 원문에 없는 새 이상 항목 추가(위에 적은 「장부 백업 오류」와 「자료 없음」은 예외)
- 상태 파일 · 설정 항목 추가, 다른 스크립트 리팩터링

## 롤백
`launchctl bootout gui/$(id -u)/com.irichgreen.run-judge` → 옛 예약 작업을 다시 켠다. 코드는 해당 커밋 `git revert`.

## 범위 밖
- 새 exclude 를 정상 회차에도 알릴지(지금은 기록만 — 대표님이 정한다)
- `scheduler.js` 의 기존 알림 문구

## 재지시 1 (2026-12-21 · PM 확인에서 나온 것)
옛 판정 167회 대조는 판정 부분이 모두 일치했다(정상 162 · 이상 5). `judge()` 의 이상 기준은 바꾸지 말고 아래만 고친다.

| # | 지금 | 고칠 것 |
|---|---|---|
| 1 | `pgrep` 은 대상이 없으면 종료 코드 1 → 예외 → `자료 없음: scheduler_alive`. **스케줄러가 끝난 정상 상태마다 오경보** | 종료 코드 1 = `False`. 2 이상만 오류 |
| 2 | `main` 의 대기가 처음부터 `scheduler_alive` 일 때만 돈다 | 3단계 원문대로 — 「완료!」나 이번 정시 시작 줄이 없으면 **무조건 2분 뒤 1번 재수집**, 그 뒤는 `scheduler_alive` 인 동안만 최대 10번 |
| 3 | `--dry-run` 중 예외가 나면 알림을 보낸다 | `--dry-run` · `--from-raw` 는 어떤 경우에도 발송 0(문구만 출력) |
| 4 | `verify_library.py` 등이 이상을 찾아 종료 코드 1 을 내면 출력이 버려지고 「자료 없음」만 남는다 | 출력이 있으면 종료 코드와 무관하게 raw 에 원문을 남겨 판정이 읽게 한다(출력이 비었을 때 · 시간 초과만 오류). 「자료 없음: 키」 뒤에 `errors` 사유를 150자까지 붙인다 |
| 5 | skill-review 의 마지막 결과가 **어제 것**이어도 「오늘 실패」로 낸다 | `skill_review.mtime` 이 오늘(KST)일 때만 실패를 이상으로 본다. 오늘 것이 아니면 보지 않는다(12시 회차의 제안 파일 검사는 그대로) |
| 6 | `error` 가 `exists` 면 제안 수가 0 으로 나온다 | 오늘 제안 파일의 `proposals` 개수를 쓴다. 개수는 `collect()` 가 raw 에 넣고 `judge()` 는 파일을 읽지 않는다 |
| 7 | 관찰에 재요약 **영상별 제목 줄**까지 들어간다 | `재요약: <숫자>편` 요약 줄만 |
| 8 | 기다린 뒤에도 처음 판정 요약이 기록에 남는다 | 요약은 최종 판정 기준으로 1번만 출력, 마지막 줄 `RESULT_JSON` |

테스트: 위 1~8 각각에 고치기 전 코드에서 실패하는 테스트를 둔다. 1 · 4 · 6 은 `subprocess.run` 등을 가짜로 바꿔 **`collect()` 쪽**을 시험한다(지금 테스트는 `judge()` 만 봐서 1 을 놓쳤다). 2 는 `time.sleep` 을 가짜로 바꾼다. 문서에 적은 테스트 수가 달라지면 함께 고친다. 커밋 · push · 설치 · 발송 금지.

## 재지시 2 (2026-12-21 · 검수 라운드 1 결과)
`scripts/judge_run.py` = J, `scripts/test_judge_run.py` = T. 줄 번호는 재지시 1 뒤 기준.

| # | 지금 | 고칠 것 |
|---|---|---|
| 1 | J:255-258 12시 제안 파일 검사가 「오늘 검토가 돌았을 때」 안에 있어, 검토가 **아예 안 돈 날**을 정상으로 낸다 | 그 조건 밖으로 뺀다. 12시 회차에 오늘 제안 파일이 없으면 검토 로그 날짜와 무관하게 이상 |
| 2 | J:129 `^to:` 로 찾아 실제 요청서 머리(`- from: pm-am \| to: pm-wiki`)를 놓친다 | 줄 안의 `to: pm-wiki` 를 찾는다(줄 맨 앞 `to:` 도 계속 인정). 두 형식 모두 `collect()` 테스트 |
| 3 | T:26 · 30 · 78 `now` 는 오늘인데 로그 날짜는 12/21 고정 → **내일부터 테스트 실패** | 테스트의 모든 날짜를 한 기준 시각에서 만든다. 실행 날짜가 바뀌어도 통과해야 한다 |
| 4 | J:203 `"ok": true` 가 없어도 출력에 `ok` 글자가 있으면 통과 | `"ok": true` 가 없으면 무조건 이상 |
| 5 | T:62-68 발송 테스트가 `notify` 를 직접 불러 늘 통과. 여러 규칙은 지워도 테스트가 통과 | 발송은 `collect` · `notify` 를 가짜로 바꾸고 `main([])` 로 시험(ok 0건 · warn 1건 · 예외 1건). 단독 사례 추가: 통째 실패 · 백업 1일 초과 · 「장부 백업 오류」 · `refresh_skipped` · launchd 종료 코드와 PID · `pending` · 12시 제안 파일 · 대기 10회 상한. 각 사례는 정상 자료에서 그 값 하나만 바꾼다 |
| 6 | J:243 검토 로그를 못 읽으면 `''` 에 `.get` 을 불러 예외 → 다른 이상 사유가 모두 사라진다 | 빈 값도 받게 하고 「자료 없음」 이상으로 낸다. 다른 사유가 함께 남는지 테스트. 같은 꼴(수집 실패 때 `''` 가 되는 dict · list 값)이 더 있으면 모두 |
| 7 | J:100 이 레포와 무관한 데몬의 err.log 까지 모은다 | 이 레포 plist(`com.irichgreen.*.plist`)의 데몬 것만 |
| 8 | 「완료!」가 시트 미러보다 먼저 찍혀, 그 사이에 판정하면 시트 불일치 오경보 | 「완료!」가 있어도 `scheduler_alive` 면 2분 간격으로 기다린다(기존 최대 10번 안). 테스트 추가 |
| 9 | README 파일 구조와 `.claude/rules/launchd.md` 데몬 표에 새 파일 · 데몬이 없다 | 기존 꼴대로 추가 |

확인: 기준 시각을 하루 · 한 달 뒤로 바꿔도 `test_judge_run` 전부 통과. 5의 각 규칙을 사본에서 지웠을 때 해당 테스트가 실패. 문서의 항목 수(29)도 새 값으로. 커밋 · push · 설치 · 발송 금지.

## 검수 라운드 2 뒤 PM 직접 수정 (2026-12-21)
- 테스트가 12~17시 밖에서 깨지던 1건 고침, 옛 회차 로그 사례 추가(47항목).
- 오류 로그 대상은 plist 의 `StandardErrorPath` 파일명으로 고른다(서버 로그 이름이 라벨과 달라 빠졌다).
