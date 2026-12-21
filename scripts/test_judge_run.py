#!/usr/bin/env python3
"""judge_run.py 오프라인 회귀. 실제 장부·로그·네트워크를 쓰지 않는다."""
import contextlib
import io
import json
import os
import plistlib
import subprocess
import sqlite3
from types import SimpleNamespace
from unittest.mock import patch
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import judge_run as jr

checks = []
def check(name, ok):
    checks.append(bool(ok))
    print(f"  {'PASS' if ok else 'FAIL'} {name}")

now = datetime.now(ZoneInfo('Asia/Seoul')).replace(hour=12, minute=55, second=0, microsecond=0)
today = now.strftime('%Y%m%d')
start_at = now.replace(minute=0, second=5)
def stamp(value, dotted=False):
    ap = '오전' if value.hour < 12 else '오후'
    hour = value.hour % 12 or 12
    date_text = f'{value.year}. {value.month}. {value.day}.' if dotted else f'{value.year}/{value.month:02d}/{value.day:02d}'
    return f'{date_text} {ap} {hour:02d}:{value.minute:02d}:{value.second:02d}'
base = {
    'now': now.isoformat(),
    'log': f'자동 요약 스케줄러 시작 (v4.0 로컬 장부)\n[{stamp(start_at)}] YouTube 실행\n완료! 저장: 3개 / Skip: 1개 / 오류: 0개',
    'run_state': json.dumps({'outcome': 'ok', 'pending': []}),
    'video_quota': '{}',
    'sheet': json.dumps({'match': True}),
    'verify': '{"ok": true}', 'backup': 'RESULT_JSON:{\"status\":true,\"dests\":{\"local\":{\"state\":\"ok\",\"age_days\":0},\"drive\":{\"state\":\"ok\",\"age_days\":0}}}',
    'obsidian': '{"refresh_skipped": 0}',
    'excludes': [],
    'launchctl': ['123 0 com.irichgreen.server', '123 0 com.irichgreen.wiki-lan',
                  '- 0 com.irichgreen.ytsummarizer', '- 0 com.irichgreen.wiki-ingest', '- 0 com.irichgreen.log_rotate'],
    'err_logs': [], 'skill_review': {'mtime': now.isoformat(), 'result': 'RESULT_JSON {"ok": true, "proposals": 2, "error": null}'},
    'proposals': [today + '.json'], 'xp_open': [], 'scheduler_alive': False, 'errors': {}
}
check('정상 판정·발송 없음', jr.judge(base)['verdict'] == 'ok')

cases = []
def case(name, mutate, needle):
    raw = json.loads(json.dumps(base))
    mutate(raw)
    res = jr.judge(raw)
    cases.append((name, res, needle))
    check(name + ' → warn·근거', res['verdict'] == 'warn' and any(needle in x for x in res['problems']))

case('1 시작 누락', lambda r: r.update(log='완료! 저장: 3개 / Skip: 1개 / 오류: 0개'), '정시 실행이 시작되지 않음')
case('1 옛 회차 로그만 있음', lambda r: r.update(now=now.replace(hour=18, minute=25).isoformat()), '정시 실행이 시작되지 않음')
case('2 outcome 비정상', lambda r: r.update(run_state='{"outcome":"failed","reason":"bad","pending":[]}'), 'outcome: bad')
case('3 완료 줄 누락', lambda r: r.update(log=f'{stamp(start_at)} 자동 요약 스케줄러 시작'), '완료! 저장 줄 없음')
case('4 캐시 이상 수량', lambda r: r.update(log=r['log'].replace('저장: 3개 / Skip: 1개', '저장: 15개 / Skip: 0개')), '캐시 이상')
case('5 검증/백업/refresh 이상', lambda r: (r.update(verify='{"ok": false}', backup='local: 2일 · drive: 0일', obsidian='{"refresh_skipped": 1}')), '장부 검증')
case('6 시트 불일치', lambda r: r.update(sheet='{"match": false}', sheet_dry='보낼 2건 · 차이 1건'), '직전 수동 반영분')
case('7 launchd 이상', lambda r: r.update(launchctl=['- 0 com.irichgreen.server']), 'launchd 목록에서 빠짐')
case('8 skill-review 실패', lambda r: r.update(skill_review={'mtime': now.isoformat(), 'result':'RESULT_JSON {"ok":false,"error":"boom"}'}), '오늘 skill-review 실패')
case('9 자료 없음', lambda r: r.update(errors={'sheet':'failed'}), '자료 없음: sheet')

sent = []
jr.notify = lambda msg: sent.append(msg) or True
for name, result, needle in cases:
    code = 0 if result['verdict'] == 'warn' else 3
    if result['verdict'] == 'warn':
        jr.notify(jr.alarm_text(result))
check('각 이상 판정마다 발송 1회', len(sent) == len(cases))
sent.clear()

# 12 AM is midnight; late scheduler start remains valid for the noon slot.
midnight = json.loads(json.dumps(base))
tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=25)
midnight['now'] = tomorrow.isoformat()
midnight_start = tomorrow.replace(minute=0, second=5)
midnight['log'] = f'자동 요약 스케줄러 시작\n[{stamp(midnight_start)}] 실행\n완료! 저장: 3개 / Skip: 1개 / 오류: 0개'
midnight['skill_review'] = base['skill_review']
check('자정 오전 12시 = 0시', jr.judge(midnight)['slot'].endswith('00시'))
late = json.loads(json.dumps(base))
late_start = now.replace(minute=8, second=5)
late['log'] = f'자동 요약 스케줄러 시작\n[{stamp(late_start, dotted=True)}] 실행\n완료! 저장: 3개 / Skip: 1개 / 오류: 0개'
check('늦게 시작한 실행 정상', jr.judge(late)['verdict'] == 'ok')
future = json.loads(json.dumps(base))
future_now = now + timedelta(days=35)
future_start = future_now.replace(minute=0, second=5)
future['now'] = future_now.isoformat()
future['log'] = f'자동 요약 스케줄러 시작\n[{stamp(future_start)}] 실행\n완료! 저장: 3개 / Skip: 1개 / 오류: 0개'
future['skill_review']['mtime'] = future_now.isoformat()
future['proposals'] = [future_now.strftime('%Y%m%d') + '.json']
check('테스트 기준일 +1개월에도 정상', jr.judge(future)['verdict'] == 'ok')
day_future = json.loads(json.dumps(base))
day_now = now + timedelta(days=1)
day_start = day_now.replace(minute=0, second=5)
day_future['now'] = day_now.isoformat()
day_future['log'] = f'자동 요약 스케줄러 시작\n[{stamp(day_start)}] 실행\n완료! 저장: 3개 / Skip: 1개 / 오류: 0개'
day_future['skill_review']['mtime'] = day_now.isoformat()
day_future['proposals'] = [day_now.strftime('%Y%m%d') + '.json']
check('테스트 기준일 +1일에도 정상', jr.judge(day_future)['verdict'] == 'ok')
retry = json.loads(json.dumps(base))
retry['log'] += '\n🔁 재요약: 0편 (503)'
check('재요약 503만 있으면 정상', jr.judge(retry)['verdict'] == 'ok')

# --from-raw never sends, even for warn.
with tempfile.TemporaryDirectory() as td:
    p = Path(td) / 'raw.json'
    bad = json.loads(json.dumps(base)); bad['run_state'] = '{}'
    p.write_text(json.dumps(bad), encoding='utf-8')
    code = jr.main([f'--from-raw={p}'])
check('--from-raw warn도 발송 0', code == 0 and not sent)
with contextlib.redirect_stdout(io.StringIO()):
    code = jr.main(['--from-raw=/path/that/does/not/exist'])
check('--from-raw 예외도 발송 0', code == 0 and not sent)

# collection failures trigger one alert and return 0; notification failure returns 1.
original_collect = jr.collect
jr.collect = lambda: (_ for _ in ()).throw(ValueError('sample failure'))
sent.clear()
with contextlib.redirect_stdout(io.StringIO()):
    code = jr.main([])
check('수집 예외 → 발송 1·종료 0', code == 0 and len(sent) == 1)
jr.notify = lambda msg: False
with contextlib.redirect_stdout(io.StringIO()):
    code = jr.main([])
check('실패 알림까지 실패 → 종료 1', code == 1)
jr.collect = original_collect


# Reissue 1/4/6: collect handles pgrep exit 1, nonzero tool output, and proposal count.
def fake_run(args, **kwargs):
    joined = ' '.join(args)
    if args[0].endswith('/pgrep'):
        return SimpleNamespace(returncode=1, stdout='', stderr='')
    if 'sheet_mirror.py' in joined:
        return SimpleNamespace(returncode=0, stdout='RESULT_JSON:{"match":true}', stderr='')
    if 'verify_library.py' in joined:
        return SimpleNamespace(returncode=1, stdout='RESULT_JSON {"ok": false}', stderr='verify detail')
    if 'backup_library.py' in joined:
        return SimpleNamespace(returncode=0, stdout='RESULT_JSON:{"dests":{"local":{"state":"ok","age_days":0},"drive":{"state":"ok","age_days":0}}}', stderr='')
    if 'sync_obsidian.py' in joined:
        return SimpleNamespace(returncode=0, stdout='RESULT_JSON:{"refresh_skipped":0}', stderr='')
    if args[0].endswith('/launchctl'):
        return SimpleNamespace(returncode=0, stdout='123 0 com.irichgreen.server', stderr='')
    raise AssertionError(joined)

with tempfile.TemporaryDirectory() as td:
    temp_root = Path(td) / 'repo'
    home = Path(td) / 'home'
    (temp_root / 'data/proposals').mkdir(parents=True)
    (home / 'Library/Logs/irichgreen').mkdir(parents=True)
    (home / 'Documents/Claude/XP/open').mkdir(parents=True)
    (home / 'Library/Logs/irichgreen/skill-review.log').write_text('RESULT_JSON {"ok":false,"error":"exists"}', encoding='utf-8')
    proposal_path = temp_root / 'data/proposals' / (datetime.now(ZoneInfo('Asia/Seoul')).strftime('%Y%m%d') + '.json')
    proposal_path.write_text(json.dumps({'proposals': [{}, {}, {}]}), encoding='utf-8')
    (home / 'Documents/Claude/XP/open/XP-one.md').write_text('- from: pm-am | to: pm-wiki\n', encoding='utf-8')
    (home / 'Documents/Claude/XP/open/XP-two.md').write_text('to: pm-wiki\n', encoding='utf-8')
    (temp_root / 'com.irichgreen.server.plist').write_bytes(plistlib.dumps({'StandardErrorPath': '/x/ytnotion-server-err.log'}))
    (home / 'Library/Logs/irichgreen/ytnotion-server-err.log').write_text('judge log', encoding='utf-8')
    (home / 'Library/Logs/irichgreen/unrelated-err.log').write_text('other daemon', encoding='utf-8')
    db = temp_root / 'data/library.db'
    with sqlite3.connect(db) as conn:
        conn.execute('CREATE TABLE videos(video_id TEXT,title TEXT,quality TEXT,topics TEXT,summarized_at TEXT,grade TEXT)')
    with patch.object(jr, 'ROOT', temp_root), patch.object(jr.Path, 'home', return_value=home), patch.object(jr.subprocess, 'run', side_effect=fake_run):
        gathered = jr.collect()
    check('1 pgrep 종료 1 → collect scheduler_alive=False·오류 없음', gathered['scheduler_alive'] is False and 'scheduler_alive' not in gathered['errors'])
    check('4 비정상 종료여도 verify 원문 보존', '"ok": false' in gathered['verify'] and 'verify' not in gathered['errors'])
    missing_verify = json.loads(json.dumps(base)); missing_verify['verify'] = ''; missing_verify['errors'] = {'verify': 'TimeoutError: test'}
    check('4 자료 없음에 수집 사유를 붙임', any('자료 없음: verify — TimeoutError: test' in x for x in jr.judge(missing_verify)['problems']))
    gathered['now'] = now.isoformat()  # 제안 수 관찰은 12시 회차에만 나온다
    verdict = jr.judge(gathered)
    check('6 collect가 오늘 proposal 개수 3을 raw에 저장', gathered.get('proposal_count') == 3 and any('제안 3건' in x for x in verdict['observations']))
    check('2 collect가 머리 형식 두 가지 XP를 찾음', set(gathered['xp_open']) == {'XP-one.md', 'XP-two.md'})
    check('7 err log는 레포 plist 이름만 수집', {x['name'] for x in gathered['err_logs']} == {'ytnotion-server-err.log'})

# Reissue 2/8: retry once even if scheduler is no longer alive; print only final report.
first = json.loads(json.dumps(base)); first['log'] = ''; first['scheduler_alive'] = False
sequence = iter([first, base])
collect_calls, sleeps = [], []
jr.collect = lambda: collect_calls.append(1) or next(sequence)
jr.time.sleep = lambda seconds: sleeps.append(seconds)
jr.notify = lambda msg: True
out = io.StringIO()
with contextlib.redirect_stdout(out):
    code = jr.main([])
check('2 incomplete first read → unconditional 120s retry', code == 0 and sleeps == [120] and len(collect_calls) == 2)
check('8 main reports only final verdict once', out.getvalue().count('판정:') == 1 and f'시작 {start_at.isoformat()}' in out.getvalue() and '이상: 정시 실행이 시작되지 않음' not in out.getvalue())

# Reissue 3: dry-run exceptions must never send.
sent_before = []
jr.notify = lambda msg: sent_before.append(msg) or True
jr.collect = lambda: (_ for _ in ()).throw(ValueError('dry-run sample'))
with contextlib.redirect_stdout(io.StringIO()):
    code = jr.main(['--dry-run'])
check('3 dry-run collection exception → 발송 0·종료 0', code == 0 and not sent_before)
jr.collect = original_collect

# Reissue 5: a previous-day skill-review error is outside today's judgment.
old_review = json.loads(json.dumps(base))
old_review['skill_review']['mtime'] = (now - timedelta(days=1)).isoformat()
old_review['skill_review']['result'] = 'RESULT_JSON {"ok":false,"error":"old failure"}'
check('5 yesterday skill-review error ignored', not any('skill-review 실패' in x or 'skill-review RESULT_JSON' in x for x in jr.judge(old_review)['problems']))

# Reissue 7: keep only the resummary totals, never per-video rows.
summary_only = json.loads(json.dumps(base))
summary_only['log'] += '\n🔁 재요약: Example title\n🔁 재요약: 0편 (503)'
obs = jr.judge(summary_only)['observations']
check('7 resummary observation keeps count line only', any('재요약: 0편' in x for x in obs) and not any('Example title' in x for x in obs))

# Reissue 2 focused regressions: independent single-field changes go through main().
def main_with(raw):
    calls = []
    messages = []
    jr.collect = lambda: calls.append(1) or raw
    jr.notify = lambda msg: messages.append(msg) or True
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = jr.main([])
    jr.collect = original_collect
    return code, messages, out.getvalue()

code, messages, _ = main_with(json.loads(json.dumps(base)))
check('5 main 정상·제안 0건이면 발송 0', code == 0 and not messages)
warn = json.loads(json.dumps(base)); warn['run_state'] = json.dumps({'outcome':'ok','pending':['x']})
code, messages, _ = main_with(warn)
check('5 pending 단독 변경이면 main 경고 1건', code == 0 and len(messages) == 1 and 'pending' in messages[0])
whole = json.loads(json.dumps(base)); whole['log'] = whole['log'].replace('저장: 3개 / Skip: 1개 / 오류: 0개', '저장: 0개 / Skip: 0개 / 오류: 1개')
code, messages, _ = main_with(whole)
check('5 통째 실패 단독 변경이면 main 경고 1건', len(messages) == 1 and '통째 실패' in messages[0])
backup_old = json.loads(json.dumps(base)); backup_obj = json.loads(backup_old['backup'].removeprefix('RESULT_JSON:')); backup_obj['dests']['local']['age_days'] = 2; backup_old['backup'] = 'RESULT_JSON:' + json.dumps(backup_obj)
code, messages, _ = main_with(backup_old)
check('5 백업 1일 초과 단독 변경이면 main 경고 1건', len(messages) == 1 and '1일 초과' in messages[0])
backup_log = json.loads(json.dumps(base)); backup_log['log'] += '\n장부 백업 오류'
code, messages, _ = main_with(backup_log)
check('5 장부 백업 오류 단독 변경이면 main 경고 1건', len(messages) == 1 and '장부 백업 오류' in messages[0])
refresh = json.loads(json.dumps(base)); refresh['obsidian'] = '{"refresh_skipped":1}'
code, messages, _ = main_with(refresh)
check('5 refresh_skipped 단독 변경이면 main 경고 1건', len(messages) == 1 and 'refresh_skipped' in messages[0])
launch_exit = json.loads(json.dumps(base)); launch_exit['launchctl'][2] = '- 1 com.irichgreen.ytsummarizer'
code, messages, _ = main_with(launch_exit)
check('5 launchd 종료 코드 단독 변경이면 main 경고 1건', len(messages) == 1 and '종료 코드 ytsummarizer' in messages[0])
launch_pid = json.loads(json.dumps(base)); launch_pid['launchctl'][0] = '- 0 com.irichgreen.server'
code, messages, _ = main_with(launch_pid)
check('5 상주 PID 단독 변경이면 main 경고 1건', len(messages) == 1 and 'PID 없음: server' in messages[0])
no_proposal = json.loads(json.dumps(base)); no_proposal['proposals'] = []; no_proposal['skill_review']['mtime'] = (now - timedelta(days=1)).isoformat()
code, messages, _ = main_with(no_proposal)
check('1 12시 제안 파일 누락·검토 로그 어제여도 경고', len(messages) == 1 and '제안 파일 없음' in messages[0])
bad_verify = json.loads(json.dumps(base)); bad_verify['verify'] = 'ok: true'
check('4 ok 문구만으로는 장부 검증 통과하지 않음', any('장부 검증 ok 아님' in x for x in jr.judge(bad_verify)['problems']))
empty_review = json.loads(json.dumps(base)); empty_review['skill_review'] = ''; empty_review['run_state'] = '{"outcome":"failed","reason":"keep this"}'
empty_result = jr.judge(empty_review)
check('6 빈 dict 수집값에도 다른 이상 사유 유지', any('자료 없음: skill-review' in x for x in empty_result['problems']) and any('outcome: keep this' in x for x in empty_result['problems']))

def with_exclude(age_hours, raw=None):
    raw = json.loads(json.dumps(raw or base))
    ts = (now - timedelta(hours=age_hours)).isoformat()
    raw['excludes'] = [['vid12345678', '테스트 영상', '홍보 영상', '["AI"]', ts]]
    return raw
code, messages, _ = main_with(with_exclude(1))
check('CC-C ok + 새 exclude → 안내 1건·제목·링크·⚠️ 없음', code == 0 and len(messages) == 1 and '테스트 영상' in messages[0] and 'https://youtu.be/vid12345678' in messages[0] and '⚠️' not in messages[0] and '새로 제외된 영상 1편' in messages[0])
plain_ex = with_exclude(1); plain_ex['excludes'][0][1:4] = ['제목 · 둘째', '["promo_main", "generic"]', '["AI"]']
plain_ex['excludes'].append(['vid22222222', '토픽 없음', '["not_ai"]', '[]', plain_ex['excludes'][0][4]])
code, messages, _ = main_with(plain_ex)
check('CC-C 이유 코드·토픽 배열을 글로, 빈 토픽은 뺌', len(messages) == 1 and '- 제목 · 둘째 · 판매 위주, 일반론 · AI\nhttps://youtu.be/vid12345678\n- 토픽 없음 · AI 와 무관\nhttps://youtu.be/vid22222222' in messages[0])
code, messages, _ = main_with(with_exclude(7))
check('CC-C ok + 6시간 넘은 exclude → 발송 0', code == 0 and not messages)
warn_ex = with_exclude(1); warn_ex['run_state'] = json.dumps({'outcome': 'ok', 'pending': ['x']})
code, messages, _ = main_with(warn_ex)
check('CC-C warn + 새 exclude → 발송 1건(⚠️ 문구에 함께)', code == 0 and len(messages) == 1 and '⚠️' in messages[0] and '새 exclude' in messages[0])
dry_sent = []
jr.notify = lambda msg: dry_sent.append(msg) or True
jr.collect = lambda: with_exclude(1)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    code = jr.main(['--dry-run'])
jr.collect = original_collect
check('CC-C --dry-run + 새 exclude → 발송 0·미리보기에 문구', code == 0 and not dry_sent and 'ℹ️ [제외 판정]' in buf.getvalue())

# Reissue 8: even a completed log keeps polling while scheduler_alive is true, capped at ten.
sleeps.clear(); calls = []
alive = json.loads(json.dumps(base)); alive['scheduler_alive'] = True
jr.collect = lambda: calls.append(1) or alive
jr.time.sleep = lambda seconds: sleeps.append(seconds)
code, messages, output = main_with(alive)
check('8 completed log·live scheduler waits exactly ten times', code == 0 and len(sleeps) == 10)
check('8 polling emits only one final report', output.count('판정:') == 1)

# A failed primary shell interpreter invokes fallback with --crashed=1.
with tempfile.TemporaryDirectory() as td:
    primary, fallback, mark = (Path(td) / n for n in ('primary', 'fallback', 'mark'))
    primary.write_text('#!/bin/sh\nexit 1\n'); primary.chmod(0o755)
    fallback.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{mark}"\nexit 0\n'); fallback.chmod(0o755)
    env = dict(os.environ, JUDGE_PY=str(primary), JUDGE_FALLBACK_PY=str(fallback))
    p = subprocess.run(['/bin/bash', str(ROOT / 'scripts/run_judge.sh')], env=env, capture_output=True, text=True)
    fallback_args = mark.read_text().splitlines() if mark.exists() else []
check('run_judge.sh fallback에 --crashed=1', p.returncode == 0 and '--crashed=1' in fallback_args)

# The fallback mode runs on the system Python and keeps the error message safe.
p = subprocess.run(['/usr/bin/python3', str(ROOT / 'scripts/judge_run.py'), '--crashed=1', '--dry-run'], capture_output=True, text=True)
check('--crashed dry-run 문구·종료 0', p.returncode == 0 and '판정 스크립트가 종료 코드 1 로 끝남' in p.stdout)

print(f'RESULT: {sum(checks)}/{len(checks)} 통과')
sys.exit(0 if all(checks) else 1)
