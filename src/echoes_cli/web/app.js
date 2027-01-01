const state = {
  data: null,
  flowData: null,
  flow: { step: 'start', echo: null, result: null, sentText: '' },
  selectedId: null,
  selectedEcho: null,
  view: 'play',
  player: null,
  geoMessage: '',
  geoBusy: false,
  busy: false,
};

async function api(path, opts = {}) {
  const res = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...opts });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || 'Request failed');
  return data;
}

let toastTimer;

function toast(msg) {
  const el = document.getElementById('toast');
  clearTimeout(toastTimer);
  el.textContent = msg;
  el.classList.add('show');
  toastTimer = setTimeout(() => {
    el.classList.remove('show');
    el.textContent = '';
  }, 2400);
}

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;');
}

function escapeAttr(value) {
  return escapeHtml(value).replaceAll('"', '&quot;').replaceAll("'", '&#39;');
}

function badge(status) {
  const labels = {
    available: 'Available',
    unlocked: 'Unlocked',
    completed: 'Done',
    locked_time: 'Locked',
    locked_paywall: 'Paywall',
  };
  return `<span class="badge ${escapeAttr(status)}">${labels[status] || escapeHtml(status)}</span>`;
}

function renderStats() {
  const s = state.data.state;
  document.getElementById('stats').innerHTML = `
    <div class="stat"><div class="label">Completed</div><div class="value">${s.completed}</div></div>
    <div class="stat"><div class="label">Tokens</div><div class="value">${s.tokens}</div></div>
    <div class="stat"><div class="label">Ending</div><div class="value" style="font-size:14px;line-height:1.2;margin-top:8px">${escapeHtml(s.ending)}</div></div>`;
}

function renderJourneyPanel() {
  const root = document.getElementById('journeyPanel');
  if (!root || !state.data) return;
  const packs = state.data.packs || [];
  const storyOn = !!state.data.state.story_mode;
  const proposal = state.data.journey_proposal;
  const options = packs.map(p => `
    <option value="${escapeAttr(p.id)}" ${p.active ? 'selected' : ''}>
      ${escapeHtml(p.city)} — ${escapeHtml(p.title)} (${p.completed}/${p.echo_count})
    </option>`).join('');

  root.innerHTML = `
    <div class="journey-box">
      <label for="citySelect" class="eyebrow" style="display:block;margin:0;">Play a city (no travel needed)</label>
      <select id="citySelect" class="city-select">${options}</select>
      <label class="mode-toggle" style="margin-top:10px;">
        <input type="checkbox" id="storyModeToggle" ${storyOn ? 'checked' : ''} />
        <span><strong>Story mode</strong> · play from home, anytime<br />
          <span class="muted">${storyOn ? 'All echoes open — no GPS, no daily wait.' : 'Off: daily pacing applies (GPS unlock still optional via Story unlock).'}</span>
        </span>
      </label>
    </div>
    ${proposal ? `
    <div class="dispatch-card" role="region" aria-label="Incoming phone message">
      <div class="eyebrow">INCOMING MESSAGE · ${escapeHtml(proposal.city)}</div>
      <p class="msg">${escapeHtml(proposal.dispatch_message)}</p>
      <button type="button" class="btn secondary" id="journeyBtn" style="width:100%;font-size:12px;padding:8px 10px;">
        Follow this message to ${escapeHtml(proposal.city)}
      </button>
    </div>` : ''}`;

  const select = document.getElementById('citySelect');
  if (select) {
    select.addEventListener('change', () => {
      const storyToggle = document.getElementById('storyModeToggle');
      switchCity(select.value, storyToggle ? storyToggle.checked : storyOn);
    });
  }
  const toggle = document.getElementById('storyModeToggle');
  if (toggle) toggle.addEventListener('change', () => setStoryMode(toggle.checked));
  const journeyBtn = document.getElementById('journeyBtn');
  if (journeyBtn && proposal) {
    journeyBtn.addEventListener('click', () => switchCity(proposal.id, true, true));
  }
}

function firstUnfinishedId() {
  const next = (state.data.echoes || []).find(e => e.status !== 'completed') || (state.data.echoes || [])[0];
  return next ? next.id : null;
}

async function switchCity(packId, storyMode, fromMessage = false) {
  if (!packId || state.busy) return;
  try {
    state.busy = true;
    await api('/api/packs/select', {
      method: 'POST',
      body: JSON.stringify({ pack_id: packId, story_mode: !!storyMode }),
    });
    state.evidence = null;
    state.selectedId = null;
    state.selectedEcho = null;
    state.player = null;
    state.geoMessage = '';
    state.flow = { step: 'start', echo: null, result: null, sentText: '' };
    state.view = fromMessage ? 'play' : 'inbox';
    await refresh(null);
    if (!fromMessage) {
      const nextId = firstUnfinishedId();
      if (nextId) await selectEcho(nextId);
    }
    const city = state.data.active_pack ? state.data.active_pack.city : packId;
    toast(fromMessage ? `Journeying to ${city} · Story mode on` : `Now playing ${city}`);
  } catch (error) {
    toast(error.message);
    await refresh(state.selectedId).catch(() => {});
  } finally {
    state.busy = false;
  }
}

async function setStoryMode(enabled) {
  try {
    state.busy = true;
    await api('/api/mode', {
      method: 'POST',
      body: JSON.stringify({ story_mode: !!enabled }),
    });
    await refresh(state.selectedId);
    toast(enabled ? 'Story mode on — play anytime, no travel' : 'Story mode off — daily pacing restored');
  } catch (error) {
    toast(error.message);
  } finally {
    state.busy = false;
  }
}

function updateNav() {
  const active = ['play', 'map', 'archive'].includes(state.view) ? state.view : 'inbox';
  document.querySelectorAll('.nav-btn').forEach(btn => {
    const isActive = btn.dataset.screen === active;
    btn.classList.toggle('active', isActive);
    btn.setAttribute('aria-pressed', String(isActive));
  });
}

function renderList() {
  const root = document.getElementById('echoList');
  root.innerHTML = state.data.echoes.map(e => `
    <button type="button" class="echo-item ${state.selectedId === e.id ? 'active' : ''}" data-id="${escapeAttr(e.id)}" aria-pressed="${state.selectedId === e.id}">
      <div class="row"><div class="meta">Day ${String(e.day_index).padStart(2, '0')} · ${escapeHtml(e.district)}</div>${badge(e.status)}</div>
      <div class="title">${escapeHtml(e.title)}</div>
      <div class="meta">${escapeHtml(e.preview)}</div>
    </button>`).join('');
  root.querySelectorAll('.echo-item').forEach(btn => btn.addEventListener('click', () => selectEcho(btn.dataset.id)));
  root.onkeydown = onEchoListKeydown;
}

function onEchoListKeydown(event) {
  const items = [...document.querySelectorAll('#echoList .echo-item')];
  const index = items.indexOf(document.activeElement);
  if (index === -1) return;
  let next = null;
  if (event.key === 'ArrowDown') next = items[Math.min(items.length - 1, index + 1)];
  if (event.key === 'ArrowUp') next = items[Math.max(0, index - 1)];
  if (event.key === 'Home') next = items[0];
  if (event.key === 'End') next = items[items.length - 1];
  if (!next) return;
  event.preventDefault();
  next.focus();
}

function renderPhoneHome() {
  const pack = state.data.active_pack;
  const city = pack ? pack.city : 'this city';
  document.getElementById('screenTitle').textContent = pack ? `${pack.city} · Inbox` : 'Inbox';
  document.getElementById('screenContent').innerHTML = `
    <div class="empty">
      <div class="eyebrow">${escapeHtml(city.toUpperCase())} · NO TRAVEL REQUIRED</div>
      <h2>The mystery comes to you</h2>
      <p class="muted">Pretend you are in ${escapeHtml(city)} — from home or anywhere. Open any echo and choose <strong>Story unlock</strong> for the full memory and token, with no GPS and no daily wait. Switch cities above or follow the incoming phone message.</p>
      ${pack ? `<p class="muted" style="font-size:13px;">${escapeHtml(pack.tagline)}</p>` : ''}
      <div style="margin-top:20px; padding:14px; border:1px solid #4a4038; border-radius:12px; background:#221e1b;">
        <div class="eyebrow">ENDING TENDENCY</div>
        <div style="margin-top:8px; color:#ebe1d2;">${escapeHtml(state.data.state.ending)}</div>
        <div class="muted" style="margin-top:8px; line-height:1.5;">${escapeHtml(state.data.state.ending_summary)}</div>
      </div>
      <p class="muted" style="margin-top:18px;">Open <strong>Map</strong> to try browser geolocation and a keyboard-accessible city view.</p>
    </div>`;
  document.getElementById('detailContent').innerHTML = `<p class="muted">Select an echo to see details, unlock it, and respond.</p>`;
}

function renderEcho() {
  const e = state.selectedEcho;
  if (!e) return renderPhoneHome();
  document.getElementById('screenTitle').textContent = e.title;
  const canUnlock = !e.unlocked_mode && !e.completed;
  const canRespond = !!e.unlocked_mode && !e.completed;
  const storyOn = !!state.data.state.story_mode;
  const city = state.data.active_pack ? state.data.active_pack.city : '';
  const memory = (e.unlocked_mode === 'visit' || e.unlocked_mode === 'story')
    ? e.full_memory
    : e.unlocked_mode === 'deduction'
      ? e.standard_memory
      : e.preview;
  const distance = state.player ? haversineM(state.player.lat, state.player.lng, e.location.lat, e.location.lng) : null;
  const within = distance !== null && distance <= e.location.radius_m;
  const unlockLabels = { story: 'story (imagined journey)', visit: 'visit', deduction: 'deduction' };
  document.getElementById('screenContent').innerHTML = `
    <div class="eyebrow">${escapeHtml((city ? city + ' · ' : '') + 'ECHO ' + e.id)}</div>
    <h2 style="margin:6px 0 8px;color:#d6a04a;font-size:30px;line-height:1.1">${escapeHtml(e.title)}</h2>
    <div class="muted" style="margin-bottom:14px;">${escapeHtml(e.location.name)} · imagine being here</div>
    <div class="memory">${escapeHtml(memory)}</div>
    <div class="muted" style="font-size:13px;">${e.unlocked_mode ? `Unlocked by ${escapeHtml(unlockLabels[e.unlocked_mode] || e.unlocked_mode)}.` : 'Locked. Use Story unlock to play right here — no travel or GPS needed.'}</div>
    ${storyOn ? '' : `<div class="geo-status" role="status" aria-live="polite">${escapeHtml(gpsStatusText(e))}</div>`}`;

  document.getElementById('detailContent').innerHTML = `
    <div class="eyebrow">ECHO DETAIL · ${escapeHtml(city)}</div>
    <h2 id="echoDetailTitle" tabindex="-1">${escapeHtml(e.title)}</h2>
    <div class="meta muted">${escapeHtml(e.location.name)}${city ? ' · ' + escapeHtml(city) : ''}</div>
    <div class="kv"><div class="muted">Status</div><div>${e.completed ? 'Completed' : e.unlocked_mode ? 'Unlocked (' + escapeHtml(e.unlocked_mode) + ')' : 'Ready to play'}</div></div>
    <div class="kv"><div class="muted">Travel needed?</div><div>${e.unlocked_mode ? 'No — already unlocked' : 'Never for Story unlock. Optional for GPS visit.'}</div></div>
    <div class="kv"><div class="muted">Unlock rule</div><div>Story = full memory + token, anytime, no travel. Visit (on location) = full memory + token. Deduction = standard memory, no token.</div></div>
    <div class="actions">
      <button type="button" class="btn" id="storyBtn" ${canUnlock ? '' : 'disabled'}>Story unlock · play from here</button>
      <button type="button" class="btn secondary" id="gpsBtn" ${canUnlock ? '' : 'disabled'}>Unlock with my GPS</button>
      <button type="button" class="btn secondary" id="visitBtn" ${canUnlock ? '' : 'disabled'}>Demo visit (at location)</button>
      <button type="button" class="btn secondary" id="deductionBtn" ${canUnlock ? '' : 'disabled'}>Unlock by deduction</button>
    </div>
    <div class="geo-status" role="status" aria-live="polite">${escapeHtml(storyOn ? 'Story mode on — no GPS or daily wait.' : gpsStatusText(e))}</div>
    <div class="section-title">Respond</div>
    <div class="muted" style="margin-bottom:10px;">Choose a tone. Response is saved immediately and affects ending tendency.</div>
    <div class="choices">
      ${e.choices.map(c => `
        <button type="button" class="choice" data-tone="${escapeAttr(c.tone)}" ${canRespond ? '' : 'disabled'}>
          <div class="tone">${escapeHtml(c.tone)}</div>
          <div>${escapeHtml(c.text)}</div>
        </button>`).join('')}
    </div>`;

  const storyBtn = document.getElementById('storyBtn');
  const gpsBtn = document.getElementById('gpsBtn');
  const visitBtn = document.getElementById('visitBtn');
  const deductionBtn = document.getElementById('deductionBtn');
  if (storyBtn) storyBtn.addEventListener('click', unlockStory);
  if (gpsBtn) gpsBtn.addEventListener('click', () => unlockVisit(true));
  if (visitBtn) visitBtn.addEventListener('click', () => unlockVisit(false));
  if (deductionBtn) deductionBtn.addEventListener('click', unlockDeduction);
  document.querySelectorAll('#detailContent .choice').forEach(btn => btn.addEventListener('click', () => respond(btn.dataset.tone)));
}

function mapBounds(locations) {
  const lats = locations.map(loc => loc.lat);
  const lngs = locations.map(loc => loc.lng);
  let minLat = Math.min(...lats);
  let maxLat = Math.max(...lats);
  let minLng = Math.min(...lngs);
  let maxLng = Math.max(...lngs);
  const latSpan = Math.max(maxLat - minLat, 0.0008);
  const lngSpan = Math.max(maxLng - minLng, 0.0008);
  const padLat = latSpan * 0.22;
  const padLng = lngSpan * 0.22;
  return {
    minLat: minLat - padLat,
    maxLat: maxLat + padLat,
    minLng: minLng - padLng,
    maxLng: maxLng + padLng,
  };
}

function mapPoint(lat, lng, bounds) {
  const x = ((lng - bounds.minLng) / (bounds.maxLng - bounds.minLng)) * 100;
  const y = ((bounds.maxLat - lat) / (bounds.maxLat - bounds.minLat)) * 100;
  return {
    x: Math.max(5, Math.min(95, x)),
    y: Math.max(7, Math.min(93, y)),
  };
}

function renderMap() {
  const pack = state.data.active_pack;
  const cityName = pack ? pack.city : 'City';
  const storyOn = !!state.data.state.story_mode;
  document.getElementById('screenTitle').textContent = `${cityName} · Map`;
  const locations = state.data.locations || [];
  const echoesById = Object.fromEntries(state.data.echoes.map(e => [e.id, e]));
  const bounds = mapBounds(locations);
  const pins = locations.map(loc => {
    const echo = echoesById[loc.echo_ids[0]];
    if (!echo) return '';
    const point = mapPoint(loc.lat, loc.lng, bounds);
    const label = `${loc.name}: ${echo.title} (${echo.status})`;
    return `
      <button type="button" class="map-pin ${escapeAttr(echo.status)} ${state.selectedId === echo.id ? 'active' : ''}"
        style="left:${point.x}%;top:${point.y}%" data-id="${escapeAttr(echo.id)}"
        aria-label="${escapeAttr(label)}" title="${escapeAttr(label)}">
        <span class="pin-dot" aria-hidden="true"></span>
        <span class="pin-label">${escapeHtml(loc.name)}</span>
      </button>`;
  }).join('');
  let playerMarker = '';
  if (state.player) {
    const point = mapPoint(state.player.lat, state.player.lng, bounds);
    playerMarker = `<span class="map-player" style="left:${point.x}%;top:${point.y}%" title="Your approximate location (±${state.player.accuracy.toFixed(0)} m)" aria-hidden="true"></span>`;
  }
  const locationList = locations.map(loc => {
    const echo = echoesById[loc.echo_ids[0]];
    if (!echo) return '';
    return `
      <button type="button" class="map-list-item ${state.selectedId === echo.id ? 'active' : ''}" data-id="${escapeAttr(echo.id)}">
        <span><strong>${escapeHtml(loc.name)}</strong><span class="muted"> · ${escapeHtml(echo.title)}</span></span>
        ${badge(echo.status)}
      </button>`;
  }).join('');

  document.getElementById('screenContent').innerHTML = `
    <div class="eyebrow">MAP · ${escapeHtml(cityName.toUpperCase())}</div>
    <h2 style="margin:6px 0 8px;color:#d6a04a;">Places the signal remembers</h2>
    <p class="muted" style="margin-top:0;">${storyOn ? 'Imagined places in ' + escapeHtml(cityName) + ' — tap any pin to Story-unlock it without visiting.' : 'Pins are echo locations. You can always Story-unlock without travel, or use GPS if you happen to be there.'}</p>
    <div class="map-toolbar">
      <button type="button" class="btn secondary" id="geoBtn">Use my location (optional)</button>
      <span class="geo-status" role="status" aria-live="polite">${escapeHtml(storyOn ? 'Not needed in Story mode' : gpsStatusText())}</span>
    </div>
    <div class="map-canvas" role="group" aria-label="Schematic map of echo locations">
      <span class="map-axis map-axis-n">N</span>
      ${pins}
      ${playerMarker}
    </div>
    <div class="map-legend"><span class="legend-dot available"></span> available <span class="legend-dot unlocked"></span> unlocked <span class="legend-dot completed"></span> done <span class="legend-dot player"></span> you</div>
    <div class="map-list" aria-label="Echo locations">${locationList}</div>`;

  document.getElementById('detailContent').innerHTML = `
    <div class="eyebrow">ON-LOCATION MODE (OPTIONAL)</div>
    <h2>Exploring ${escapeHtml(cityName)} in person?</h2>
    <p class="muted">You never have to travel: Story unlock works from anywhere. If you are actually in a city and turn Story mode off, GPS visit unlocks let you discover real places (and learn about them).</p>
    <div class="kv"><div class="muted">GPS status</div><div>${escapeHtml(gpsStatusText())}</div></div>
    <div class="kv"><div class="muted">Map type</div><div>Schematic, generated from the city-pack coordinates. No external map service or API key.</div></div>
    <p class="muted">If permission is denied or accuracy is poor, use the demo visit fallback from any echo. The accessible location list below the map is keyboard-friendly too.</p>`;

  document.getElementById('geoBtn').addEventListener('click', () => locateMe(true));
  document.querySelectorAll('.map-pin, .map-list-item').forEach(btn => btn.addEventListener('click', () => selectEcho(btn.dataset.id)));
}

function renderArchive() {
  document.getElementById('screenTitle').textContent = 'Archive';
  const completed = state.data.echoes.filter(e => e.status === 'completed');
  const rows = completed.length
    ? completed.map(e => `
        <button type="button" class="echo-item" data-id="${escapeAttr(e.id)}">
          <div class="row"><div class="meta">Day ${String(e.day_index).padStart(2, '0')} · ${escapeHtml(e.district)}</div>${badge(e.status)}</div>
          <div class="title">${escapeHtml(e.title)}</div>
        </button>`).join('')
    : '<p class="muted">No memories archived yet. Complete an echo to see it here.</p>';
  document.getElementById('screenContent').innerHTML = `
    <div class="eyebrow">ARCHIVE</div>
    <h2 style="margin:6px 0 8px;color:#d6a04a;">What the city kept</h2>
    <p class="muted" style="margin-top:0;">Completed echoes and collected tokens stay in the local save.</p>
    <div class="archive-list">${rows}</div>`;
  document.getElementById('detailContent').innerHTML = `
    <div class="eyebrow">ARCHIVE SUMMARY</div>
    <h2>${completed.length} / ${state.data.echoes.length} echoes completed</h2>
    <div class="kv"><div class="muted">Tokens</div><div>${state.data.state.tokens}</div></div>
    <div class="kv"><div class="muted">Ending tendency</div><div>${escapeHtml(state.data.state.ending)}</div></div>
    <p class="muted">${escapeHtml(state.data.state.ending_summary)}</p>
    <p class="muted">Story and visit unlocks add tokens; deduction unlocks do not. Each city keeps its own local save.</p>`;
  document.querySelectorAll('#screenContent .echo-item').forEach(btn => btn.addEventListener('click', () => selectEcho(btn.dataset.id)));
}

function renderView() {
  updateNav();
  if (state.view === 'play') return renderPlayFlow();
  if (state.view === 'map') return renderMap();
  if (state.view === 'archive') return renderArchive();
  if (state.selectedEcho) return renderEcho();
  return renderPhoneHome();
}

function gpsStatusText(echo = null) {
  if (!state.player) return state.geoMessage || 'Location not requested';
  const accuracy = `GPS fix ±${state.player.accuracy.toFixed(0)} m`;
  if (!echo) return accuracy;
  const distance = haversineM(state.player.lat, state.player.lng, echo.location.lat, echo.location.lng);
  const within = distance <= echo.location.radius_m;
  return `${accuracy} · ${distance.toFixed(1)} m ${within ? 'away (in range)' : `away (needs ≤${echo.location.radius_m} m)`}`;
}

function haversineM(lat1, lon1, lat2, lon2) {
  const radius = 6371000;
  const toRad = value => (value * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a = Math.sin(dLat / 2) ** 2
    + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * radius * Math.asin(Math.sqrt(a));
}

function geolocationMessage(error) {
  if (!window.isSecureContext) {
    return 'Real GPS needs HTTPS (or localhost). Open the app over an HTTPS tunnel, or use demo visit.';
  }
  if (error.code === 1) return 'Location permission denied. Use demo visit or allow location access.';
  if (error.code === 2) return 'Location unavailable. Try again or use demo visit.';
  if (error.code === 3) return 'Location request timed out. Try again or use demo visit.';
  return error.message || 'Could not read location.';
}

function requestLocation() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error('This browser does not support geolocation.'));
      return;
    }
    // Browsers can leave the permission prompt unanswered; fail gracefully.
    const timer = setTimeout(() => {
      reject({ code: 3, message: 'Location request timed out.' });
    }, 12000);
    navigator.geolocation.getCurrentPosition(
      position => {
        clearTimeout(timer);
        resolve(position);
      },
      error => {
        clearTimeout(timer);
        reject(error);
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 30000,
      },
    );
  });
}

async function locateMe(announce = true) {
  if (state.geoBusy) return null;
  state.geoBusy = true;
  state.geoMessage = 'Requesting browser location…';
  const statusEl = document.querySelector('.geo-status');
  if (statusEl) statusEl.textContent = state.geoMessage;
  try {
    const position = await requestLocation();
    state.player = {
      lat: position.coords.latitude,
      lng: position.coords.longitude,
      accuracy: position.coords.accuracy || 0,
    };
    state.geoMessage = `GPS fix ±${state.player.accuracy.toFixed(0)} m`;
    if (announce) toast(`Location found (±${state.player.accuracy.toFixed(0)} m)`);
    state.geoBusy = false;
    renderView();
    return state.player;
  } catch (error) {
    state.geoMessage = geolocationMessage(error);
    if (announce) toast(state.geoMessage);
    state.geoBusy = false;
    renderView();
    return null;
  }
}

const ENDING_TITLES = {
  reconciliation: 'Reconciliation',
  exposure: 'Exposure',
  preservation: 'Preservation',
  release_mixed: 'Release - Mixed',
  truth_mixed: 'Truth - Mixed',
  secret_last_message: 'The Secret Last Message',
};

function flowProgressBar(completed, total) {
  const pct = total > 0 ? Math.round((completed / total) * 100) : 0;
  return `<div class="progress-track" role="progressbar" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${completed}" aria-label="City progress"><div class="progress-fill" style="width:${pct}%"></div></div>`;
}

function renderPlayFlow() {
  const flowData = state.flowData;
  const pack = (flowData && flowData.active_pack) || state.data.active_pack || {};
  const city = pack.city || 'this city';
  const progress = (flowData && flowData.progress) || { completed: 0, total: 0, tokens: 0, ending: 'preservation', ending_summary: '' };

  document.getElementById('screenTitle').textContent = `${city} - Play`;
  renderCaseNotes();

  const root = document.getElementById('screenContent');
  let step = state.flow.step;
  if (step === 'start' && flowData && flowData.finished) step = 'done';

  if (step === 'start') {
    const next = flowData && flowData.next;
    const ctaLabel = next
      ? (progress.completed > 0 ? `Continue: ${escapeHtml(next.title)}` : `Start playing ${escapeHtml(city)}`)
      : 'See city ending';
    root.innerHTML = `
      <div class="eyebrow">${escapeHtml(city.toUpperCase())} - ${escapeHtml(pack.title || '').toUpperCase()}</div>
      <h2 style="margin:6px 0 8px;color:#d6a04a;line-height:1.15;">${progress.completed > 0 ? 'The signal is still open' : 'Someone is trying to reach you'}</h2>
      <p class="muted" style="margin:0 0 6px;font-size:13px;">Play from home or anywhere. ${progress.completed}/${progress.total} echoes heard so far.</p>
      ${flowProgressBar(progress.completed, progress.total)}
      ${next ? `
      <div class="chat-thread">
        <div class="bubble them">
          <div class="bubble-meta">${escapeHtml(pack.sender || 'Incoming')} - next message</div>
          <div>${escapeHtml(next.preview)}</div>
        </div>
      </div>
      <div class="muted" style="font-size:12px;">Imagined place: ${escapeHtml(next.location.name)} - ${escapeHtml(next.district)}</div>
      ` : '<p class="muted">Every echo in this city has been answered.</p>'}
      <div class="flow-actions">
        <button type="button" class="btn play-cta" id="playStartBtn">${ctaLabel}</button>
      </div>`;
    document.getElementById('playStartBtn')?.addEventListener('click', () => playOpenEcho(next ? next.id : null));
    document.getElementById('playStartBtn')?.focus();
    return;
  }

  if (step === 'scene' && state.flow.echo) {
    const e = state.flow.echo;
    const sender = pack.sender || 'Unknown sender';
    root.innerHTML = `
      <div class="row muted" style="justify-content:space-between;font-size:12px;">
        <span>Echo ${Math.min(progress.completed + 1, progress.total)} of ${progress.total} - ${escapeHtml(e.district)}</span>
        <span class="badge available">In scene</span>
      </div>
      <div class="eyebrow" style="margin-top:8px;">${escapeHtml(city.toUpperCase())} - DAY ${e.day_index}</div>
      <h2 id="playSceneTitle" tabindex="-1" style="margin:4px 0 10px;color:#d6a04a;line-height:1.15;">${escapeHtml(e.title)}</h2>
      ${sceneIllustration(e)}
      <div class="chat-thread">
        <div class="bubble them">
          <div class="bubble-meta">${escapeHtml(sender)}</div>
          <div>${escapeHtml(e.preview)}</div>
        </div>
      </div>
      ${memoryCallback(e)}
      ${evidenceCallback(e)}
      <div class="eyebrow" style="color:#8c6834;">${e.full_unlocked ? 'FULL MEMORY - IMAGINED JOURNEY' : 'MEMORY'} (${escapeHtml(e.location.name)})</div>
      <div class="memory" style="margin:8px 0 10px;">${escapeHtml(e.memory)}</div>
      ${e.clue ? `<div class="clue-card"><span class="eyebrow">CLUE UNCOVERED</span>${escapeHtml(e.clue)}</div>` : ''}
      ${inferenceMarkup(e)}
      <div class="section-title" style="margin-top:12px;">How do you answer?</div>
      <div class="muted" style="font-size:12px;">Your tone shapes how the sender trusts you and how the story ends.</div>
      <div class="play-choices">
        ${e.choices.map(c => `
          <button type="button" class="choice play-choice" data-tone="${escapeAttr(c.tone)}" ${state.busy ? 'disabled' : ''}>
            <div class="choice-line">${escapeHtml(c.text)}</div>
            <div class="tone">${escapeHtml(c.tone)}</div>
          </button>`).join('')}
      </div>
      <button type="button" class="btn ghost play-secondary" id="playBackStartBtn">Back to message start</button>`;
    bindInference(e);
    root.querySelectorAll('.play-choice').forEach(btn => btn.addEventListener('click', () => playRespond(btn.dataset.tone)));
    document.getElementById('playBackStartBtn')?.addEventListener('click', () => {
      state.flow = { step: 'start', echo: null, result: null, sentText: '' };
      renderPlayFlow();
    });
    return;
  }

  if (step === 'outcome' && state.flow.result) {
    const r = state.flow.result;
    const e = state.flow.echo || {};
    const sender = pack.sender || 'Unknown sender';
    root.innerHTML = `
      <div class="eyebrow">${escapeHtml(city.toUpperCase())} - REPLY SENT</div>
      <h2 style="margin:6px 0 8px;color:#d6a04a;line-height:1.15;">${escapeHtml(e.title || 'Echo')} answered</h2>
      <div class="chat-thread">
        <div class="bubble you">
          <div class="bubble-meta">You - ${escapeHtml(r.tone)}</div>
          <div>${escapeHtml(state.flow.sentText)}</div>
        </div>
        <div class="bubble them">
          <div class="bubble-meta">${escapeHtml(sender)} - just now</div>
          <div id="playReplyText">${escapeHtml(r.reply)}</div>
        </div>
      </div>
      <div class="chips">
        ${r.token_awarded ? '<span class="chip good">+1 token</span>' : '<span class="chip">No token (unlock rule)</span>'}
        ${r.clue ? '<span class="chip">Clue saved</span>' : ''}
        <span class="chip">${progress.completed}/${progress.total} echoes</span>
      </div>
      ${(r.flags_added && r.flags_added.length) ? `<div class="clue-card"><span class="eyebrow">NEW THREADS</span>${r.flags_added.map(f => `<div>- ${escapeHtml(f.label)}</div>`).join('')}</div>` : ''}
      <div class="muted" style="font-size:12px;line-height:1.45;">Ending tendency: <strong>${escapeHtml(r.ending)}</strong> - ${escapeHtml(r.ending_summary)}</div>
      <div class="flow-actions">
        <button type="button" class="btn play-cta" id="playNextBtn">${r.pack_completed ? 'See how this city ends' : `Next echo: ${escapeHtml(r.next_echo_title || '')}`}</button>
        <button type="button" class="btn ghost play-secondary" id="playInboxBtn">Pick any echo in Inbox</button>
      </div>`;
    document.getElementById('playNextBtn')?.addEventListener('click', playNextStep);
    document.getElementById('playInboxBtn')?.addEventListener('click', () => {
      state.view = 'inbox';
      renderView();
    });
    document.getElementById('playNextBtn')?.focus();
    return;
  }

  // done step: city ending + fictional phone-message dispatch to the next city.
  const endingTitle = ENDING_TITLES[progress.ending] || progress.ending;
  const proposal = flowData && flowData.journey_proposal;
  const clues = ((flowData && flowData.clues) || []).filter(c => c.clue);
  root.innerHTML = `
    <div class="eyebrow">CITY COMPLETE - ${escapeHtml(city.toUpperCase())}</div>
    <h2 style="margin:6px 0 8px;color:#d6a04a;line-height:1.15;">${escapeHtml(endingTitle)}</h2>
    <p class="muted" style="line-height:1.5;margin-top:0;">${escapeHtml(progress.ending_summary)}</p>
    <div class="chips">
      <span class="chip good">${progress.tokens}/${progress.total} tokens</span>
      <span class="chip">${progress.completed}/${progress.total} echoes</span>
    </div>
    ${clues.length ? `<div class="section-title" style="margin-top:12px;">What you uncovered</div><div>${clues.map(c => `<div class="case-clue">${escapeHtml(c.clue)}</div>`).join('')}</div>` : ''}
    ${proposal ? `
    <div class="dispatch-card" style="margin-top:14px;">
      <div class="eyebrow">INCOMING MESSAGE - ${escapeHtml(proposal.city)}</div>
      <p class="msg">${escapeHtml(proposal.dispatch_message)}</p>
      <button type="button" class="btn play-cta" id="playJourneyBtn">Follow this message to ${escapeHtml(proposal.city)}</button>
    </div>` : ''}
    <div class="flow-actions">
      <button type="button" class="btn secondary" id="playReplayBtn">Replay ${escapeHtml(city)} from the start</button>
    </div>`;
  document.getElementById('playJourneyBtn')?.addEventListener('click', () => {
    if (proposal) switchCity(proposal.id, true, true);
  });
  document.getElementById('playReplayBtn')?.addEventListener('click', async () => {
    if (!confirm(`Reset progress in ${city} and play again from echo 1?`)) return;
    await api('/api/reset', { method: 'POST', body: '{}' });
    state.evidence = null;
    state.flow = { step: 'start', echo: null, result: null, sentText: '' };
    await refresh(null);
    toast(`${city} reset - ready to replay`);
  });
}

function renderCaseNotes() {
  const flowData = state.flowData;
  const pack = (flowData && flowData.active_pack) || state.data.active_pack || {};
  const clues = (flowData && flowData.clues) || [];
  const flags = (flowData && flowData.flags) || [];
  const progress = (flowData && flowData.progress) || { ...state.data.state, total: state.data.echoes.length };
  document.getElementById('detailContent').innerHTML = `
    <div class="eyebrow">CASE NOTES - ${escapeHtml((pack.city || 'CITY').toUpperCase())}</div>
    <h2 id="echoDetailTitle" tabindex="-1" style="margin:6px 0 8px;">${escapeHtml(pack.title || 'Mystery')}</h2>
    <p class="muted" style="font-size:13px;margin-top:0;">Clues and threads build up as you answer. Progress saves automatically.</p>
    <div class="chips">
      <span class="chip">${progress.completed}/${progress.total} echoes</span>
      <span class="chip good">${progress.tokens} tokens</span>
    </div>
    <div class="section-title" style="margin-top:14px;">Clues uncovered</div>
    <div>
      ${clues.map(c => c.clue
        ? `<div class="case-clue"><strong style="color:#d6a04a;">${escapeHtml(c.title)}</strong>${c.tone ? ` <span class="muted" style="font-size:11px;">(${escapeHtml(c.tone)})</span>` : ''}<br />${escapeHtml(c.clue)}</div>`
        : `<div class="case-clue muted">Unheard memory: ${escapeHtml(c.title)}</div>`).join('')}
    </div>
    <div class="section-title" style="margin-top:14px;">Threads from your replies</div>
    <div class="chips">
      ${flags.length ? flags.map(f => `<span class="case-flag">${escapeHtml(f.label)}</span>`).join('') : '<span class="muted" style="font-size:12px;">No threads yet - choose a tone to start one.</span>'}
    </div>
    <div style="margin-top:14px;padding:11px 12px;border:1px solid var(--line);border-radius:10px;background:var(--panel2);font-size:12px;line-height:1.5;">
      <strong style="color:#d6a04a;">Ending tendency: ${escapeHtml(progress.ending)}</strong><br />
      <span class="muted">${escapeHtml(progress.ending_summary)}</span>
    </div>
    <p class="muted" style="font-size:12px;margin-top:12px;line-height:1.5;">Play uses Story unlock automatically: full memory, token, no GPS, no daily wait. Prefer GPS visits, deduction, or picking specific echoes? Open <strong>Inbox</strong>.</p>`;
}

async function playOpenEcho(echoId = null) {
  if (state.busy) return;
  try {
    state.busy = true;
    const body = echoId ? { echo_id: echoId } : {};
    const res = await api('/api/play/open', { method: 'POST', body: JSON.stringify(body) });
    if (res.finished || !res.echo) {
      state.flow = { step: 'done', echo: null, result: null, sentText: '' };
    } else {
      state.flow = { step: 'scene', echo: res.echo, result: null, sentText: '' };
      state.selectedId = res.echo.id;
      state.selectedEcho = null;
    }
    state.view = 'play';
    state.busy = false;
    await refresh(null);
  } catch (error) {
    toast(error.message);
  } finally {
    state.busy = false;
  }
}

async function playRespond(tone) {
  if (state.busy || !state.flow.echo) return;
  const echo = state.flow.echo;
  const choice = echo.choices.find(c => c.tone === tone);
  try {
    state.busy = true;
    const result = await api('/api/respond', { method: 'POST', body: JSON.stringify({ echo_id: echo.id, tone }) });
    state.flow = { step: 'outcome', echo, result, sentText: choice ? choice.text : '' };
    state.view = 'play';
    state.busy = false;
    await refresh(null);
  } catch (error) {
    toast(error.message);
  } finally {
    state.busy = false;
  }
}

async function playNextStep() {
  if (state.busy) return;
  const result = state.flow.result;
  if (!result || result.pack_completed || !result.next_echo_id) {
    state.flow = { step: 'done', echo: null, result: null, sentText: '' };
    await refresh(null);
    return;
  }
  await playOpenEcho(result.next_echo_id);
}

async function refresh(selectId = state.selectedId) {
  const [data, flowData] = await Promise.all([api('/api/state'), api('/api/flow')]);
  state.data = data;
  state.flowData = flowData;
  if (flowData.finished && state.flow.step === 'start') {
    state.flow = { step: 'done', echo: null, result: null, sentText: '' };
  }
  renderStats();
  renderJourneyPanel();
  renderList();
  if (selectId) {
    state.selectedId = selectId;
    state.selectedEcho = await api(`/api/echo/${selectId}`);
  } else {
    state.selectedEcho = null;
  }
  renderView();
}

async function selectEcho(id) {
  try {
    state.selectedEcho = await api(`/api/echo/${id}`);
    state.selectedId = id;
    state.view = 'inbox';
    renderList();
    renderView();
    document.getElementById('echoDetailTitle')?.focus();
  } catch (error) {
    toast(error.message);
  }
}

async function unlockVisit(useGps = false) {
  if (!state.selectedId || state.busy) return;
  const payload = { echo_id: state.selectedId };
  if (useGps) {
    const player = state.player || await locateMe(false);
    if (!player) {
      toast('Location unavailable. Use demo visit or allow location access.');
      return;
    }
    payload.lat = player.lat;
    payload.lng = player.lng;
  } else {
    payload.demo = true;
  }
  try {
    state.busy = true;
    const response = await api('/api/unlock/visit', { method: 'POST', body: JSON.stringify(payload) });
    toast(`Unlocked by visit (${response.distance_m.toFixed(1)} m)`);
    await refresh(state.selectedId);
    document.querySelector('#detailContent .choice:not(:disabled)')?.focus();
  } catch (error) {
    toast(error.message);
  } finally {
    state.busy = false;
  }
}

async function unlockStory() {
  if (!state.selectedId || state.busy) return;
  try {
    state.busy = true;
    await api('/api/unlock/story', { method: 'POST', body: JSON.stringify({ echo_id: state.selectedId }) });
    toast('Story unlocked — full memory, no travel');
    await refresh(state.selectedId);
    document.querySelector('#detailContent .choice:not(:disabled)')?.focus();
  } catch (error) {
    toast(error.message);
  } finally {
    state.busy = false;
  }
}

async function unlockDeduction() {
  if (!state.selectedId || state.busy) return;
  try {
    state.busy = true;
    await api('/api/unlock/deduction', { method: 'POST', body: JSON.stringify({ echo_id: state.selectedId }) });
    toast('Unlocked by deduction');
    await refresh(state.selectedId);
    document.querySelector('#detailContent .choice:not(:disabled)')?.focus();
  } catch (error) {
    toast(error.message);
  } finally {
    state.busy = false;
  }
}

async function respond(tone) {
  if (!state.selectedId || state.busy) return;
  try {
    state.busy = true;
    const response = await api('/api/respond', { method: 'POST', body: JSON.stringify({ echo_id: state.selectedId, tone }) });
    toast(`Saved response. Ending: ${response.ending}`);
    await refresh(state.selectedId);
    document.getElementById('echoDetailTitle')?.focus();
  } catch (error) {
    toast(error.message);
  } finally {
    state.busy = false;
  }
}

async function resetSave() {
  if (!confirm('Reset local save?')) return;
  await api('/api/reset', { method: 'POST', body: '{}' });
  state.evidence = null;
  state.selectedId = null;
  state.selectedEcho = null;
  state.flow = { step: 'start', echo: null, result: null, sentText: '' };
  state.view = 'play';
  await refresh(null);
  toast('Local save reset');
}

document.getElementById('resetBtn').addEventListener('click', resetSave);
document.querySelectorAll('.nav-btn').forEach(btn => btn.addEventListener('click', () => {
  state.view = btn.dataset.screen;
  renderView();
}));

refresh().catch(error => {
  document.getElementById('screenContent').innerHTML = `
    <div class="empty">
      <div class="eyebrow">OFFLINE</div>
      <h2>Local server unavailable</h2>
      <p class="muted">The app shell is cached, but saves and game rules live on the local Python server. Start it with <code>py serve.py --host 0.0.0.0 --port 8765</code>, then reopen this app.</p>
    </div>`;
  document.getElementById('detailContent').textContent = error.message;
});

// Cache only the static UI shell; /api/* always goes to the local server.
if ('serviceWorker' in navigator && window.isSecureContext) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => { /* offline shell is optional */ });
  });
}
 
// Authored visual and inference beats for the Old Harbor vertical slice.
function sceneIllustration(echo) {
  if (state.data.active_pack?.id !== 'pilot-city') return '';
  const art = {
    echo_001: '<circle cx="120" cy="51" r="32"/><circle cx="120" cy="51" r="27"/><path d="M120 26v25l15 10 M120 19v6 M120 77v6 M88 51h6 M146 51h6 M89 91V14h62v77 M79 91h82"/>',
    echo_002: '<path d="M45 88V29l75-17 75 17v59 M37 88h166 M48 35h144v27H48z M57 69h126v19 M72 69v19 M168 69v19 M82 43h76 M91 52h58"/>',
  }[echo.id];
  if (!art) return '';
  return `<div class="scene-art" aria-hidden="true"><svg viewBox="0 0 240 105" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${art}</svg></div>`;
}

function inferenceAvailable(echo) {
  return state.data.active_pack?.id === 'pilot-city' && echo.id === 'echo_002';
}

function inferenceMarkup(echo) {
  if (!inferenceAvailable(echo)) return '';
  const evidence = state.evidence ??= { selected: [], solved: false, feedback: '', skipped: false };
  if (evidence.solved) return '<div class="clue-card"><span class="eyebrow">Connection found</span>The ticket and notebook place Tomas in Mara’s story.</div>';
  if (evidence.skipped) return '';
  const cards = [['ticket', 'Torn cinema ticket'], ['notebook', 'Tomas’s notebook'], ['shadow', 'Shadow at the clock']];
  return `<section class="inference" aria-label="Connect evidence">
    <strong>Connect the evidence</strong><p class="muted">Which two items establish the cinema connection?</p>
    <div class="evidence-options">${cards.map(([id, label]) => `<button type="button" class="choice evidence-btn" data-evidence="${id}" aria-pressed="${evidence.selected.includes(id)}">${label}</button>`).join('')}</div>
    <p class="muted" role="status">${escapeHtml(evidence.feedback)}</p>
    <button type="button" class="btn secondary" id="checkEvidence" ${evidence.selected.length !== 2 ? 'disabled' : ''}>Check connection</button>
    <button type="button" class="btn ghost" id="skipEvidence">Skip for now</button>
  </section>`;
}

function bindInference(echo) {
  if (!inferenceAvailable(echo) || state.evidence?.solved || state.evidence?.skipped) return;
  document.querySelectorAll('[data-evidence]').forEach(button => button.addEventListener('click', () => {
    const id = button.dataset.evidence;
    const selected = state.evidence.selected;
    state.evidence.selected = selected.includes(id) ? selected.filter(item => item !== id) : selected.length < 2 ? [...selected, id] : selected;
    state.evidence.feedback = '';
    renderPlayFlow();
    document.querySelector(`[data-evidence="${id}"]`)?.focus();
  }));
  document.getElementById('checkEvidence')?.addEventListener('click', () => {
    const selected = state.evidence.selected;
    state.evidence.solved = selected.includes('ticket') && selected.includes('notebook');
    state.evidence.feedback = state.evidence.solved ? '' : 'Look for the two objects that share a matching detail. Try again.';
    if (!state.evidence.solved) state.evidence.selected = [];
    renderPlayFlow();
    document.getElementById('playSceneTitle')?.focus();
  });
  document.getElementById('skipEvidence')?.addEventListener('click', () => {
    state.evidence.skipped = true;
    renderPlayFlow();
    document.querySelector('.play-choice')?.focus();
  });
}

function memoryCallback(echo) {
  if (state.data.active_pack?.id !== 'pilot-city' || echo.id !== 'echo_003') return '';
  const flags = (state.flowData?.flags || []).map(flag => flag.id);
  const line = flags.includes('act1_soft') ? 'Mara remembers your kindness. She trusts you enough to leave directions.' :
    flags.includes('act1_probe') ? 'Mara keeps her voice low after your questions at the clock.' :
    flags.includes('act1_withhold') ? 'Mara fills the silence you left on the line.' : '';
  return line ? `<div class="memory-callback"><span class="eyebrow">Earlier on the line</span>${line}</div>` : '';
}

document.getElementById('controlsToggle').addEventListener('click', event => {
  const button = event.currentTarget;
  const expanded = button.getAttribute('aria-expanded') !== 'true';
  button.setAttribute('aria-expanded', String(expanded));
  document.getElementById('sidebarControls').classList.toggle('expanded', expanded);
});

function evidenceCallback(echo) {
  if (state.data.active_pack?.id !== 'pilot-city' || echo.id !== 'echo_003' || !state.evidence?.solved) return '';
  return '<div class="memory-callback"><span class="eyebrow">Your connection</span>The matching ticket gives you a reason to look for the name Tomas beneath the bridge.</div>';
}
