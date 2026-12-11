// CONVOY state API — GET ?session=ID returns state, POST merges events/track/positions.
// State is stored as a single JSON blob per session: convoy/{session}.json
// Last-writer-wins per field group: events merged by id (never deleted), track appended, positions replaced.
import { put, list } from '@vercel/blob';

export const config = { runtime: 'nodejs' };

const MAX_TRACK = 5000; // cap stored track points per session
const MAX_EVENTS = 2000;

function json(res, status, obj) {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(JSON.stringify(obj));
}

async function readState(session) {
  try {
    // list() does NOT throw for a missing blob (returns empty blobs array) —
    // head() throws BlobNotFoundError which is unreliable to catch across runtimes.
    const listing = await list({ prefix: `convoy/${session}.json`, limit: 1 });
    if (!listing.blobs || listing.blobs.length === 0) return null;
    const r = await fetch(listing.blobs[0].url, { cache: 'no-store' });
    if (!r.ok) return null;
    return await r.json();
  } catch (e) {
    if (e && (e.name === 'BlobNotFoundError' || /not found|does not exist/i.test(String(e.message)))) return null;
    throw e;
  }
}

async function writeState(session, state) {
  // Trim caps (oldest dropped) — events list keeps count of total ever for reference
  if (state.track && state.track.length > MAX_TRACK) state.track = state.track.slice(-MAX_TRACK);
  if (state.events && state.events.length > MAX_EVENTS) state.events = state.events.slice(-MAX_EVENTS);
  state.totalEvents = Math.max(state.totalEvents || 0, (state.events || []).length);
  await put(`convoy/${session}.json`, JSON.stringify(state), {
    access: 'public',
    contentType: 'application/json; charset=utf-8',
    addRandomSuffix: false,
    allowOverwrite: true,
  });
}

export default async function handler(req, res) {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
  const session = (url.searchParams.get('session') || '').trim();
  if (!session || !/^[A-Za-z0-9_-]{4,64}$/.test(session)) {
    return json(res, 400, { error: 'bad session id' });
  }

  if (req.method === 'GET') {
    const state = await readState(session);
    return json(res, 200, state || { positions: {}, track: [], events: [], totalEvents: 0 });
  }

  if (req.method === 'POST') {
    let body;
    try {
      const raw = [];
      for await (const chunk of req) raw.push(chunk);
      body = JSON.parse(Buffer.concat(raw).toString('utf8'));
    } catch { return json(res, 400, { error: 'bad json' }); }

    const prev = (await readState(session)) || { positions: {}, track: [], events: [], totalEvents: 0 };

    // positions: replace per role
    if (body.position && body.position.role && Number.isFinite(body.position.lat) && Number.isFinite(body.position.lon)) {
      prev.positions = prev.positions || {};
      prev.positions[body.position.role] = {
        lat: body.position.lat, lon: body.position.lon,
        ts: body.position.ts || Date.now(),
        heading: Number.isFinite(body.position.heading) ? body.position.heading : null,
      };
    }

    // track: append deduped by ts+lat+lon
    if (Array.isArray(body.trackAppend)) {
      const seen = new Set((prev.track || []).map(p => `${p[0]}_${p[1]}_${p[2]}`));
      prev.track = prev.track || [];
      for (const p of body.trackAppend) {
        if (Array.isArray(p) && p.length >= 3 && Number.isFinite(p[0]) && Number.isFinite(p[1])) {
          const key = `${p[0]}_${p[1]}_${p[2]}`;
          if (!seen.has(key)) { prev.track.push([p[0], p[1], p[2]]); seen.add(key); }
        }
      }
    }

    // events: merge by id (idempotent, never deleted)
    if (Array.isArray(body.events)) {
      const map = new Map((prev.events || []).map(e => [e.id, e]));
      for (const e of body.events) {
        if (e && e.id && (e.type === 'removed' || e.type === 'installed')) {
          const existing = map.get(e.id);
          // if both removed+installed exist for same sign key, keep installed (closing semantic)
          if (existing && existing.type === 'installed' && e.type === 'removed') continue;
          map.set(e.id, { ...existing, ...e, ts: e.ts || (existing && existing.ts) || Date.now() });
        }
      }
      prev.events = [...map.values()].sort((a, b) => (a.ts || 0) - (b.ts || 0));
      prev.totalEvents = Math.max(prev.totalEvents || 0, prev.events.length);
    }

    await writeState(session, prev);
    return json(res, 200, prev);
  }

  return json(res, 405, { error: 'method not allowed' });
}
