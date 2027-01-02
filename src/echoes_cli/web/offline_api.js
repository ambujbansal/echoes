/**
 * Offline/local API for the Echoes web UI.
 *
 * Used by the Android APK (file:// assets) and by static/offline browser use.
 * Implements the same /api/* contract as echoes_cli.server so app.js works unchanged.
 *
 * This is a small JS port of the deterministic core rules (packs, state, unlocks,
 * flow). It intentionally mirrors the Python behavior for the bundled pilot content.
 */
(() => {
  const ENABLED = location.protocol === 'file:' || new URLSearchParams(location.search).get('offline') === '1' || window.ECHOES_OFFLINE === true;
  if (!ENABLED) return;

  const STORAGE_PREFIX = 'echoes_save:';
  const ACTIVE_PACK_KEY = 'echoes_active_pack_id';
  const STORY_MODE_KEY = 'echoes_story_mode_default'; // not used as source of truth; per-save

  const TONE_LABELS = { comfort: 'Comfort', confront: 'Confront', silence: 'Silence' };
  const FLAG_LABELS = {
    act1_soft: 'You answered Mara gently at the clock',
    act1_probe: 'You pressed Mara for names at the clock',
    act1_withhold: 'You kept quiet and let Mara keep talking',
    tomas_mentioned: 'Tomas is connected to the cinema ticket',
    note_for_tomas: 'Mara hid a note under the bridge for Tomas',
    two_tickets: 'Mara bought two tickets off Old Harbor',
    act1_complete_care: "You promised to follow Mara's map key with care",
    act1_complete_truth: 'You promised to uncover what happened to Mara',
    act2_preserve: 'You chose to keep the hidden archive safe',
    act2_expose: 'You chose to bring the truth into the open',
    act2_escape: 'You chose to help the sender disappear',
    finale_preserve: "You protected the archive's secret in the finale",
    finale_expose: 'You exposed the full truth in the finale',
    finale_escape: 'You helped the sender let go in the finale',
    pv_signal_noted: "You logged the harbor bell's wrong-time signal",
    pv_mara_initials: "You found Mara's initials on the ferry ticket",
    af_moon_key: 'You tied the locker key to Platform Zero',
    af_key_for_finder: 'You left the key for whoever finds the phone next',
    af_waving_window: 'You saw someone waving from the moving train',
  };

  function labelForFlag(flag) {
    return FLAG_LABELS[flag] || flag.replace(/[_-]+/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
  }

  function defaultReply(tone) {
    if (tone === 'comfort') return '...thank you. I needed to hear that before the line fades.';
    if (tone === 'confront') return 'You want the truth. Fine - listen closely to what comes next.';
    if (tone === 'silence') return 'The line stays open. Maybe silence is an answer too.';
    return 'The signal crackles, but the message is gone.';
  }

  function haversineM(lat1, lon1, lat2, lon2) {
    const r = 6371000.0;
    const toRad = d => d * Math.PI / 180;
    const dlat = toRad(lat2 - lat1);
    const dlon = toRad(lon2 - lon1);
    const a = Math.sin(dlat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dlon / 2) ** 2;
    return 2 * r * Math.asin(Math.sqrt(a));
  }

  function defaultState() {
    return {
      save_version: 1,
      current_day_index: 1,
      completed_echoes: [],
      unlocked_echoes: {},
      tone_history: [],
      flags: {},
      tokens: [],
      full_game_unlocked: false,
      last_completed_at: null,
      story_mode: false,
    };
  }

  function loadState(packId) {
    try {
      const raw = localStorage.getItem(STORAGE_PREFIX + packId);
      if (!raw) return defaultState();
      const obj = JSON.parse(raw);
      return { ...defaultState(), ...obj, flags: obj.flags || {}, unlocked_echoes: obj.unlocked_echoes || {}, completed_echoes: obj.completed_echoes || [], tone_history: obj.tone_history || [], tokens: obj.tokens || [] };
    } catch {
      return defaultState();
    }
  }

  function saveState(packId, state) {
    localStorage.setItem(STORAGE_PREFIX + packId, JSON.stringify(state));
  }

  function makeSession(pack, state) {
    const echoes = (pack.echoes || []).slice().sort((a, b) => (a.day_index - b.day_index) || a.id.localeCompare(b.id));
    const echoesById = Object.fromEntries(echoes.map(e => [e.id, e]));
    const locations = Object.fromEntries((pack.locations || []).map(l => [l.id, l]));
    return { pack, echoes, echoesById, locations, state };
  }

  function getEcho(session, id) {
    const e = session.echoesById[id];
    if (!e) throw httpError(404, `Unknown echo: ${id}`);
    return e;
  }

  function getLocation(session, echo) {
    const l = session.locations[echo.location_id];
    if (!l) throw httpError(400, `Unknown location for echo: ${echo.id}`);
    return l;
  }

  function nextEcho(session) {
    return session.echoes.find(e => !session.state.completed_echoes.includes(e.id)) || null;
  }

  function canAccessEcho(session, echo) {
    if (echo.day_index <= 15) return true;
    return !!session.state.full_game_unlocked;
  }

  function isEchoAvailableNow(session, now) {
    if (session.state.story_mode) return true;
    if (session.state.full_game_unlocked) return true;
    const last = session.state.last_completed_at;
    if (!last) return true;
    const next = new Date(new Date(last).getTime() + 24 * 60 * 60 * 1000);
    return now >= next;
  }

  function secondsUntilAvailable(session, now) {
    if (session.state.story_mode || session.state.full_game_unlocked) return 0;
    const last = session.state.last_completed_at;
    if (!last) return 0;
    const next = new Date(new Date(last).getTime() + 24 * 60 * 60 * 1000);
    return Math.max(0, Math.ceil((next - now) / 1000));
  }

  function unlockVisit(session, echoId, opts) {
    const echo = getEcho(session, echoId);
    const loc = getLocation(session, echo);
    if (!canAccessEcho(session, echo)) throw httpError(402, 'Echo is behind Day 15 entitlement gate');
    let distance = 0;
    if (!(opts && opts.demo)) {
      const { playerLat, playerLng } = opts || {};
      if (typeof playerLat !== 'number' || typeof playerLng !== 'number') throw httpError(400, 'lat/lng required unless demo=true');
      distance = haversineM(playerLat, playerLng, loc.lat, loc.lng);
      if (distance > loc.radius_m) throw httpError(403, `Too far from location (${distance.toFixed(1)}m > ${loc.radius_m}m)`);
    }
    session.state.unlocked_echoes[echoId] = 'visit';
    session.state.tokens = Array.from(new Set([...(session.state.tokens || []), echoId]));
    return distance;
  }

  function unlockDeduction(session, echoId) {
    const echo = getEcho(session, echoId);
    if (!canAccessEcho(session, echo)) throw httpError(402, 'Echo is behind Day 15 entitlement gate');
    const now = new Date();
    if (!isEchoAvailableNow(session, now)) throw httpError(409, `Echo not available yet (${secondsUntilAvailable(session, now)}s remaining)`);
    session.state.unlocked_echoes[echoId] = 'deduction';
  }

  function unlockStory(session, echoId) {
    const echo = getEcho(session, echoId);
    if (!canAccessEcho(session, echo)) throw httpError(402, 'Echo is behind Day 15 entitlement gate');
    session.state.unlocked_echoes[echoId] = 'story';
    session.state.tokens = Array.from(new Set([...(session.state.tokens || []), echoId]));
  }

  function completeEcho(session, echoId, tone, nowIso) {
    const echo = getEcho(session, echoId);
    if (!canAccessEcho(session, echo)) throw httpError(402, 'Echo is behind Day 15 entitlement gate');
    if (!session.state.unlocked_echoes[echoId]) throw httpError(409, 'Echo must be unlocked before response');
    const isReplay = session.state.completed_echoes.includes(echoId);
    const choice = (echo.choices || []).find(c => c.tone === tone);
    if (!choice) throw httpError(400, `Invalid tone '${tone}' for echo ${echoId}`);
    if (!isReplay) {
      session.state.completed_echoes.push(echoId);
      session.state.tone_history.push(tone);
      for (const flag of (choice.flags || [])) session.state.flags[flag] = true;
      session.state.last_completed_at = nowIso || new Date().toISOString();
    }
    return { echo, choice, isReplay };
  }

  function evaluateEnding(session) {
    const tones = session.state.tone_history || [];
    const total = tones.length;
    const counts = { comfort: 0, confront: 0, silence: 0 };
    for (const t of tones) counts[t] = (counts[t] || 0) + 1;
    const comfortRatio = total ? counts.comfort / total : 0;
    const confrontRatio = total ? counts.confront / total : 0;
    const silenceRatio = total ? counts.silence / total : 0;
    const maxRatio = Math.max(comfortRatio, confrontRatio, silenceRatio);
    const minRatio = Math.min(comfortRatio, confrontRatio, silenceRatio);
    let endingId;
    if (total > 0 && (maxRatio - minRatio) <= 0.15) endingId = 'secret_last_message';
    else if (comfortRatio >= 0.45 && confrontRatio >= 0.20) endingId = 'reconciliation';
    else if (confrontRatio >= 0.45 && comfortRatio >= 0.20) endingId = 'exposure';
    else if (silenceRatio >= 0.45) endingId = 'preservation';
    else if (comfortRatio >= confrontRatio) endingId = 'release_mixed';
    else endingId = 'truth_mixed';
    const summaries = {
      reconciliation: 'Empathy and hard questions brought a personal truth into the open.',
      exposure: 'Relentless questioning exposed the conspiracy, at a personal cost.',
      preservation: 'Silence preserved the archive and kept the deepest secret buried.',
      release_mixed: 'Mixed responses leaned toward comfort and release.',
      truth_mixed: 'Mixed responses leaned toward confrontation and truth-seeking.',
      secret_last_message: 'A balanced path unlocked a hidden final confession.',
    };
    return { ending_id: endingId, summary: summaries[endingId] || endingId, comfort_ratio: comfortRatio, confront_ratio: confrontRatio, silence_ratio: silenceRatio, total_responses: total };
  }

  function httpError(status, message) {
    const err = new Error(message);
    err.status = status;
    return err;
  }

  // ---- flow helpers (mirror echoes_core/flow.py) ----
  function toneForEcho(session, echoId) {
    const idx = (session.state.completed_echoes || []).indexOf(echoId);
    if (idx === -1) return null;
    return session.state.tone_history[idx] || null;
  }
  function isFullMemory(unlockMode) { return unlockMode === 'visit' || unlockMode === 'story'; }
  function describeEcho(session, echo) {
    const unlockMode = session.state.unlocked_echoes[echo.id] || null;
    const full = isFullMemory(unlockMode);
    const loc = session.locations[echo.location_id] || {};
    return {
      id: echo.id, title: echo.title, district: echo.district, day_index: echo.day_index, act: echo.act,
      location: { id: loc.id, name: loc.name, lat: loc.lat, lng: loc.lng, radius_m: loc.radius_m },
      preview: echo.preview, memory: full ? echo.full_memory : echo.standard_memory,
      clue: full ? (echo.clue || '') : '',
      full_unlocked: full, unlock_mode: unlockMode,
      completed: (session.state.completed_echoes || []).includes(echo.id),
      tone: toneForEcho(session, echo.id),
      choices: (echo.choices || []).map(c => ({ id: c.id, tone: c.tone, text: c.text, reply: c.reply || '' })),
    };
  }
  function openForPlay(session, echoId) {
    const echo = echoId ? getEcho(session, echoId) : nextEcho(session);
    if (!echo) return null;
    if (session.state.completed_echoes.includes(echo.id)) return echo;
    if (!session.state.unlocked_echoes[echo.id]) unlockStory(session, echo.id);
    return echo;
  }
  function progressSnapshot(session) {
    const ending = evaluateEnding(session);
    return { completed: session.state.completed_echoes.length, total: session.echoes.length, tokens: (session.state.tokens || []).length, ending: ending.ending_id, ending_summary: ending.summary };
  }
  function clueLog(session) {
    return session.echoes.map(e => {
      const mode = session.state.unlocked_echoes[e.id] || null;
      return { id: e.id, title: e.title, day_index: e.day_index, completed: session.state.completed_echoes.includes(e.id), tone: toneForEcho(session, e.id), clue: isFullMemory(mode) ? (e.clue || '') : null };
    });
  }
  function flagItems(session) {
    return Object.keys(session.state.flags || {}).filter(k => session.state.flags[k]).sort().map(k => ({ id: k, label: labelForFlag(k) }));
  }
  // ---- app wiring ----
  const MANIFEST_URL = 'content/manifest.json';
  let packs = [];
  let activePackId = null;
  let session = null;

  async function loadPacks() {
    const res = await originalFetch(MANIFEST_URL);
    const manifest = await res.json();
    const out = [];
    for (const dir of manifest.packs) {
      const [echoes, locations, packMeta] = await Promise.all([
        originalFetch(`content/city-packs/${dir}/echoes.json`).then(r => r.json()),
        originalFetch(`content/city-packs/${dir}/locations.json`).then(r => r.json()),
        originalFetch(`content/city-packs/${dir}/pack.json`).then(r => r.ok ? r.json() : ({})).catch(() => ({})),
      ]);
      out.push({
        id: packMeta.id || dir,
        dir,
        city: packMeta.city || dir,
        title: packMeta.title || dir,
        tagline: packMeta.tagline || '',
        sender: packMeta.sender || '',
        dispatch_message: packMeta.dispatch_message || `Unknown number: Imagine arriving in ${packMeta.city || dir}.`,
        echoes,
        locations,
      });
    }
    packs = out;
    const saved = localStorage.getItem(ACTIVE_PACK_KEY);
    activePackId = (saved && packs.find(p => p.id === saved)) ? saved : (packs[0] && packs[0].id);
  }

  function activePack() { return packs.find(p => p.id === activePackId) || packs[0]; }

  function ensureSession() {
    const pack = activePack();
    if (!pack) throw httpError(500, 'No content packs bundled');
    const state = loadState(pack.id);
    session = makeSession(pack, state);
    return session;
  }

  function persist() { const p = activePack(); if (p && session) saveState(p.id, session.state); }

  function packPublic(p) {
    const st = loadState(p.id);
    const s = makeSession(p, st);
    return {
      id: p.id, city: p.city, title: p.title, tagline: p.tagline, sender: p.sender,
      dispatch_message: p.dispatch_message, echo_count: s.echoes.length,
      completed: st.completed_echoes.length, active: p.id === activePack().id,
    };
  }

  function packInfoPayload() {
    const list = packs.map(packPublic);
    const activeIdx = Math.max(0, list.findIndex(p => p.active));
    const others = list.filter((_, i) => i !== activeIdx);
    const proposal = others.find(p => p.completed < p.echo_count) || others[0] || null;
    return { packs: list, active_pack_id: activePack().id, journey_proposal: proposal };
  }

  function statePayload() {
    const s = ensureSession();
    const pack = activePack();
    const next = nextEcho(s);
    const ending = evaluateEnding(s);
    return {
      active_pack: { id: pack.id, city: pack.city, title: pack.title, tagline: pack.tagline, sender: pack.sender, dispatch_message: pack.dispatch_message },
      packs: packInfoPayload().packs,
      journey_proposal: packInfoPayload().journey_proposal,
      state: {
        current_day_index: s.state.current_day_index,
        completed: s.state.completed_echoes.length,
        total: s.echoes.length,
        tokens: (s.state.tokens || []).length,
        story_mode: !!s.state.story_mode,
        ending: ending.ending_id,
      },
      echoes: s.echoes.map(e => {
        const availableNow = isEchoAvailableNow(s, new Date());
        const canAccess = canAccessEcho(s, e);
        const completed = s.state.completed_echoes.includes(e.id);
        const unlocked = !!s.state.unlocked_echoes[e.id];
        let status;
        if (completed) status = 'completed';
        else if (unlocked) status = 'unlocked';
        else if (!canAccess) status = 'locked_paywall';
        else if (!availableNow) status = 'locked_time';
        else status = 'available';
        return { id: e.id, day_index: e.day_index, district: e.district, title: e.title, status, can_visit_unlock: canAccess, can_deduction_unlock: canAccess && availableNow };
      }),
      next_echo_id: next ? next.id : null,
    };
  }

  function flowPayload() {
    const s = ensureSession();
    const info = packInfoPayload();
    const active = info.packs.find(p => p.active) || null;
    const nxt = nextEcho(s);
    return {
      active_pack_id: activePack().id,
      active_pack: active,
      journey_proposal: info.journey_proposal,
      finished: !nxt,
      next_echo_id: nxt ? nxt.id : null,
      next: nxt ? describeEcho(s, nxt) : null,
      progress: progressSnapshot(s),
      clues: clueLog(s),
      flags: flagItems(s),
      story_mode: !!s.state.story_mode,
    };
  }

  async function handleApi(method, path, body) {
    if (!packs.length) await loadPacks();
    if (method === 'GET' && path === '/api/state') return statePayload();
    if (method === 'GET' && path === '/api/packs') return packInfoPayload();
    if (method === 'GET' && path === '/api/flow') return flowPayload();
    const echoMatch = path.match(/^\/api\/echo\/([^/]+)$/);
    if (method === 'GET' && echoMatch) {
      const s = ensureSession();
      const echo = getEcho(s, decodeURIComponent(echoMatch[1]));
      return {
        id: echo.id, day_index: echo.day_index, district: echo.district, title: echo.title,
        location: s.locations[echo.location_id],
        preview: echo.preview, standard_memory: echo.standard_memory, full_memory: echo.full_memory,
        choices: (echo.choices || []).map(c => ({ id: c.id, tone: c.tone, text: c.text, reply: c.reply || '' })),
        clue: echo.clue || '',
        unlocked_mode: s.state.unlocked_echoes[echo.id] || null,
        completed: s.state.completed_echoes.includes(echo.id),
        tone: toneForEcho(s, echo.id),
      };
    }

    if (method === 'POST' && path === '/api/packs/select') {
      const packId = body.pack_id;
      const p = packs.find(x => x.id === packId);
      if (!p) throw httpError(404, `Unknown pack: ${packId}`);
      activePackId = p.id;
      localStorage.setItem(ACTIVE_PACK_KEY, activePackId);
      const s = ensureSession();
      if (typeof body.story_mode === 'boolean') { s.state.story_mode = body.story_mode; persist(); }
      return { ok: true, active_pack_id: activePackId, story_mode: !!s.state.story_mode };
    }
    if (method === 'POST' && path === '/api/mode') {
      const s = ensureSession();
      if (typeof body.story_mode !== 'boolean') throw httpError(400, 'story_mode must be a boolean');
      s.state.story_mode = body.story_mode;
      persist();
      return { ok: true, story_mode: s.state.story_mode };
    }
    if (method === 'POST' && path === '/api/play/open') {
      const s = ensureSession();
      const echoId = body.echo_id;
      if (echoId !== undefined && echoId !== null && (typeof echoId !== 'string' || !echoId)) throw httpError(400, 'echo_id must be a non-empty string when provided');
      const echo = openForPlay(s, echoId || null);
      persist();
      if (!echo) return { ok: true, finished: true, echo: null, flow: flowPayload() };
      return { ok: true, finished: false, echo: describeEcho(s, echo), flow: flowPayload() };
    }
    if (method === 'POST' && path === '/api/unlock/story') {
      const s = ensureSession();
      unlockStory(s, body.echo_id);
      persist();
      return { ok: true, mode: 'story' };
    }
    if (method === 'POST' && path === '/api/unlock/visit') {
      const s = ensureSession();
      const echo = getEcho(s, body.echo_id);
      const loc = getLocation(s, echo);
      const demo = !!body.demo;
      const opts = demo ? { demo: true } : { playerLat: Number(body.lat), playerLng: Number(body.lng) };
      const dist = unlockVisit(s, echo.id, opts);
      persist();
      return { ok: true, distance_m: dist, radius_m: loc.radius_m, mode: 'visit', demo };
    }
    if (method === 'POST' && path === '/api/unlock/deduction') {
      const s = ensureSession();
      unlockDeduction(s, body.echo_id);
      persist();
      return { ok: true, mode: 'deduction' };
    }
    if (method === 'POST' && path === '/api/respond') {
      const s = ensureSession();
      const echo = getEcho(s, body.echo_id);
      const tokensBefore = (s.state.tokens || []).length;
      const flagsBefore = new Set(Object.keys(s.state.flags || {}).filter(k => s.state.flags[k]));
      const { choice } = completeEcho(s, echo.id, body.tone, new Date().toISOString());
      persist();
      const ending = evaluateEnding(s);
      const full = isFullMemory(s.state.unlocked_echoes[echo.id]);
      const nxt = nextEcho(s);
      return {
        ok: true,
        ending: ending.ending_id,
        tokens: (s.state.tokens || []).length,
        echo_id: echo.id,
        tone: body.tone,
        reply: (choice.reply || defaultReply(body.tone)),
        token_awarded: (s.state.tokens || []).length > tokensBefore,
        clue: full ? (echo.clue || '') : '',
        flags_added: flagItems(s).filter(it => !flagsBefore.has(it.id)),
        flags: flagItems(s),
        completed: s.state.completed_echoes.length,
        total: s.echoes.length,
        next_echo_id: nxt ? nxt.id : null,
        next_echo_title: nxt ? nxt.title : null,
        pack_completed: !nxt,
        ending_summary: ending.summary,
      };
    }
    if (method === 'POST' && path === '/api/reset') {
      const p = activePack();
      localStorage.removeItem(STORAGE_PREFIX + p.id);
      session = null;
      ensureSession();
      return { ok: true };
    }

    throw httpError(404, 'Not found');
  }

  const originalFetch = window.fetch.bind(window);
  window.fetch = async function(input, init) {
    const url = typeof input === 'string' ? input : (input && input.url) || '';
    const parsed = new URL(url, location.href);
    if (!parsed.pathname.startsWith('/api/')) return originalFetch(input, init);
    const method = ((init && init.method) || (typeof input !== 'string' && input.method) || 'GET').toUpperCase();
    let body = {};
    try {
      if (init && init.body) body = JSON.parse(init.body);
    } catch { body = {}; }
    try {
      const result = await handleApi(method, parsed.pathname, body || {});
      return new Response(JSON.stringify(result), { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8' } });
    } catch (err) {
      const status = err.status || 500;
      return new Response(JSON.stringify({ error: err.message || 'Error' }), { status, headers: { 'Content-Type': 'application/json; charset=utf-8' } });
    }
  };

  // warm manifest in background
  loadPacks().catch(() => {});
})();
