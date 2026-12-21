#!/usr/bin/env python3
"""정시 실행 수집·판정기. 판정은 raw 입력만 읽는 순수 함수다."""
import datetime as dt
import json
import os
import plistlib
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
KST = ZoneInfo('Asia/Seoul')
PYTHON = '/opt/homebrew/bin/python3'
START = '자동 요약 스케줄러 시작'


def command(args, timeout=120):
    try:
        p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        output = (p.stdout or '') + (p.stderr or '')
        if not output:
            raise RuntimeError(f'command exit {p.returncode}: no output')
        return output
    except Exception as e:
        raise RuntimeError(f'{type(e).__name__}: {str(e)[:150]}')


def tail_from_start(path):
    if not path.exists():
        raise FileNotFoundError(str(path))
    # 역방향 청크로 마지막 시작 행을 찾고, 그 지점부터 끝까지 읽는다.
    with path.open('rb') as f:
        f.seek(0, os.SEEK_END)
        end, pos, data, found = f.tell(), f.tell(), b'', -1
        while pos > 0 and found < 0:
            size = min(65536, pos)
            pos -= size
            f.seek(pos)
            chunk = f.read(size)
            data = chunk + data
            found = data.rfind(START.encode())
        if found < 0:
            return ''
        f.seek(pos + found)
        text = f.read().decode('utf-8', 'replace')
    return '\n'.join(x for x in text.splitlines() if 'Skip (이미' not in x)


def read_file(path):
    return path.read_text(encoding='utf-8')


def collect():
    now = dt.datetime.now(KST).isoformat(timespec='seconds')
    raw = {'now': now, 'errors': {}}
    def put(key, fn):
        try:
            raw[key] = fn()
        except Exception as e:
            raw['errors'][key] = f'{type(e).__name__}: {str(e)[:150]}'
            raw[key] = ''
    put('log', lambda: tail_from_start(ROOT / 'scheduler.log'))
    put('run_state', lambda: read_file(ROOT / '.run_state.json'))
    put('video_quota', lambda: read_file(ROOT / '.video_quota.json'))
    def sheet():
        output = command([PYTHON, 'sheet_mirror.py', '--check'])
        raw['sheet_full'] = output
        last = output.strip().splitlines()[-1]
        obj = _json(last)
        if isinstance(obj, dict) and obj.get('match') is False:
            try:
                raw['sheet_dry'] = command([PYTHON, 'sheet_mirror.py', '--dry-run'])
            except Exception as e:
                raw['sheet_dry'] = ''
                raw['errors']['sheet_dry'] = f'{type(e).__name__}: {str(e)[:150]}'
        return last
    put('sheet', sheet)
    put('verify', lambda: command([PYTHON, 'scripts/verify_library.py']))
    put('backup', lambda: command([PYTHON, 'backup_library.py', '--status']))
    put('obsidian', lambda: command([PYTHON, 'sync_obsidian.py', '--dry-run']))
    def excludes():
        db = ROOT / 'data/library.db'
        uri = 'file:' + str(db) + '?mode=ro'
        with sqlite3.connect(uri, uri=True, timeout=3) as c:
            rows = c.execute("SELECT video_id,title,json_extract(quality,'$.why'),topics,summarized_at FROM videos WHERE grade='exclude' ORDER BY summarized_at DESC LIMIT 10").fetchall()
        return [list(x) for x in rows]
    put('excludes', excludes)
    def launchctl():
        out = command(['/bin/launchctl', 'list'])
        labels = ('server', 'ytsummarizer', 'wiki-ingest', 'wiki-lan', 'skill-review', 'log_rotate')
        return [x for x in out.splitlines() if any('com.irichgreen.' + n in x for n in labels)]
    put('launchctl', launchctl)
    def err_logs():
        today = dt.datetime.now(KST).date()
        base = Path.home() / 'Library/Logs/irichgreen'
        names = {Path(plistlib.loads(p.read_bytes()).get('StandardErrorPath', '')).name for p in ROOT.glob('com.irichgreen.*.plist')}
        result = []
        for p in sorted(base.glob('*-err.log')):
            if p.name not in names:
                continue
            st = p.stat()
            changed = dt.datetime.fromtimestamp(st.st_mtime, KST).date() == today
            entry = {'name': p.name, 'mtime': dt.datetime.fromtimestamp(st.st_mtime, KST).isoformat(timespec='seconds'), 'today': changed}
            if changed:
                entry['tail'] = '\n'.join(read_file(p).splitlines()[-20:])
            result.append(entry)
        return result
    put('err_logs', err_logs)
    def skill_review():
        p = Path.home() / 'Library/Logs/irichgreen/skill-review.log'
        lines = read_file(p).splitlines()
        result = {'mtime': dt.datetime.fromtimestamp(p.stat().st_mtime, KST).isoformat(timespec='seconds'), 'result': ''}
        result['result'] = next((x for x in reversed(lines) if x.startswith('RESULT_JSON ')), '')
        return result
    put('skill_review', skill_review)
    def proposal_state():
        files = sorted(p.name for p in (ROOT / 'data/proposals').glob('[0-9]' * 8 + '.json'))
        today = dt.datetime.now(KST).strftime('%Y%m%d')
        p = ROOT / 'data/proposals' / f'{today}.json'
        count = len(json.loads(read_file(p)).get('proposals', [])) if p.exists() else None
        return files, count
    def proposal_files():
        files, count = proposal_state()
        raw['proposal_count'] = count
        return files
    put('proposals', proposal_files)
    def xp_open():
        base = Path.home() / 'Documents/Claude/XP/open'
        return [p.name for p in sorted(base.glob('*.md')) if re.search(r'\bto:\s*pm-wiki\b', read_file(p))]
    put('xp_open', xp_open)
    def scheduler_alive():
        p = subprocess.run(['/usr/bin/pgrep', '-f', 'scheduler.js'], cwd=ROOT, capture_output=True, text=True, timeout=120)
        if p.returncode == 1:
            return False
        if p.returncode >= 2:
            raise RuntimeError(f'pgrep exit {p.returncode}')
        return bool((p.stdout or '').strip())
    put('scheduler_alive', scheduler_alive)
    return raw


def parse_start(line):
    # scheduler logs: 2026/12/21 오후 12:00:05 and 2026. 12. 21. 오후 12:00:05
    m = re.search(r'(\d{4})[/.]\s*(\d{1,2})[/.]\s*(\d{1,2})\.?\s*(오전|오후)\s*(\d{1,2}):(\d{2}):(\d{2})', line)
    if not m:
        return None
    y, mo, day, ap, hour, minute, sec = m.groups()
    h = int(hour) % 12 + (12 if ap == '오후' else 0)
    return dt.datetime(int(y), int(mo), int(day), h, int(minute), int(sec), tzinfo=KST)


def judge(raw):
    problems, observations = [], []
    now = dt.datetime.fromisoformat(raw['now'])
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    slot_hour = max((h for h in (0, 6, 12, 18) if h <= now.hour), default=18)
    slot_day = now.date() if now.hour >= slot_hour else now.date() - dt.timedelta(days=1)
    slot = dt.datetime.combine(slot_day, dt.time(slot_hour), KST)
    log = raw.get('log') or ''
    log_lines = log.splitlines()
    starts = []
    for i, line in enumerate(log_lines):
        if START in line:
            stamp = parse_start(line)
            if stamp is None:
                stamp = next((parse_start(x) for x in log_lines[i + 1:i + 4] if parse_start(x)), None)
            if stamp:
                starts.append(stamp)
    started = starts[-1] if starts else None
    if not started or started < slot:
        problems.append('정시 실행이 시작되지 않음')
        for item in raw.get('err_logs', []):
            if item.get('today') and 'dyld' in item.get('tail', ''):
                problems.append('오늘 err.log에 dyld 확인')
                break
    state = _json(raw.get('run_state'))
    if state is None:
        problems.append('자료 없음: run_state')
    else:
        if state.get('outcome') != 'ok':
            problems.append('outcome: ' + str(state.get('reason') or state.get('outcome'))[:150])
        if state.get('pending'):
            problems.append('pending: ' + str(state['pending']))
    if not re.search(r'완료!\s*저장', log):
        problems.append('완료! 저장 줄 없음')
    counts = re.search(r'완료!\s*저장:?\s*([\d,]+)(?:개)?\s*(?:[·|,/]+\s*)Skip:?\s*([\d,]+)(?:개)?\s*(?:[·|,/]+\s*)오류:?\s*([\d,]+)', log)
    saved = skipped = errors = None
    if counts:
        saved, skipped, errors = (int(x.replace(',', '')) for x in counts.groups())
        if saved == 15 and skipped == 0:
            problems.append('저장 15 · Skip 0(캐시 이상 의심)')
        if saved == 0 and skipped == 0 and errors >= 1:
            problems.append('저장 0 · Skip 0 · 오류 1 이상(통째 실패)')
    else:
        problems.append('자료 없음: 완료 줄 저장·Skip·오류 수량')
    for key in ('verify', 'backup', 'obsidian', 'sheet', 'excludes', 'launchctl', 'err_logs', 'skill_review', 'proposals', 'xp_open', 'scheduler_alive'):
        if key not in raw or key in raw.get('errors', {}):
            reason = raw.get('errors', {}).get(key)
            problems.append('자료 없음: ' + key + (f' — {reason[:150]}' if reason else ''))
    verify = raw.get('verify', '')
    if '"ok": true' not in verify:
        problems.append('장부 검증 ok 아님')
    backup = raw.get('backup', '')
    backup_obj = next((_json(x.removeprefix('RESULT_JSON:')) for x in backup.splitlines() if x.startswith('RESULT_JSON:')), None)
    ages = []
    if isinstance(backup_obj, dict):
        ages = [backup_obj.get('dests', {}).get(k, {}).get('age_days') for k in ('local', 'drive')]
        if any(backup_obj.get('dests', {}).get(k, {}).get('state') != 'ok' for k in ('local', 'drive')):
            problems.append('백업 로컬 또는 드라이브 상태 비정상')
    else:
        ages = [int(x) for x in re.findall(r'\((\d+)일 전\)', backup)]
    if len(ages) < 2 or any(x is None for x in ages):
        problems.append('자료 없음: backup local/drive 나이')
    elif any(int(x) > 1 for x in ages):
        problems.append('백업 로컬 또는 드라이브가 1일 초과')
    if '장부 백업 오류' in log:
        problems.append('이번 실행 로그: 장부 백업 오류')
    ob = raw.get('obsidian', '')
    m = re.search(r'"refresh_skipped"\s*:\s*(\d+)', ob)
    if not m:
        problems.append('자료 없음: refresh_skipped')
    elif int(m.group(1)) > 0:
        problems.append('refresh_skipped ' + m.group(1))
    sheet_text = raw.get('sheet', '')
    sheet_obj = _json(sheet_text)
    if sheet_obj is None or 'match' not in sheet_obj:
        problems.append('자료 없음: sheet match')
    elif sheet_obj['match'] is False:
        dry = raw.get('sheet_dry', '')
        dry_obj = next((_json(x.removeprefix('RESULT_JSON:')) for x in dry.splitlines() if x.startswith('RESULT_JSON:')), None)
        if isinstance(dry_obj, dict):
            send_n = int(dry_obj.get('videos_sent', 0)) + int(dry_obj.get('tips_sent', 0))
            db_n, sheet_n = sheet_obj.get('db', {}), sheet_obj.get('sheet', {})
            diff_n = sum(abs(int(db_n.get(k, 0)) - int(sheet_n.get(k, 0))) for k in set(db_n) | set(sheet_n))
            detail = f' (보낼 건수 {send_n} · 차이 {diff_n})'
        else:
            detail = ''
            problems.append('자료 없음: sheet_dry 보낼 건수')
        problems.append('시트 match false' + detail + ' · 직전 수동 반영분일 수 있음')
    _check_launch(raw.get('launchctl', []), problems)
    review_value = raw.get('skill_review')
    review = review_value if isinstance(review_value, dict) else {}
    rr = _json((review.get('result') or '').removeprefix('RESULT_JSON '))
    today_str = now.astimezone(KST).strftime('%Y%m%d')
    review_today = False
    if not review.get('mtime'):
        problems.append('자료 없음: skill-review mtime')
    try:
        review_today = dt.datetime.fromisoformat(review.get('mtime', '')).astimezone(KST).date() == now.astimezone(KST).date()
    except Exception:
        pass
    if review.get('mtime') and review_today and rr is None:
        problems.append('자료 없음: skill-review RESULT_JSON')
    elif review_today and rr is not None:
        if not rr.get('ok') and rr.get('error') != 'exists':
            problems.append('오늘 skill-review 실패: ' + str(rr.get('error') or 'ok=false')[:150])
    if slot.hour == 12:
        files = raw.get('proposals', [])
        if today_str + '.json' not in files:
            problems.append('오늘 Wiki 검토 제안 파일 없음(맥이 08:30에 잠들어 늦게 돌았을 수 있음)')
        elif rr is not None and review_today:
            observations.append(f"Wiki 검토 제안 {raw.get('proposal_count') or 0}건 · 오류 {rr.get('error') or 0}")
    # 출처 기준으로 재요약 / excludes / 등급 / 텔레그램을 관찰만 한다.
    for line in log.splitlines():
        if re.search(r'재요약:\s*\d+편', line):
            observations.append(line.strip())
        if 'not_ai_minor' in line or '🎚' in line:
            observations.append(line.strip())
        if '📮' in line and ('허용 밖' in line or '오류' in line):
            observations.append(line.strip())
    for row in (raw.get('excludes') if isinstance(raw.get('excludes'), list) else []):
        if len(row) >= 5:
            try:
                stamp = dt.datetime.fromisoformat(str(row[4]).replace('Z', '+00:00'))
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=dt.timezone.utc)
                age = now.astimezone(dt.timezone.utc) - stamp.astimezone(dt.timezone.utc)
                if dt.timedelta(0) <= age <= dt.timedelta(hours=6):
                    observations.append('새 exclude: ' + ' · '.join(x for x in (str(row[0] or ''), str(row[1] or ''), _plain(row[2]), _plain(row[3])) if x) + ' · 대표님 오판 여부 확인 필요')
            except Exception:
                pass
    for name in (raw.get('xp_open') if isinstance(raw.get('xp_open'), list) else []):
        if not name.startswith('XP-1103-C'):
            observations.append('열린 XP: ' + name)
    summ = f'저장 {saved if saved is not None else "?"} · Skip {skipped if skipped is not None else "?"} · 오류 {errors if errors is not None else "?"}'
    return {'verdict': 'warn' if problems else 'ok', 'slot': slot.strftime('%Y-%m-%d %H시'),
            'started_at': started.isoformat(timespec='seconds') if started else None,
            'summary': summ, 'problems': problems, 'observations': observations}


WHY_KO = {'promo_main': '판매 위주', 'generic': '일반론', 'not_ai': 'AI 와 무관'}


def _plain(value):
    """JSON 배열 문자열(제외 이유·토픽)을 읽을 수 있는 글로."""
    try:
        items = json.loads(value)
    except (TypeError, ValueError):
        return str(value or '')
    return ', '.join(WHY_KO.get(str(x), str(x)) for x in items) if isinstance(items, list) else str(value)


def _json(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        value = value.strip()
        if value.startswith('RESULT_JSON:'):
            value = value[len('RESULT_JSON:'):].strip()
        try:
            return json.loads(value)
        except Exception:
            return None
    return None


def _check_launch(lines, problems):
    found = {}
    for line in lines or []:
        cols = line.split()
        if len(cols) >= 3:
            found[cols[-1].removeprefix('com.irichgreen.')] = (cols[0], cols[1])
    for name in ('server', 'wiki-lan', 'ytsummarizer', 'wiki-ingest', 'log_rotate'):
        if name not in found:
            problems.append('launchd 목록에서 빠짐: ' + name)
        elif name in ('server', 'wiki-lan'):
            if found[name][0] in ('-', '0', ''):
                problems.append('launchd PID 없음: ' + name)
        elif found[name][1] != '0':
            problems.append(f'launchd 종료 코드 {name}: {found[name][1]}')


def report(result):
    out = [f"판정: {result['verdict']} · {result['slot']} · 시작 {result['started_at'] or '없음'}", result['summary']]
    out.extend('이상: ' + x for x in result['problems'])
    out.extend('관찰: ' + x for x in result['observations'])
    return '\n'.join(out)


def notify(text):
    sys.path.insert(0, str(ROOT / 'lib'))
    import env_util
    import skill_review
    env = env_util.load_env()
    token, chat = env.get('TELEGRAM_BOT_TOKEN'), env.get('TELEGRAM_CHAT_ID')
    if not token or not chat:
        return False
    return skill_review.send_telegram(token, chat, text)


def alarm_text(result):
    hh = result.get('slot', '실행')[-3:-1]
    return f"⚠️ [정시 실행 판정] {hh}시 확인 필요\n" + '\n'.join('- ' + x for x in result['problems']) + '\n' + result['summary'] + ('\n' + '\n'.join(result['observations']) if result['observations'] else '')


def notice_text(result):
    """warn 이면 경고 문구, ok 이고 새 exclude 가 있으면 안내 문구, 아니면 빈 문자열."""
    if result['verdict'] == 'warn':
        return alarm_text(result)
    rows = [x[len('새 exclude: '):].removesuffix(' · 대표님 오판 여부 확인 필요') for x in result['observations'] if x.startswith('새 exclude: ')]
    if not rows:
        return ''
    out = [f'ℹ️ [제외 판정] 새로 제외된 영상 {len(rows)}편 — 오판이면 알려 주세요']
    for row in rows:
        vid, _, rest = row.partition(' · ')
        out += [f'- {rest}', f'https://youtu.be/{vid}']
    return '\n'.join(out)


def crashed_text(code):
    return f'⚠️ [정시 실행 판정 실패] 판정 스크립트가 종료 코드 {code} 로 끝남'


def main(argv):
    args = dict(x.split('=', 1) for x in argv if '=' in x)
    dry = '--dry-run' in argv
    if '--crashed' in args:
        msg = crashed_text(args['--crashed'])
        print(msg)
        if dry:
            return 0
        try:
            if not notify(msg):
                return 1
        except Exception:
            return 1
        return 0
    try:
        from_raw = '--from-raw' in args
        if from_raw:
            raw = json.loads(Path(args['--from-raw']).read_text(encoding='utf-8'))
        else:
            raw = collect()
            if '--save-raw' in args:
                Path(args['--save-raw']).write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding='utf-8')
        result = judge(raw)
        if dry or from_raw:
            print(report(result))
            message = notice_text(result)
            if message:
                print('\n알림 미리보기:\n' + message)
            print('RESULT_JSON ' + json.dumps(result, ensure_ascii=False))
            return 0
        # 실행 시작/완료가 아직 안 보이면 항상 2분 뒤 한 번 확인한다.
        def waiting(raw_now, result_now):
            slot_start = dt.datetime.strptime(result_now['slot'], '%Y-%m-%d %H시').replace(tzinfo=KST)
            started = dt.datetime.fromisoformat(result_now['started_at']) if result_now['started_at'] else None
            return not re.search(r'완료!\s*저장', raw_now.get('log', '')) or started is None or started < slot_start
        if waiting(raw, result):
            time.sleep(120)
            raw = collect()
            result = judge(raw)
        tries = 0
        while raw.get('scheduler_alive') and tries < 10:
            time.sleep(120)
            raw = collect()
            result = judge(raw)
            tries += 1
        print(report(result))
        message = notice_text(result)
        print('RESULT_JSON ' + json.dumps(result, ensure_ascii=False))
        if message and not notify(message):
            return 1
        return 0
    except Exception as e:
        msg = f'⚠️ [정시 실행 판정 실패] {type(e).__name__}: {str(e)[:150]}'
        print(msg)
        try:
            return 0 if (dry or ('from_raw' in locals() and from_raw)) else (0 if notify(msg) else 1)
        except Exception:
            return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
