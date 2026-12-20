const state = {
  data: null,
  selectedId: null,
  selectedEcho: null,
  view: 'inbox',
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

function updateNav() {
  const active = state.view === 'map' || state.view === 'archive' ? state.view : 'inbox';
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
  document.getElementById('screenTitle').textContent = 'Inbox';
  document.getElementById('screenContent').innerHTML = `
    <div class="empty">
      <div class="eyebrow">INBOX</div>
      <h2>One echo at a time</h2>
      <p class="muted">Select an echo from the left. Visit unlock gives a token. Deduction unlock gives the standard memory but no token.</p>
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
  const memory = e.unlocked_mode === 'visit'
    ? e.full_memory
    : e.unlocked_mode === 'deduction'
      ? e.standard_memory
      : e.preview;
  const distance = state.player ? haversineM(state.player.lat, state.player.lng, e.location.lat, e.location.lng) : null;
  const within = distance !== null && distance <= e.location.radius_m;
  document.getElementById('screenContent').innerHTML = `
    <div class="eyebrow">ECHO ${escapeHtml(e.id.replace('echo_', ''))}</div>
    <h2 style="margin:6px 0 8px;color:#d6a04a;font-size:30px;line-height:1.1">${escapeHtml(e.title)}</h2>
    <div class="muted" style="margin-bottom:14px;">${escapeHtml(e.location.name)}</div>
    <div class="memory">${escapeHtml(memory)}</div>
    <div class="muted" style="font-size:13px;">${e.unlocked_mode ? `Unlocked by ${escapeHtml(e.unlocked_mode)}.` : 'Locked. Use browser GPS or the demo visit fallback, or unlock by deduction.'}</div>
    <div class="geo-status" role="status" aria-live="polite">${escapeHtml(gpsStatusText(e))}</div>`;

  document.getElementById('detailContent').innerHTML = `
    <div class="eyebrow">ECHO DETAIL</div>
    <h2 id="echoDetailTitle" tabindex="-1">${escapeHtml(e.title)}</h2>
    <div class="meta muted">${escapeHtml(e.location.name)} · lat ${e.location.lat}, lng ${e.location.lng} · radius ${e.location.radius_m}m</div>
    <div class="kv"><div class="muted">Status</div><div>${e.completed ? 'Completed' : e.unlocked_mode ? 'Unlocked (' + escapeHtml(e.unlocked_mode) + ')' : 'Locked'}</div></div>
    <div class="kv"><div class="muted">Your distance</div><div>${distance === null ? 'Use browser location to check' : `${distance.toFixed(1)} m (${within ? 'within' : 'outside'} ${e.location.radius_m} m)`}</div></div>
    <div class="kv"><div class="muted">Unlock rule</div><div>Visit = full memory + token. Deduction = standard memory, no token.</div></div>
    <div class="actions">
      <button type="button" class="btn" id="gpsBtn" ${canUnlock ? '' : 'disabled'}>Unlock with my GPS</button>
      <button type="button" class="btn secondary" id="visitBtn" ${canUnlock ? '' : 'disabled'}>Demo visit (at location)</button>
      <button type="button" class="btn secondary" id="deductionBtn" ${canUnlock ? '' : 'disabled'}>Unlock by deduction</button>
    </div>
    <div class="geo-status" role="status" aria-live="polite">${escapeHtml(gpsStatusText(e))}</div>
    <div class="section-title">Respond</div>
    <div class="muted" style="margin-bottom:10px;">Choose a tone. Response is saved immediately and affects ending tendency.</div>
    <div class="choices">
      ${e.choices.map(c => `
        <button type="button" class="choice" data-tone="${escapeAttr(c.tone)}" ${canRespond ? '' : 'disabled'}>
          <div class="tone">${escapeHtml(c.tone)}</div>
          <div>${escapeHtml(c.text)}</div>
        </button>`).join('')}
    </div>`;

  const gpsBtn = document.getElementById('gpsBtn');
  const visitBtn = document.getElementById('visitBtn');
  const deductionBtn = document.getElementById('deductionBtn');
  if (gpsBtn) gpsBtn.addEventListener('click', () => unlockVisit(true));
  if (visitBtn) visitBtn.addEventListener('click', () => unlockVisit(false));
  if (deductionBtn) deductionBtn.addEventListener('click', unlockDeduction);
  document.querySelectorAll('.choice').forEach(btn => btn.addEventListener('click', () => respond(btn.dataset.tone)));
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
  document.getElementById('screenTitle').textContent = 'Map';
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
    <div class="eyebrow">MAP · PILOT CITY</div>
    <h2 style="margin:6px 0 8px;color:#d6a04a;">Find the echo</h2>
    <p class="muted" style="margin-top:0;">Pins are echo locations. Request browser location to see your distance, then open a location to unlock it.</p>
    <div class="map-toolbar">
      <button type="button" class="btn" id="geoBtn">Use my location</button>
      <span class="geo-status" role="status" aria-live="polite">${escapeHtml(gpsStatusText())}</span>
    </div>
    <div class="map-canvas" role="group" aria-label="Schematic map of echo locations">
      <span class="map-axis map-axis-n">N</span>
      ${pins}
      ${playerMarker}
    </div>
    <div class="map-legend"><span class="legend-dot available"></span> available <span class="legend-dot unlocked"></span> unlocked <span class="legend-dot completed"></span> done <span class="legend-dot player"></span> you</div>
    <div class="map-list" aria-label="Echo locations">${locationList}</div>`;

  document.getElementById('detailContent').innerHTML = `
    <div class="eyebrow">LOCATION LOOP</div>
    <h2>Real GPS, safe fallback</h2>
    <p class="muted">The browser asks for your location only when you press <strong>Use my location</strong> or <strong>Unlock with my GPS</strong>. The server still enforces the 40 m visit radius.</p>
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
    <p class="muted">Visit unlocks add tokens; deduction unlocks do not.</p>`;
  document.querySelectorAll('#screenContent .echo-item').forEach(btn => btn.addEventListener('click', () => selectEcho(btn.dataset.id)));
}

function renderView() {
  updateNav();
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

async function refresh(selectId = state.selectedId) {
  state.data = await api('/api/state');
  renderStats();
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
  state.selectedId = null;
  state.selectedEcho = null;
  state.view = 'inbox';
  await refresh(null);
  toast('Local save reset');
}

document.getElementById('resetBtn').addEventListener('click', resetSave);
document.querySelectorAll('.nav-btn').forEach(btn => btn.addEventListener('click', () => {
  state.view = btn.dataset.screen;
  renderView();
}));

refresh().catch(error => {
  document.getElementById('detailContent').textContent = error.message;
});
