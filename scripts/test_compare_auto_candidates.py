#!/usr/bin/env python3
"""자동 후보 비교기 오프라인 회귀 테스트."""

import contextlib
import hashlib
import io
import json
import math
import sqlite3
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
mod = types.ModuleType('compare_auto_candidates')
source = ROOT / 'scripts' / 'compare_auto_candidates.py'
mod.__file__ = str(source)
exec(compile(source.read_text(encoding='utf-8'), str(source), 'exec'), mod.__dict__)
results = []


def check(name, fn):
    try:
        fn()
        results.append((name, True, ''))
    except Exception as exc:
        results.append((name, False, repr(exc)))


def db_fixture():
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    db.executescript('''
        CREATE TABLE videos(video_id TEXT, title TEXT, channel TEXT, upload_date TEXT, created_at TEXT);
        CREATE TABLE auto_candidates(video_id TEXT, channel_id TEXT, channel TEXT, title TEXT, found_at TEXT);
        CREATE TABLE auto_channels(channel_id TEXT, channel TEXT, saved_count INTEGER, subscribed INTEGER);
    ''')
    db.execute("INSERT INTO auto_channels VALUES ('UC1','채널A',3,1)")
    db.execute("INSERT INTO auto_candidates VALUES ('cand','UC1','옛 이름','후보 제목','2026-12-01T00:00:00Z')")
    return db


def test_early_saved_pool():
    db = db_fixture()
    db.executemany('INSERT INTO videos VALUES (?,?,?,?,?)', [
        ('cand', '후보 저장', '채널A', '2026-11-30', '2026-12-01T01:00:00Z'),
        ('early', '먼저 저장', '채널A', '2026-12-03', '2026-12-05T00:00:00Z'),
        ('other', '다른 채널', '채널B', '2026-12-03', '2026-12-05T00:00:00Z'),
        ('lateupload', '오래된 업로드', '채널A', '2026-11-20', '2026-12-05T00:00:00Z'),
    ])
    _, _, pool, _ = mod.load_pool(db, datetime(2026, 12, 20, tzinfo=timezone.utc))
    by_id = {item['video_id']: item for item in pool}
    assert by_id['early']['positive'] and by_id['early']['source'] == 'early_saved'
    assert 'other' not in by_id and 'lateupload' not in by_id


def test_candidate_cut_boundary():
    db = db_fixture()
    now = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
    db.executemany('INSERT INTO auto_candidates VALUES (?,?,?,?,?)', [
        ('at71', 'UC1', '채널A', '71시간', (now - timedelta(hours=71)).isoformat()),
        ('at72', 'UC1', '채널A', '72시간', (now - timedelta(hours=72)).isoformat()),
        ('at73', 'UC1', '채널A', '73시간', (now - timedelta(hours=73)).isoformat()),
    ])
    _, _, pool, unknown = mod.load_pool(db, now)
    ids = {item['video_id'] for item in pool}
    assert 'at71' not in ids and 'at72' not in ids and 'at73' in ids and unknown == 2, (ids, unknown)


def test_channel_names():
    db = db_fixture()
    _, _, pool, _ = mod.load_pool(db, datetime(2026, 12, 20, tzinfo=timezone.utc))
    assert pool[0]['channel'] == '채널A'


def test_channel_score_window():
    db = db_fixture()
    t0 = datetime(2026, 3, 1, 12, tzinfo=timezone.utc)
    db.executemany('INSERT INTO videos VALUES (?,?,?,?,?)', [
        ('91d', '91일 전', '채널A', '2025-12-01', (t0 - timedelta(days=91)).isoformat()),
        ('90d', '90일 전', '채널A', '2025-12-02', (t0 - timedelta(days=90)).isoformat()),
        ('89d', '89일 전', '채널A', '2025-12-03', (t0 - timedelta(days=89)).isoformat()),
        ('after', 'T0 뒤', '채널A', '2026-03-02', (t0 + timedelta(seconds=1)).isoformat()),
    ])
    pool = [{'video_id': 'x', 'channel': '채널A'}]
    expected = math.log1p(2) / math.log1p(20)
    assert abs(mod.channel_scores(pool, db, t0)['x'] - expected) < 1e-12


def test_metrics_n2():
    pool = [
        {'video_id': 'a1', 'date': '2026-12-01', 'positive': True},
        {'video_id': 'a2', 'date': '2026-12-01', 'positive': False},
        {'video_id': 'a3', 'date': '2026-12-01', 'positive': False},
        {'video_id': 'b1', 'date': '2026-12-02', 'positive': True},
        {'video_id': 'b2', 'date': '2026-12-02', 'positive': True},
        {'video_id': 'b3', 'date': '2026-12-02', 'positive': False},
        {'video_id': 'b4', 'date': '2026-12-02', 'positive': False},
    ]
    scores = {'a1': 7, 'a2': 6, 'a3': 5, 'b1': 4, 'b3': 3, 'b2': 2, 'b4': 1}
    got = mod.metrics(pool, scores, 2)
    expected = {'precision': 0.5, 'recall': 2 / 3, 'ceiling': 0.75, 'random': 5 / 12}
    assert all(abs(got[key] - value) < 1e-12 for key, value in expected.items()), (got, expected)


def test_content_top5_cutoff():
    t0 = datetime(2026, 12, 10, 18, tzinfo=timezone.utc)  # KST 12/11
    basis = [1.0] + [0.0] * (mod.DIM - 1)
    vectors = {f'old{i}': ('2026-12-10', '', [value] + [0.0] * (mod.DIM - 1))
               for i, value in enumerate((0.1, 0.2, 0.3, 0.4, 0.5, 0.6))}
    vectors['same-day'] = ('2026-12-11', '', [0.99] + [0.0] * (mod.DIM - 1))
    vectors['after'] = ('2026-12-12', '', [0.98] + [0.0] * (mod.DIM - 1))
    pool = [{'video_id': 'q', 'title': 'query'}]
    got = mod.content_similarities(pool, {'q': {'title': 'query', 'vec': basis}}, vectors, t0)
    assert abs(got['q'] - 0.4) < 1e-12, got


def test_final_weight():
    pool = [{'video_id': 'x'}, {'video_id': 'y'}]
    scores = mod.score_pool(pool, {'x': 1.0, 'y': 0.0}, {'x': 0.0, 'y': 1.0})
    for item in pool:
        expected = 0.3 * item['channel_score'] + 0.7 * item['content_score']
        assert abs(scores[item['video_id']] - expected) < 1e-12, (item, scores)


def test_saved_boundaries_and_kst_dates():
    db = db_fixture()
    db.executemany('INSERT INTO videos VALUES (?,?,?,?,?)', [
        ('t0', 'T0', '채널A', '2026-12-01', '2026-12-01T00:00:00Z'),
        ('before', 'T0 직전', '채널A', '2026-11-30', '2026-11-30T23:59:59Z'),
        ('cut', 'CUT', '채널A', '2026-12-20', '2026-12-21T00:00:00Z'),
        ('after-cut', 'CUT 직후', '채널A', '2026-12-20', '2026-12-21T00:00:01Z'),
    ])
    db.executemany('INSERT INTO auto_candidates VALUES (?,?,?,?,?)', [
        ('midnight-before', 'UC1', '채널A', '자정 전', '2026-12-20T14:59:59Z'),
        ('midnight-at', 'UC1', '채널A', '자정', '2026-12-20T15:00:00Z'),
    ])
    _, _, pool, _ = mod.load_pool(db, datetime(2026, 12, 24, tzinfo=timezone.utc))
    by_id = {item['video_id']: item for item in pool}
    assert 't0' in by_id and 'before' not in by_id and 'cut' not in by_id and 'after-cut' not in by_id, by_id
    assert by_id['midnight-before']['date'] == '2026-12-20'
    assert by_id['midnight-at']['date'] == '2026-12-21'


def test_cache_reuse_and_title_change():
    calls = []
    fake = types.SimpleNamespace(batch_embed=lambda titles: (calls.append(list(titles)) or [[1.0] * mod.DIM for _ in titles]))
    sys.modules['build_search_index'] = fake
    try:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'embeddings.json'
            pool = [{'video_id': 'a', 'title': 'A'}, {'video_id': 'b', 'title': 'B'}, {'video_id': 'c', 'title': 'B'}]
            mod.embed_missing(pool, path)
            assert calls == [['A', 'B']]
            mod.embed_missing(pool, path)
            assert calls == [['A', 'B']]
            pool[0]['title'] = 'A changed'
            mod.embed_missing(pool, path)
            assert calls[-1] == ['A changed']
            assert not Path(str(path) + '.tmp').exists()
    finally:
        sys.modules.pop('build_search_index', None)


def test_main_dry_run_is_read_only():
    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / 'library.db'
        conn = sqlite3.connect(db_path)
        conn.executescript('''CREATE TABLE videos(video_id TEXT, title TEXT, channel TEXT, upload_date TEXT, created_at TEXT);
            CREATE TABLE auto_candidates(video_id TEXT, channel_id TEXT, channel TEXT, title TEXT, found_at TEXT);
            CREATE TABLE auto_channels(channel_id TEXT, channel TEXT, saved_count INTEGER, subscribed INTEGER);
            INSERT INTO auto_channels VALUES('UC1','채널A',3,1);
            INSERT INTO auto_candidates VALUES('x','UC1','채널A','제목','2026-12-01T00:00:00Z');''')
        conn.close()
        cache_path = Path(td) / 'new' / 'embeddings.json'
        report_dir = Path(td) / 'data' / 'auto_compare'
        before = hashlib.sha256(db_path.read_bytes()).digest()
        real_connect = mod.sqlite3.connect
        addresses = []
        calls = []
        mod.ROOT, mod.DB_PATH, mod.CACHE_PATH = Path(td), db_path, cache_path
        mod.sqlite3.connect = lambda address, **kwargs: (addresses.append((address, kwargs)) or real_connect(address, **kwargs))
        sys.modules['build_search_index'] = types.SimpleNamespace(batch_embed=lambda titles: calls.append(titles))
        old_argv = sys.argv
        try:
            sys.argv = ['compare_auto_candidates.py', '--dry-run']
            with contextlib.redirect_stdout(io.StringIO()):
                assert mod.main() == 0
        finally:
            sys.argv = old_argv
            mod.sqlite3.connect = real_connect
            sys.modules.pop('build_search_index', None)
        assert len(addresses) == 1 and 'mode=ro' in addresses[0][0] and addresses[0][1].get('uri') is True
        assert not calls and not cache_path.exists() and not cache_path.parent.exists() and not report_dir.exists()
        assert hashlib.sha256(db_path.read_bytes()).digest() == before


def test_partial_cache_survives_second_batch_failure():
    calls = []
    def batch_embed(titles):
        calls.append(len(titles))
        if len(calls) == 2:
            raise SystemExit(1)
        return [[1.0] * mod.DIM for _ in titles]
    sys.modules['build_search_index'] = types.SimpleNamespace(batch_embed=batch_embed)
    try:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'embeddings.json'
            pool = [{'video_id': f'v{i:02}', 'title': f'title {i:02}'} for i in range(51)]
            try:
                mod.embed_missing(pool, path)
            except SystemExit:
                pass
            else:
                raise AssertionError('둘째 batch SystemExit가 전달되지 않았습니다')
            cache = json.loads(path.read_text(encoding='utf-8'))
            assert calls == [50, 1] and len(cache) == 50
    finally:
        sys.modules.pop('build_search_index', None)


def report_fixture():
    pool = []
    for i in range(9):
        pool.append({'video_id': f'p{i}', 'date': '2026-12-01', 'positive': True,
                     'channel': 'saved', 'title': f'saved {i}', 'score': 1 - i * 0.08})
    pool.extend([
        {'video_id': 'chosen-no', 'date': '2026-12-01', 'positive': False,
         'channel': 'chosen|channel', 'title': 'chosen|title', 'score': 0.15},
        {'video_id': 'not-chosen-no', 'date': '2026-12-01', 'positive': False,
         'channel': 'skip', 'title': 'skip', 'score': 0.10},
        {'video_id': 'missed-yes', 'date': '2026-12-01', 'positive': True,
         'channel': 'missed|channel', 'title': 'missed|title', 'score': 0.05},
    ])
    for item in pool:
        item['channel_score'] = item['content_score'] = item['final'] = item['score']
        item['source'] = 'candidate' if item['positive'] else 'candidate'
    return pool, {item['video_id']: item['score'] for item in pool}


def test_report_selected_unsaved_and_escaping():
    pool, scores = report_fixture()
    report, _ = mod.render_report(pool, scores, '2026-12-01', 0, 0)
    selected = report.split('## 골랐지만 저장 안 한 것', 1)[1].split('## 저장했지만 못 고른 것', 1)[0]
    assert 'chosen-no' in selected and 'not-chosen-no' not in selected
    assert 'saved 0' not in selected
    assert r'chosen\|channel' in selected and r'chosen\|title' in selected


def test_report_saved_unselected_and_escaping():
    pool, scores = report_fixture()
    report, _ = mod.render_report(pool, scores, '2026-12-01', 0, 0)
    unselected = report.split('## 저장했지만 못 고른 것', 1)[1].split('주의:', 1)[0]
    assert 'missed-yes' not in unselected  # video_id is intentionally not a report column
    assert r'missed\|channel' in unselected and r'missed\|title' in unselected


tests = [
    ('먼저 저장 pool 조건', test_early_saved_pool),
    ('71·73시간 후보 경계', test_candidate_cut_boundary),
    ('채널 이름 최신값', test_channel_names),
    ('90일 채널 점수 창 및 91일 제외', test_channel_score_window),
    ('N=2 지표 손계산', test_metrics_n2),
    ('내용 상위 5개 및 T0 날짜 cutoff', test_content_top5_cutoff),
    ('최종 점수 가중치 0.3·0.7', test_final_weight),
    ('T0·CUT 저장 경계와 KST 날짜', test_saved_boundaries_and_kst_dates),
    ('캐시 재사용·제목 변경·중복 제목', test_cache_reuse_and_title_change),
    ('main dry-run 읽기 전용·무쓰기·해시', test_main_dry_run_is_read_only),
    ('둘째 batch 실패 뒤 앞 50건 보존', test_partial_cache_survives_second_batch_failure),
    ('선택한 미저장 보고서와 pipe escape', test_report_selected_unsaved_and_escaping),
    ('저장했지만 미선택 보고서와 pipe escape', test_report_saved_unselected_and_escaping),
]
for name, fn in tests:
    check(name, fn)

for name, ok, error in results:
    print(f'{"✅" if ok else "❌"} {name}' + (f' — {error}' if error else ''))
print(f'RESULT: {sum(ok for _, ok, _ in results)}/{len(results)} 통과')
sys.exit(0 if all(ok for _, ok, _ in results) else 1)
