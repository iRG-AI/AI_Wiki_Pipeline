#!/usr/bin/env python3
"""오프라인 점수 비교와, PM 실행용 제목 임베딩 보고서 생성기."""

import argparse
import json
import math
import os
import sqlite3
import struct
import sys
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / 'data' / 'library.db'
INDEX_JSON = ROOT / 'wiki_index.json'
INDEX_VEC = ROOT / 'wiki_index.vec'
CACHE_PATH = ROOT / 'data' / 'auto_compare' / 'embeddings.json'
KST = timezone(timedelta(hours=9))
UTC = timezone.utc
DIM = 768


def parse_time(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def kst_date(value):
    return parse_time(value).astimezone(KST).date()


def nfc(value):
    return unicodedata.normalize('NFC', value or '')


def load_pool(conn, now=None):
    candidates = conn.execute('SELECT * FROM auto_candidates').fetchall()
    if not candidates:
        raise ValueError('auto_candidates 후보가 0건입니다.')
    t0 = min(parse_time(row['found_at']) for row in candidates)
    cut = (now or datetime.now(UTC)) - timedelta(hours=72)
    channel_map = {row['channel_id']: row['channel'] for row in conn.execute('SELECT channel_id, channel FROM auto_channels')}
    videos = {row['video_id']: dict(row) for row in conn.execute('SELECT video_id, title, channel, upload_date, created_at FROM videos WHERE video_id IS NOT NULL')}
    pool = {}
    for row in candidates:
        found = parse_time(row['found_at'])
        if found >= cut:
            continue
        video = videos.get(row['video_id'])
        pool[row['video_id']] = {
            'video_id': row['video_id'], 'title': row['title'] or (video and video['title']) or '',
            'channel': channel_map.get(row['channel_id']) or row['channel'] or '',
            'date': found.astimezone(KST).date().isoformat(), 'positive': bool(video), 'source': 'candidate',
        }
    candidate_ids = {row['video_id'] for row in candidates}
    eligible_channels = {nfc(row['channel']) for row in conn.execute('SELECT channel FROM auto_channels WHERE subscribed=1 AND saved_count>=3')}
    for video in videos.values():
        if video['video_id'] in candidate_ids or not video['created_at']:
            continue
        created = parse_time(video['created_at'])
        if not (t0 <= created < cut) or nfc(video['channel']) not in eligible_channels:
            continue
        if not video['upload_date']:
            continue
        try:
            delta = (created.astimezone(KST).date() - datetime.fromisoformat(video['upload_date']).date()).days
        except ValueError:
            continue
        if not 0 <= delta <= 7:
            continue
        pool[video['video_id']] = {
            'video_id': video['video_id'], 'title': video['title'], 'channel': video['channel'],
            'date': created.astimezone(KST).date().isoformat(), 'positive': True, 'source': 'early_saved',
        }
    return t0, cut, list(pool.values()), len(candidates) - sum(parse_time(row['found_at']) < cut for row in candidates)


def channel_scores(pool, conn, t0):
    start = t0 - timedelta(days=90)
    counts = defaultdict(int)
    for row in conn.execute('SELECT channel, created_at FROM videos'):
        saved = parse_time(row['created_at'])
        if start <= saved < t0:
            counts[nfc(row['channel'])] += 1
    denom = math.log1p(20)
    return {item['video_id']: min(1.0, math.log1p(counts[nfc(item['channel'])]) / denom) for item in pool}


def percentile_scores(values):
    ordered = sorted(values.items(), key=lambda pair: pair[1])
    result = {}
    i = 0
    while i < len(ordered):
        j = i + 1
        while j < len(ordered) and ordered[j][1] == ordered[i][1]:
            j += 1
        result_value = (i + j + 1) / (2 * len(ordered))
        for k in range(i, j):
            result[ordered[k][0]] = result_value
        i = j
    return result


def score_pool(pool, channel, content):
    contents = percentile_scores(content)
    scores = {}
    for item in pool:
        vid = item['video_id']
        item['channel_score'] = channel[vid]
        item['content_score'] = contents[vid]
        item['score'] = 0.3 * channel[vid] + 0.7 * contents[vid]
        item['final'] = item['score']
        scores[vid] = item['score']
    return scores


def metrics(pool, scores, n):
    days = defaultdict(list)
    for item in pool:
        days[item['date']].append(item)
    selected = correct = ceiling = random_expected = positives = 0
    per_day = []
    for day in sorted(days):
        rows = days[day]
        chosen = sorted(rows, key=lambda item: (-scores[item['video_id']], item['video_id']))[:n]
        hits = sum(item['positive'] for item in chosen)
        day_positive = sum(item['positive'] for item in rows)
        selected += len(chosen)
        correct += hits
        positives += day_positive
        ceiling += min(n, day_positive)
        random_expected += len(chosen) * day_positive / len(rows)
        per_day.append((day, len(chosen), hits, day_positive))
    return {
        'precision': correct / selected if selected else 0.0,
        'recall': correct / positives if positives else 0.0,
        'ceiling': ceiling / selected if selected else 0.0,
        'random': random_expected / selected if selected else 0.0,
        'selected': selected, 'correct': correct, 'positives': positives, 'days': per_day,
    }


def load_vectors(meta_path=INDEX_JSON, vec_path=INDEX_VEC):
    meta = json.loads(Path(meta_path).read_text(encoding='utf-8'))
    raw = Path(vec_path).read_bytes()
    row_bytes = DIM * 4
    if len(raw) != len(meta['notes']) * row_bytes:
        raise ValueError('wiki_index.vec 크기와 메타데이터가 맞지 않습니다.')
    vectors = {}
    for i, note in enumerate(meta['notes']):
        if note.get('kind') == 'video' and note.get('saved_date'):
            vectors[note['id']] = (note['saved_date'], note.get('title', ''), struct.unpack_from(f'<{DIM}f', raw, i * row_bytes))
    return vectors


def content_similarities(pool, embeddings, vectors, t0):
    reference = [vec for saved, _, vec in vectors.values() if saved and datetime.fromisoformat(saved).date() < t0.astimezone(KST).date()]
    if not reference:
        raise ValueError('T0 이전 저장일이 있는 video 인덱스 벡터가 없습니다.')
    result = {}
    for item in pool:
        query = embeddings[item['video_id']]['vec']
        top = sorted((sum(a * b for a, b in zip(query, vec)) for vec in reference), reverse=True)[:5]
        result[item['video_id']] = sum(top) / len(top)
    return result


def read_cache(path=CACHE_PATH):
    return json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).exists() else {}


def embed_missing(pool, cache_path=CACHE_PATH, dry_run=False):
    cache = read_cache(cache_path)
    titles = {item['video_id']: item['title'] for item in pool}
    by_title = {value['title']: value['vec'] for value in cache.values() if value.get('title') and value.get('vec')}
    title_to_ids = defaultdict(list)
    for vid, title in titles.items():
        if vid not in cache or cache[vid].get('title') != title:
            title_to_ids[title].append(vid)
    missing_titles = [title for title in title_to_ids if title not in by_title]
    print(f'임베딩 필요: {len(missing_titles)}건')
    if dry_run:
        return cache, len(missing_titles)
    if title_to_ids:
        if missing_titles:
            sys.path.insert(0, str(ROOT))
            import build_search_index
        for start in range(0, len(missing_titles), 50):
            batch = missing_titles[start:start + 50]
            vecs = build_search_index.batch_embed(batch)
            for title, vec in zip(batch, vecs):
                by_title[title] = vec
            for title, ids in title_to_ids.items():
                if title in by_title:
                    for vid in ids:
                        cache[vid] = {'title': title, 'vec': by_title[title]}
            Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
            tmp = str(cache_path) + '.tmp'
            Path(tmp).write_text(json.dumps(cache, ensure_ascii=False), encoding='utf-8')
            os.replace(tmp, cache_path)
        for title, ids in title_to_ids.items():
            if title in by_title:
                for vid in ids:
                    cache[vid] = {'title': title, 'vec': by_title[title]}
        Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
        tmp = str(cache_path) + '.tmp'
        Path(tmp).write_text(json.dumps(cache, ensure_ascii=False), encoding='utf-8')
        os.replace(tmp, cache_path)
    return cache, len(missing_titles)


def render_report(pool, scores, first_day, unknown, embedded):
    def cell(value):
        return str(value).replace('|', r'\|').replace('\n', ' ')

    positives = sum(item['positive'] for item in pool)
    candidate_positives = sum(item['positive'] and item['source'] == 'candidate' for item in pool)
    early_positives = sum(item['source'] == 'early_saved' for item in pool)
    lines = [f'# 자동 후보 1주 비교 보고서', '',
             f'- 기간: {min(item["date"] for item in pool)} ~ {max(item["date"] for item in pool)} (KST)',
             f'- pool: {len(pool)} · 정답: {positives} (후보 안 {candidate_positives} · 먼저 저장 {early_positives}) · 최근 미판정 후보 {unknown} · 이번 실행 임베딩 {embedded}',
             '', '| 기간 | 방식 | N | 고른 수 | 정답 | 정밀도 | 재현율 | 이론 최고 정밀도 | 무작위 기대 |', '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    names = [('final', '최종'), ('channel_score', '채널만'), ('content_score', '내용만')]
    windows = [('전체', pool), ('첫날 제외', [item for item in pool if item['date'] != first_day])]
    for window_name, rows in windows:
        for key, label in names:
            vals = {item['video_id']: item[key] for item in rows}
            for n in (5, 10, 20):
                m = metrics(rows, vals, n)
                lines.append(f'| {window_name} | {label} | {n} | {m["selected"]} | {m["correct"]} | {m["precision"]:.1%} | {m["recall"]:.1%} | {m["ceiling"]:.1%} | {m["random"]:.1%} |')
    lines += ['', '## 최종 점수 하루 10편 기준', '', '| 날짜 | 고른 것 | 맞은 것 | 정답 수 |', '|---|---:|---:|---:|']
    final10 = metrics(pool, scores, 10)
    for day, chosen, hits, day_positive in final10['days']:
        lines.append(f'| {day} | {chosen} | {hits} | {day_positive} |')
    lines += ['', '## 골랐지만 저장 안 한 것 (최종 점수 상위 30편)', '', '| 날짜 | 채널 | 제목 | 점수 | YouTube |', '|---|---|---|---:|---|']
    selected_items = []
    for day in sorted({item['date'] for item in pool}):
        daily = [item for item in pool if item['date'] == day]
        selected_items.extend(sorted(daily, key=lambda item: (-item['score'], item['video_id']))[:10])
    unselected = sorted((item for item in selected_items if not item['positive']), key=lambda item: (-item['score'], item['video_id']))[:30]
    for item in unselected:
        lines.append(f'| {item["date"]} | {cell(item["channel"])} | {cell(item["title"])} | {item["score"]:.3f} | https://youtu.be/{item["video_id"]} |')
    lines += ['', '## 저장했지만 못 고른 것', '', '| 날짜 | 채널 | 제목 | 점수 |', '|---|---|---|---:|']
    selected_ids = {item['video_id'] for day in final10['days'] for item in sorted([x for x in pool if x['date'] == day[0]], key=lambda x: (-x['score'], x['video_id']))[:10]}
    for item in sorted((item for item in pool if item['positive'] and item['video_id'] not in selected_ids), key=lambda item: (item['date'], item['video_id'])):
        lines.append(f'| {item["date"]} | {cell(item["channel"])} | {cell(item["title"])} | {item["score"]:.3f} |')
    lines += ['', '주의:', '- 저장 안 함이 곧 필요 없음은 아니다(못 보셨을 수 있다).', '- 제목만으로 잰 점수다.', '- 먼저 저장한 것의 길이와 구독 여부는 지금 기준이다.']
    return '\n'.join(lines) + '\n', final10


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if not DB_PATH.exists():
        print('장부 data/library.db 가 없습니다.', file=sys.stderr)
        return 1
    conn = sqlite3.connect(f'file:{DB_PATH}?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    try:
        t0, cut, pool, unknown = load_pool(conn)
        if not pool:
            raise ValueError('평가 pool 이 0건입니다.')
        channels = channel_scores(pool, conn, t0)
    except (ValueError, sqlite3.Error) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        conn.close()
    if args.dry_run:
        cache = read_cache()
        by_title = {value['title'] for value in cache.values() if value.get('title') and value.get('vec')}
        needed = len({item['title'] for item in pool if (item['video_id'] not in cache or cache[item['video_id']].get('title') != item['title']) and item['title'] not in by_title})
        print(f'pool={len(pool)} · embedding_needed={needed} · 네트워크 0 · 파일 쓰기 0')
        return 0
    cache, embedded = embed_missing(pool)
    vectors = load_vectors()
    content = content_similarities(pool, cache, vectors, t0)
    scores = score_pool(pool, channels, content)
    report, final10 = render_report(pool, scores, t0.astimezone(KST).date().isoformat(), unknown, embedded)
    report_dir = ROOT / 'data' / 'auto_compare'
    report_dir.mkdir(parents=True, exist_ok=True)
    path = report_dir / f'report-{datetime.now(KST):%Y%m%d}.md'
    path.write_text(report, encoding='utf-8')
    print(report, end='')
    print('RESULT_JSON ' + json.dumps({'pool': len(pool), 'positives': sum(item['positive'] for item in pool), 'embedded': embedded,
                                       'p10': final10['precision'], 'r10': final10['recall'], 'ceiling10': final10['ceiling'],
                                       'random10': final10['random'], 'report': str(path.relative_to(ROOT))}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
