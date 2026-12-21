'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const { DatabaseSync } = require('node:sqlite');
const { parseFeed, listCandidates, runAutoCandidates } = require('../lib/auto_candidates');
const { openLibrary } = require('../lib/library');

const schema = fs.readFileSync(path.join(__dirname, '..', 'lib', 'library_schema.sql'), 'utf8');
const results = [];
function check(name, fn) {
  try { fn(); results.push({ name, ok: true }); }
  catch (e) { results.push({ name, ok: false, error: e.message }); }
}
function makeDb() {
  const db = new DatabaseSync(':memory:');
  db.exec(schema);
  return db;
}
function addVideos(db, channel, count = 3) {
  const insert = db.prepare(`INSERT INTO videos(record_id, video_id, title, channel, created_at, updated_at, grade)
    VALUES (?, ?, ?, ?, ?, ?, ?)`);
  for (let i = 0; i < count; i++) insert.run(`${channel}-${i}`, `${channel}video${i}`, `영상 ${i}`, channel, '2026-12-01', '2026-12-01', 'keep');
}
function fixture({ channels = ['Alpha'], feedById = {}, subscribedIds = null, oauthStatus = 200, content = {} } = {}) {
  const db = makeDb();
  for (const name of channels) addVideos(db, name);
  const apiCalls = [];
  const ytFetch = async query => {
    apiCalls.push(query);
    if (query.includes('part=snippet')) {
      const ids = new URLSearchParams(query.slice(query.indexOf('?') + 1)).get('id').split(',');
      return { items: ids.map(id => {
        const name = channels.find(channel => id.startsWith(channel)) || channels[0];
        return { id, snippet: { channelId: `UC${name}`, title: `영상 제목 ${id}`, channelTitle: name } };
      }) };
    }
    const ids = new URLSearchParams(query.slice(query.indexOf('?') + 1)).get('id').split(',');
    return { items: ids.map(id => ({ id, contentDetails: { duration: content[id] || 'PT4M' } })) };
  };
  let subscriptionCalls = 0;
  const oauth = { async listSubscriptions(pageToken) {
    subscriptionCalls++;
    if (oauthStatus !== 200) return { status: oauthStatus, data: { error: { errors: [{ reason: 'forbidden' }] } } };
    return { status: 200, data: { items: (subscribedIds || channels.map(x => `UC${x}`)).map(channelId => ({ snippet: { resourceId: { channelId } } })) } };
  } };
  const rssFetch = async url => {
    const id = new URL(url).searchParams.get('channel_id');
    return { status: 200, body: feedById[id] || '<feed></feed>' };
  };
  return { db, apiCalls, ytFetch, oauth, rssFetch, sleep: async () => {}, get subscriptionCalls() { return subscriptionCalls; } };
}
function xmlEntry({ videoId, channelId = 'UCAlpha', title = 'Title', description = '', published = '2026-12-12T00:00:00Z' }) {
  return `<entry><yt:videoId>${videoId}</yt:videoId><yt:channelId>${channelId}</yt:channelId><title>${title}</title><published>${published}</published><media:description>${description}</media:description></entry>`;
}
function run(f, extra = {}) {
  return runAutoCandidates({ ...f, ...extra, now: new Date('2026-12-13T00:00:00Z'), log: () => {} });
}

(async () => {
  check('RSS XML 엔티티 디코드와 NFC 정규화', () => {
    const [row] = parseFeed(xmlEntry({ videoId: 'nfc1', title: 'Cafe&#x301; &amp; tea', description: 'A &lt;b&gt;x&lt;/b&gt;' }));
    if (row.title !== 'Café & tea' || row.title !== row.title.normalize('NFC') || row.description !== 'A <b>x</b>') throw new Error(JSON.stringify(row));
  });

  {
    const entries = [
      xmlEntry({ videoId: 'new-long', title: '새 영상', description: '설명 &amp; 메모' }),
      xmlEntry({ videoId: 'already-video' }),
      xmlEntry({ videoId: 'already-candidate' }),
      xmlEntry({ videoId: 'too-old', published: '2026-12-05T23:59:59Z' }),
      xmlEntry({ videoId: 'short-180' }),
      xmlEntry({ videoId: 'short-90' }),
    ].join('');
    const f = fixture({ feedById: { UCAlpha: `<feed>${entries}</feed>` }, content: { 'short-180': 'PT3M', 'short-90': 'PT1M30S' } });
    f.db.prepare(`INSERT INTO videos(record_id, video_id, title, channel, created_at, updated_at) VALUES ('existing','already-video','기존','Alpha','x','x')`).run();
    f.db.prepare(`INSERT INTO auto_candidates(video_id, channel_id, found_at) VALUES ('already-candidate','UCAlpha','x')`).run();
    const result = await run(f);
    const rows = f.db.prepare('SELECT video_id, duration_sec, decision, score FROM auto_candidates ORDER BY video_id').all();
    check('7일 밖·중복·180초 이하 필터', () => {
      if (!result.ok || result.recorded !== 1 || rows.length !== 2 || rows[1].video_id !== 'new-long') throw new Error(JSON.stringify({ result, rows }));
      if (rows[1].duration_sec !== 240 || rows[1].decision !== 'recorded' || rows[1].score !== null) throw new Error(JSON.stringify(rows[1]));
    });
  }

  {
    const f = fixture();
    const first = await run(f);
    let rssCalls = 0;
    const second = await run({ ...f, rssFetch: async () => { rssCalls++; return { status: 200, body: '' }; } });
    check('같은 날 두 번째 호출은 skipped', () => {
      if (!first.ok || !second.skipped || rssCalls !== 0) throw new Error(JSON.stringify({ first, second, rssCalls }));
    });
  }

  {
    const f = fixture({ oauthStatus: 403 });
    f.db.prepare(`INSERT INTO auto_channels(channel_id, channel, saved_count, subscribed, updated_at) VALUES ('UCOLD','보존 채널',9,1,'old')`).run();
    const result = await run(f);
    const row = f.db.prepare("SELECT * FROM auto_channels WHERE channel_id='UCOLD'").get();
    check('403은 즉시 중단하고 기존 채널 지도를 유지', () => {
      if (result.ok || f.subscriptionCalls !== 1 || row.channel !== '보존 채널' || row.subscribed !== 1
        || f.db.prepare("SELECT value FROM meta WHERE key='auto_channels_refreshed_at'").get()) throw new Error(JSON.stringify({ result, row }));
    });
  }

  {
    const names = ['A', 'B', 'C', 'D', 'E', 'F'];
    const f = fixture({ channels: names });
    f.rssFetch = async () => ({ status: 404, body: '' });
    const result = await run(f);
    check('RSS 연속 실패 5채널에서 중단', () => {
      const marked = f.db.prepare("SELECT value FROM meta WHERE key='auto_candidates_last_day'").get();
      if (!result.ok || result.rss_fail !== 5 || result.rss_ok !== 0 || marked) throw new Error(JSON.stringify({ result, marked }));
    });
  }

  {
    const f = fixture();
    const delays = [];
    let calls = 0;
    f.rssFetch = async () => ({ status: ++calls < 4 ? (calls === 1 ? 429 : 503) : 200, body: '<feed></feed>' });
    f.sleep = async ms => { delays.push(ms); };
    await run(f);
    check('429·5xx는 2·4·8초 지수 백오프로 최대 3회 재시도', () => {
      if (calls !== 4 || delays.join(',') !== '2000,4000,8000') throw new Error(JSON.stringify({ calls, delays }));
    });
  }

  {
    const f = fixture({ subscribedIds: [] });
    const result = await run(f);
    const meta = f.db.prepare("SELECT value FROM meta WHERE key IN ('auto_channels_refreshed_at','auto_candidates_last_day')").all();
    const n = f.db.prepare('SELECT COUNT(*) AS n FROM auto_channels').get().n;
    check('구독 0건은 지도를 쓰지 않고 멈춤', () => {
      if (result.ok || meta.length || n) throw new Error(JSON.stringify({ result, meta, n }));
    });
  }

  {
    const f = fixture({ subscribedIds: ['UCOther'] });
    await run(f);
    const row = f.db.prepare("SELECT subscribed FROM auto_channels WHERE channel_id='UCAlpha'").get();
    check('구독 해제 채널은 subscribed=0', () => {
      if (!row || row.subscribed !== 0) throw new Error(JSON.stringify(row));
    });
  }

  {
    const f = fixture();
    f.oauth = { async listSubscriptions() { throw new Error('Token refresh failed: 401 {"error":"unauthorized_client"}'); } };
    const result = await run(f);
    let rssCalls = 0;
    const again = await run({ ...f, rssFetch: async () => { rssCalls++; return { status: 200, body: '' }; } });
    check('토큰 갱신 401은 인증 중단 · 그날 다시 요청하지 않음', () => {
      if (result.ok || !/인증/.test(result.error) || !again.skipped || rssCalls !== 0) throw new Error(JSON.stringify({ result, again }));
    });
  }

  {
    const f = fixture({ feedById: { UCAlpha: `<feed>${xmlEntry({ videoId: 'auth-x' })}</feed>` } });
    const base = f.ytFetch;
    f.ytFetch = async q => { if (q.includes('contentDetails')) throw new Error('YouTube API 오류 403: {"error":{}}'); return base(q); };
    const result = await run(f);
    const marked = f.db.prepare("SELECT value FROM meta WHERE key='auto_candidates_last_day'").get();
    check('videos.list 403은 인증 중단 · 그날 다시 요청하지 않음', () => {
      if (result.ok || !/인증/.test(result.error) || !marked) throw new Error(JSON.stringify({ result, marked }));
    });
  }

  {
    const f = fixture();
    await run(f);
    const row = f.db.prepare("SELECT channel FROM auto_channels WHERE channel_id='UCAlpha'").get();
    check('채널 이름은 영상 제목이 아니라 채널명', () => {
      if (!row || row.channel !== 'Alpha') throw new Error(JSON.stringify(row));
    });
  }

  {
    const f = fixture();
    const now = Date.now();
    const found = days => new Date(now - days * 86400000).toISOString();
    f.db.prepare(`INSERT INTO auto_channels(channel_id, channel, saved_count, subscribed, updated_at)
      VALUES ('UCAlpha','Alpha',3,1,'x')`).run();
    const insert = f.db.prepare(`INSERT INTO auto_candidates(video_id, channel_id, channel, title, published_at, duration_sec, found_at)
      VALUES (?, 'UCAlpha', 'Alpha', ?, ?, 240, ?)`);
    insert.run('recent-new', '새 영상', '2026-12-13T00:00:00.000Z', found(1));
    insert.run('recent-saved', '저장됨', '2026-12-12T00:00:00.000Z', found(2));
    insert.run('older-saved', '오래된 영상', '2026-11-20T00:00:00.000Z', found(20));
    f.db.prepare(`INSERT INTO videos(record_id, video_id, title, channel, created_at, updated_at)
      VALUES ('saved','recent-saved','저장됨','Alpha','2026-12-13T16:30:00.000Z','x'),
             ('old','older-saved','오래된 영상','Alpha','2026-12-10T00:00:00.000Z','x')`).run();
    const result = listCandidates(f.db, { days: 14, limit: 1 });
    check('days 필터·점수순 정렬·한도 전 전체 집계', () => {
      if (result.total !== 2 || result.in_library !== 1 || result.items.length !== 1 || result.items[0].video_id !== 'recent-new') throw new Error(JSON.stringify(result));
    });
    const saved = listCandidates(f.db, { days: 14 }).items.find(row => row.video_id === 'recent-saved');
    check('videos 조인·KST 저장일·채널 저장 건수', () => {
      if (!saved || saved.in_library !== true || saved.saved_date !== '2026-12-14' || saved.saved_count !== 3) throw new Error(JSON.stringify(saved));
    });
  }

  {
    const f = fixture();
    const now = Date.now();
    const ago = days => new Date(now - days * 86400000).toISOString();
    const cand = f.db.prepare(`INSERT INTO auto_candidates(video_id, channel_id, channel, title, published_at, duration_sec, found_at)
      VALUES (?, ?, ?, ?, ?, 240, ?)`);
    cand.run('a-new', 'UCA', 'ChA', 'a', ago(1), ago(1));
    cand.run('b-old', 'UCB', 'ChB', 'b', ago(5), ago(5));
    cand.run('c-new', 'UCC', 'ChC', 'c', ago(2), ago(1));
    cand.run('c-old', 'UCC', 'ChC', 'c2', ago(6), ago(1));
    const vid = f.db.prepare("INSERT INTO videos(record_id, video_id, title, channel, created_at, updated_at) VALUES (?,?,?,?,?,'x')");
    ['1', '2', '3'].forEach(n => vid.run('b' + n, 'bv' + n, 't', 'ChB', ago(10)));
    vid.run('a1', 'av1', 't', 'ChA', ago(10));
    vid.run('c1', 'cv1', 't', 'ChC', ago(10));
    vid.run('a0', 'av0', 't', 'ChA', ago(100));
    const all = listCandidates(f.db, { days: 14 });
    check('저장 많은 채널이 더 늦게 발견된 채널보다 위', () => {
      if (all.items[0].channel !== 'ChB' || all.items[0].recent_saved !== 3) throw new Error(JSON.stringify(all.items.map(x => [x.video_id, x.recent_saved])));
    });
    check('같은 수면 최근 올라온 것이 위', () => {
      const ids = all.items.map(x => x.video_id);
      if (ids.join() !== 'b-old,a-new,c-new,c-old') throw new Error(ids.join());
    });
    check('90일 전 저장은 세지 않음', () => {
      if (all.items.find(x => x.video_id === 'a-new').recent_saved !== 1) throw new Error('90일 밖 저장이 셈에 들어감');
    });
    check('limit 은 정렬 뒤에 걸림', () => {
      const one = listCandidates(f.db, { days: 14, limit: 1 });
      if (one.items.length !== 1 || one.items[0].video_id !== 'b-old' || one.total !== 4) throw new Error(JSON.stringify(one));
    });
  }

  check('openLibrary readOnly 연결에서 INSERT 차단', () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'wiki-auto-candidates-'));
    const dbPath = path.join(dir, 'library.db');
    const writable = new DatabaseSync(dbPath);
    writable.exec(schema);
    writable.close();
    const readOnly = openLibrary(dbPath, { readOnly: true });
    try {
      let rejected = false;
      try { readOnly.prepare("INSERT INTO meta(key, value) VALUES ('ro-test','x')").run(); } catch { rejected = true; }
      if (!rejected) throw new Error('INSERT가 성공했습니다');
    } finally {
      readOnly.close();
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  check('wiki_lan_server.js에 자동 후보 라우트 없음', () => {
    if (fs.readFileSync(path.join(__dirname, '..', 'wiki_lan_server.js'), 'utf8').includes('auto-candidates')) throw new Error('LAN 서버에 자동 후보 문자열이 있습니다');
  });

  for (const row of results) console.log(`${row.ok ? '✅' : '❌'} ${row.name}${row.ok ? '' : ` — ${row.error}`}`);
  const ok = results.filter(x => x.ok).length;
  console.log(`RESULT: ${ok}/${results.length} 통과`);
  process.exitCode = ok === results.length ? 0 : 1;
})();
