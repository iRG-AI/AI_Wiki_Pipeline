'use strict';

const MODE = 'record'; // 다른 값은 아직 없음 — 실제 추가는 다음 지시서

const DAY_MS = 24 * 60 * 60 * 1000;
const REFRESH_DAYS = 7;
const RSS_MAX_ATTEMPTS = 4;
const RSS_BACKOFF_MS = [2000, 4000, 8000];

const nfc = (value) => String(value || '').normalize('NFC');
const isoNow = () => new Date().toISOString();
const kstDay = (date = new Date()) => new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
}).format(date);

function logLine(log, result, fresh = 0) {
  log(`🤖 자동 후보: 채널 ${result.channels} · RSS 성공 ${result.rss_ok}/실패 ${result.rss_fail} · 새 영상 ${fresh} · 기록 ${result.recorded} (API 유닛 ${result.units})`);
}

function decodeXml(value) {
  return nfc(String(value || '').replace(/^\s*<!\[CDATA\[([\s\S]*?)\]\]>\s*$/, '$1')
    .replace(/&#x([\da-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16)))
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(parseInt(n, 10)))
    .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"')
    .replace(/&apos;|&#39;/g, "'").replace(/&amp;/g, '&'));
}

function xmlText(xml, tag) {
  const escaped = tag.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = xml.match(new RegExp(`<${escaped}(?:\\s[^>]*)?>([\\s\\S]*?)<\\/${escaped}\\s*>`, 'i'));
  return match ? decodeXml(match[1].trim()) : '';
}

function parseFeed(xml) {
  const rows = [];
  for (const match of String(xml || '').matchAll(/<entry\b[^>]*>([\s\S]*?)<\/entry\s*>/gi)) {
    const entry = match[1];
    const item = {
      video_id: xmlText(entry, 'yt:videoId'),
      title: xmlText(entry, 'title'),
      published_at: xmlText(entry, 'published'),
      channel_id: xmlText(entry, 'yt:channelId'),
      description: xmlText(entry, 'media:description'),
    };
    if (item.video_id && item.channel_id) rows.push(item);
  }
  return rows;
}

function durationSeconds(value) {
  const m = String(value || '').match(/^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$/);
  if (!m) return null;
  return (Number(m[1] || 0) * 86400) + (Number(m[2] || 0) * 3600)
    + (Number(m[3] || 0) * 60) + Number(m[4] || 0);
}

function isAuthError(errorOrResponse) {
  const status = Number(errorOrResponse?.status || errorOrResponse?.code || 0);
  const reason = errorOrResponse?.reason || errorOrResponse?.data?.error?.errors?.[0]?.reason || '';
  const message = String(errorOrResponse?.message || errorOrResponse || '');
  return status === 401 || status === 403 || reason === 'invalid_grant'
    || /invalid_grant|Token refresh failed:\s*(?:401|403)\b|YouTube API 오류\s+(?:401|403)\b|HTTP\s+(?:401|403)\b/i.test(message);
}

function apiReason(response) {
  return response?.data?.error?.errors?.[0]?.reason || response?.data?.error?.status || '';
}

async function defaultRssFetch(url, timeoutMs = 15000) {
  const response = await fetch(url, { signal: AbortSignal.timeout(timeoutMs) });
  return { status: response.status, body: await response.text() };
}

function wait(ms) { return new Promise(resolve => setTimeout(resolve, ms)); }

function getMeta(db, key) {
  return db.prepare('SELECT value FROM meta WHERE key = ?').get(key)?.value || null;
}

function setMeta(db, key, value) {
  db.prepare('INSERT INTO meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value').run(key, value);
}

function channelCandidates(db) {
  const byChannel = new Map();
  for (const row of db.prepare("SELECT channel, video_id FROM videos WHERE grade IS NOT 'exclude'").all()) {
    const channel = nfc(row.channel).trim();
    if (!channel) continue;
    const item = byChannel.get(channel) || { channel, saved_count: 0, video_ids: [] };
    item.saved_count += 1;
    if (row.video_id) item.video_ids.push(row.video_id);
    byChannel.set(channel, item);
  }
  return [...byChannel.values()].filter(x => x.saved_count >= 3 && x.video_ids.length)
    .map(x => ({ ...x, video_id: x.video_ids.sort()[0] }));
}

async function requestApi(ytFetch, path, units) {
  units.value += 1;
  return ytFetch(path);
}

async function refreshChannels(db, { ytFetch, oauth, units, now, log }) {
  const refreshedAt = getMeta(db, 'auto_channels_refreshed_at');
  if (refreshedAt && Number.isFinite(Date.parse(refreshedAt))
    && (now.getTime() - Date.parse(refreshedAt)) < REFRESH_DAYS * DAY_MS) return { refreshed: false };

  const candidates = channelCandidates(db);
  const channelInfo = new Map();
  try {
    for (let i = 0; i < candidates.length; i += 50) {
      const batch = candidates.slice(i, i + 50);
      const data = await requestApi(ytFetch,
        `videos?part=snippet&id=${batch.map(x => encodeURIComponent(x.video_id)).join(',')}`, units);
      for (const row of data.items || []) {
        const id = row.snippet?.channelId;
        const candidate = batch.find(x => x.video_id === row.id);
        if (id && candidate) channelInfo.set(id, { channel_id: id, channel: nfc(row.snippet.channelTitle || candidate.channel), saved_count: candidate.saved_count });
      }
    }

    const subscribed = new Set();
    let pageToken = '';
    for (let page = 0; page < 30; page++) {
      const res = await oauth.listSubscriptions(pageToken);
      units.value += 1;
      if (res.status !== 200) {
        const err = new Error(`subscriptions.list HTTP ${res.status} ${apiReason(res)}`);
        err.status = res.status;
        err.reason = apiReason(res);
        throw err;
      }
      for (const item of res.data?.items || []) {
        const id = item.snippet?.resourceId?.channelId;
        if (id) subscribed.add(id);
      }
      pageToken = res.data?.nextPageToken || '';
      if (!pageToken) break;
    }

    // 0건은 계정 불일치(다른 채널로 발급한 토큰)일 때의 모양 — 지도를 비우지 않고 멈춘다(fail-closed)
    if (!subscribed.size) throw new Error('subscriptions.list 0건 — 계정 불일치 의심, 채널 지도 유지');
    const timestamp = now.toISOString();
    db.exec('BEGIN');
    try {
      db.prepare('UPDATE auto_channels SET subscribed = 0, updated_at = ?').run(timestamp);
      const upsert = db.prepare(`INSERT INTO auto_channels(channel_id, channel, saved_count, subscribed, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(channel_id) DO UPDATE SET channel=excluded.channel, saved_count=excluded.saved_count,
          subscribed=excluded.subscribed, updated_at=excluded.updated_at`);
      for (const row of channelInfo.values()) {
        upsert.run(row.channel_id, row.channel, row.saved_count, subscribed.has(row.channel_id) ? 1 : 0, timestamp);
      }
      setMeta(db, 'auto_channels_refreshed_at', timestamp);
      db.exec('COMMIT');
    } catch (error) {
      try { db.exec('ROLLBACK'); } catch {}
      throw error;
    }
    return { refreshed: true };
  } catch (error) {
    if (isAuthError(error)) {
      log('⚠️ 자동 후보: 인증 오류로 중단');
      return { fatal: true, error: String(error.message || error) };
    }
    throw error;
  }
}

async function fetchRss(url, rssFetch, sleep) {
  for (let attempt = 0; attempt < RSS_MAX_ATTEMPTS; attempt++) {
    let response;
    try {
      response = await rssFetch(url, 15000);
    } catch (error) {
      if (attempt < RSS_MAX_ATTEMPTS - 1) { await sleep(RSS_BACKOFF_MS[attempt]); continue; }
      throw error;
    }
    if (response.status === 200) return response.body;
    if (response.status !== 429 && response.status < 500) {
      const error = new Error(`RSS HTTP ${response.status}`);
      error.status = response.status;
      throw error;
    }
    if (attempt === RSS_MAX_ATTEMPTS - 1) throw new Error(`RSS HTTP ${response.status}`);
    await sleep(RSS_BACKOFF_MS[attempt]);
  }
}

function existingIds(db, table) {
  return new Set(db.prepare(`SELECT video_id FROM ${table}`).all().map(x => x.video_id));
}

function listCandidates(db, { days = 14, limit = 1000 } = {}) {
  const cutoff = new Date(Date.now() - days * DAY_MS).toISOString();
  const counts = db.prepare(`SELECT COUNT(*) AS total,
      SUM(CASE WHEN v.video_id IS NOT NULL THEN 1 ELSE 0 END) AS in_library
    FROM auto_candidates c LEFT JOIN videos v ON v.video_id = c.video_id
    WHERE c.found_at >= ?`).get(cutoff);
  const rows = db.prepare(`SELECT c.video_id, c.title, COALESCE(ch.channel, c.channel) AS channel, ch.saved_count,
      c.published_at, c.duration_sec, c.found_at, c.decision,
      CASE WHEN v.video_id IS NOT NULL THEN 1 ELSE 0 END AS in_library,
      CASE WHEN v.created_at IS NOT NULL THEN date(v.created_at, '+9 hours') END AS saved_date
    FROM auto_candidates c
    LEFT JOIN auto_channels ch ON ch.channel_id = c.channel_id
    LEFT JOIN videos v ON v.video_id = c.video_id
    WHERE c.found_at >= ?
    ORDER BY c.found_at DESC`).all(cutoff);
  const since = new Date(Date.now() - 90 * DAY_MS).toISOString();
  const saved = new Map();
  for (const v of db.prepare('SELECT channel FROM videos WHERE created_at >= ?').all(since)) {
    const key = nfc(v.channel);
    saved.set(key, (saved.get(key) || 0) + 1);
  }
  rows.forEach(row => { row.recent_saved = saved.get(nfc(row.channel)) || 0; });
  rows.sort((a, b) => b.recent_saved - a.recent_saved || String(b.published_at).localeCompare(String(a.published_at)));
  rows.splice(limit);
  return {
    days,
    total: Number(counts.total || 0),
    in_library: Number(counts.in_library || 0),
    items: rows.map(row => ({
      ...row,
      title: nfc(row.title),
      channel: nfc(row.channel),
      in_library: Boolean(row.in_library),
    })),
  };
}

async function runAutoCandidates(options = {}) {
  const log = options.log || console.log;
  const result = { ok: false, skipped: false, channels: 0, rss_ok: 0, rss_fail: 0, recorded: 0, units: 0, error: '' };
  const units = { value: 0 };
  let db = options.db;
  let shouldClose = false;
  try {
    if (!db) {
      db = options.openLibrary ? options.openLibrary() : require('./library').openLibrary();
      shouldClose = true;
    }
    if (MODE !== 'record') throw new Error(`지원하지 않는 자동 후보 모드: ${MODE}`);
    const now = options.now ? new Date(options.now) : new Date();
    const today = kstDay(now);
    if (getMeta(db, 'auto_candidates_last_day') === today) {
      result.ok = true;
      result.skipped = true;
      log(`ℹ️ 자동 후보: 오늘(${today}) 이미 실행되어 건너뜀`);
      return result;
    }

    const ytFetch = options.ytFetch;
    const oauth = options.oauth;
    const rssFetch = options.rssFetch || defaultRssFetch;
    const sleep = options.sleep || wait;
    if (typeof ytFetch !== 'function') throw new Error('ytFetch가 필요합니다');
    result.channels = db.prepare('SELECT COUNT(*) AS n FROM auto_channels WHERE subscribed=1 AND saved_count>=3').get().n;

    if (!oauth || typeof oauth.listSubscriptions !== 'function') throw new Error('OAuth listSubscriptions가 필요합니다');
    const refreshed = await refreshChannels(db, { ytFetch, oauth, units, now, log });
    result.units = units.value;
    if (refreshed.fatal) {
      result.error = `인증 오류: ${refreshed.error}`;
      setMeta(db, 'auto_candidates_last_day', today);   // 인증 실패는 그날 다시 요청하지 않는다(보안 원칙 1)
      logLine(log, result);
      return result;
    }

    const channels = db.prepare('SELECT channel_id, channel FROM auto_channels WHERE subscribed=1 AND saved_count>=3 ORDER BY channel_id').all();
    result.channels = channels.length;
    const knownVideoIds = existingIds(db, 'videos');
    const knownCandidateIds = existingIds(db, 'auto_candidates');
    const cutoff = now.getTime() - 7 * DAY_MS;
    const fresh = [];
    let consecutiveFailures = 0;
    let stoppedEarly = false;

    for (let i = 0; i < channels.length; i++) {
      if (i > 0) await sleep(1000);
      const channel = channels[i];
      const url = `https://www.youtube.com/feeds/videos.xml?channel_id=${encodeURIComponent(channel.channel_id)}`;
      try {
        const xml = await fetchRss(url, rssFetch, sleep);
        result.rss_ok += 1;
        consecutiveFailures = 0;
        for (const item of parseFeed(xml)) {
          const published = Date.parse(item.published_at);
          if (!Number.isFinite(published) || published < cutoff || published > now.getTime()) continue;
          if (knownVideoIds.has(item.video_id) || knownCandidateIds.has(item.video_id)) continue;
          fresh.push({ ...item, channel: channel.channel });
          knownCandidateIds.add(item.video_id);
        }
      } catch (error) {
        result.rss_fail += 1;
        consecutiveFailures += 1;
        if (consecutiveFailures >= 5) {
          log(`⚠️ 자동 후보: RSS 연속 실패 ${consecutiveFailures}채널 — 수집 중단`);
          stoppedEarly = true;
          break;
        }
      }
    }

    const eligible = [];
    for (let i = 0; i < fresh.length; i += 50) {
      const batch = fresh.slice(i, i + 50);
      const data = await requestApi(ytFetch,
        `videos?part=contentDetails&id=${batch.map(x => encodeURIComponent(x.video_id)).join(',')}`, units);
      const durations = new Map((data.items || []).map(x => [x.id, durationSeconds(x.contentDetails?.duration)]));
      for (const item of batch) {
        const duration = durations.get(item.video_id);
        if (duration !== null && duration !== undefined && duration > 180) eligible.push({ ...item, duration_sec: duration });
      }
    }

    const insert = db.prepare(`INSERT OR IGNORE INTO auto_candidates
      (video_id, channel_id, channel, title, description, published_at, duration_sec, found_at, score, decision)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, 'recorded')`);
    db.exec('BEGIN');
    try {
      for (const item of eligible) {
        const info = insert.run(item.video_id, item.channel_id, item.channel, item.title,
          item.description, item.published_at, item.duration_sec, now.toISOString());
        result.recorded += Number(info.changes || 0);
      }
      if (!stoppedEarly) setMeta(db, 'auto_candidates_last_day', today);
      db.exec('COMMIT');
    } catch (error) {
      try { db.exec('ROLLBACK'); } catch {}
      throw error;
    }

    result.ok = true;
    result.units = units.value;
    logLine(log, result, fresh.length);
    return result;
  } catch (error) {
    result.error = String(error?.message || error);
    result.units = units.value;
    if (isAuthError(error)) {
      result.error = `인증 오류: ${result.error}`;
      try { setMeta(db, 'auto_candidates_last_day', kstDay(options.now ? new Date(options.now) : new Date())); } catch {}
    }
    log(`⚠️ 자동 후보 오류: ${result.error}`);
    logLine(log, result);
    return result;
  } finally {
    if (shouldClose && db) { try { db.close(); } catch {} }
  }
}

module.exports = { MODE, decodeXml, parseFeed, durationSeconds, listCandidates, runAutoCandidates };
