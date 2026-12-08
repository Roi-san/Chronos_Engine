const OVERLAY_TAG = 'chronos-onboarding';
let stylesInjected = false;

function apiBase(){
  const origin = window.location.origin;
  if (!origin || origin === 'null' || origin.startsWith('file:')) return 'http://127.0.0.1:7357';
  return origin;
}

async function apiRequest(path, { method = 'GET', body } = {}){
  const opts = { method, headers: {} };
  if (body !== undefined){
    opts.body = JSON.stringify(body);
    opts.headers['Content-Type'] = 'application/json';
  }
  const resp = await fetch(apiBase() + path, opts);
  const text = await resp.text();
  let data = text;
  try { data = JSON.parse(text); } catch {}
  if (!resp.ok || (data && data.ok === false)){
    const err = (data && (data.error || data.stderr)) || text || `HTTP ${resp.status}`;
    throw new Error(err);
  }
  return data;
}

function injectStyles(){
  if (stylesInjected) return;
  const style = document.createElement('style');
  style.textContent = `
    .onboarding-overlay {
      position: fixed;
      inset: 0;
      background: var(--chronos-overlay-gradient);
      z-index: 1200;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: clamp(16px,3vw,32px);
      backdrop-filter: var(--chronos-overlay-blur);
    }
    .onboarding-shell {
      width: min(960px, 96vw);
      height: min(94vh, 860px);
      max-height: 94vh;
      background: linear-gradient(140deg, var(--chronos-surface-strong), rgba(3,5,12,0.98));
      border: 1px solid rgba(122,162,247,0.25);
      border-radius: 24px;
      box-shadow: 0 30px 90px rgba(0,0,0,0.65);
      display: grid;
      grid-template-rows: auto minmax(0, 1fr) auto auto;
      color: var(--chronos-text);
      padding: clamp(20px, 3vw, 32px);
      gap: 18px;
      position: relative;
    }
    .onboarding-header {
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .onboarding-hero {
      display: flex;
      align-items: center;
      gap: 18px;
      padding: 18px;
      border-radius: 18px;
      background: linear-gradient(120deg, rgba(15,24,54,0.9), rgba(10,14,30,0.9));
      border: 1px solid rgba(122,162,247,0.2);
      position: relative;
      overflow: hidden;
    }
    .onboarding-hero::after {
      content: "";
      position: absolute;
      inset: -60% auto auto 65%;
      width: 360px;
      height: 360px;
      background: radial-gradient(circle, rgba(73,120,255,0.35), transparent 60%);
      opacity: 0.8;
      pointer-events: none;
    }
    .onboarding-hero-icon {
      position: relative;
      width: 82px;
      height: 82px;
      flex-shrink: 0;
      border-radius: 22px;
      background: linear-gradient(150deg, rgba(150,174,255,0.2), rgba(58,94,255,0.35));
      border: 1px solid rgba(255,255,255,0.08);
      display: flex;
      align-items: center;
      justify-content: center;
      color: var(--chronos-text-soft);
      z-index: 1;
    }
    .onboarding-hero-icon svg {
      width: 52px;
      height: 52px;
      stroke: currentColor;
    }
    .onboarding-hero-copy {
      display: flex;
      flex-direction: column;
      gap: 6px;
      position: relative;
      z-index: 1;
    }
    .onboarding-badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--chronos-text-soft);
      background: var(--chronos-accent-soft);
      border-radius: 999px;
      padding: 4px 10px;
    }
    .onboarding-hero-copy h1 {
      margin: 0;
      font-size: clamp(22px, 3vw, 30px);
    }
    .onboarding-hero-copy p {
      margin: 0;
      color: var(--chronos-text-muted);
    }
    .onboarding-progress {
      font-size: 13px;
      color: var(--chronos-text-muted);
      letter-spacing: 0.05em;
      text-transform: uppercase;
    }
    .onboarding-stepper {
      display: flex;
      gap: 10px;
      overflow-x: auto;
      padding-bottom: 6px;
    }
    .onboarding-stepper::-webkit-scrollbar {
      height: 6px;
    }
    .onboarding-stepper::-webkit-scrollbar-thumb {
      background: rgba(255,255,255,0.15);
      border-radius: 999px;
    }
    .stepper-node {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 8px 16px;
      border-radius: 14px;
      border: 1px solid rgba(255,255,255,0.12);
      background: rgba(12,16,28,0.75);
      color: var(--chronos-text-soft);
      cursor: pointer;
      transition: border-color 140ms ease, background 140ms ease, color 140ms ease;
      font-size: 13px;
      min-width: 140px;
    }
    .stepper-node .step-index {
      width: 30px;
      height: 30px;
      border-radius: 50%;
      background: rgba(255,255,255,0.08);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-weight: 600;
      color: var(--chronos-text);
    }
    .stepper-node .stepper-title {
      font-weight: 600;
      color: inherit;
    }
    .stepper-node.active {
      border-color: var(--chronos-accent);
      background: var(--chronos-accent-gradient);
      color: #fff;
      box-shadow: var(--chronos-accent-glow);
    }
    .stepper-node.active .step-index {
      background: rgba(255,255,255,0.2);
    }
    .stepper-node.completed {
      border-color: var(--chronos-success);
      color: var(--chronos-success);
      background: var(--chronos-success-soft);
    }
    .stepper-node.completed .step-index {
      background: rgba(70,171,128,0.3);
      color: #fff;
    }
    .onboarding-content {
      flex: 1;
      background: rgba(7,10,20,0.82);
      border: 1px solid rgba(30,42,71,0.75);
      border-radius: 20px;
      padding: 18px;
      display: flex;
      min-height: 0;
    }
    .onboarding-body {
      flex: 1;
      overflow: auto;
      padding-right: 6px;
    }
    .onboarding-body::-webkit-scrollbar {
      width: 6px;
    }
    .onboarding-body::-webkit-scrollbar-thumb {
      background: rgba(255,255,255,0.15);
      border-radius: 999px;
    }
    .onboarding-body p {
      color: var(--chronos-text);
      line-height: 1.6;
    }
    .onboarding-body input:not([type="checkbox"]):not([type="radio"]),
    .onboarding-body textarea,
    .onboarding-body select {
      border-radius: 10px;
      border: 1px solid var(--chronos-border-strong);
      padding: 8px 10px;
      background: rgba(9,14,22,0.82);
      color: var(--chronos-text);
      box-shadow: inset 0 1px 0 rgba(255,255,255,0.04);
    }
    .onboarding-body input::placeholder,
    .onboarding-body textarea::placeholder {
      color: var(--chronos-text-muted);
      opacity: 0.85;
    }
    .onboarding-body input:focus,
    .onboarding-body textarea:focus,
    .onboarding-body select:focus {
      outline: none;
      border-color: var(--chronos-accent);
      box-shadow: 0 0 0 2px rgba(122,162,247,0.22);
    }
    .onboarding-body input[type="checkbox"],
    .onboarding-body input[type="radio"] {
      accent-color: var(--chronos-accent);
    }
    .onboarding-body button {
      border: 1px solid rgba(255,255,255,0.18);
      border-radius: 10px;
      padding: 7px 11px;
      background: rgba(12,16,28,0.9);
      color: var(--chronos-text);
      cursor: pointer;
      transition: transform 120ms ease, border-color 120ms ease, background 120ms ease;
    }
    .onboarding-body button:hover:not(:disabled) {
      border-color: rgba(122,162,247,0.65);
      background: rgba(22,30,48,0.95);
      transform: translateY(-1px);
    }
    .onboarding-body button:disabled {
      opacity: 0.55;
      cursor: not-allowed;
      transform: none;
    }
    .onboarding-body pre {
      border-radius: 10px;
      border: 1px solid var(--chronos-border-strong);
      background: rgba(8,12,20,0.82);
      color: var(--chronos-text-soft);
      padding: 10px;
    }
    .onboarding-footer {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-top: auto;
    }
    .wizard-status-line {
      font-size: 13px;
      color: var(--chronos-text-soft);
      min-height: 24px;
      padding: 10px 14px;
      background: rgba(21,28,46,0.85);
      border-radius: 12px;
      border: 1px solid rgba(41,55,92,0.8);
      flex: 1;
    }
    .onboarding-bottom-nav {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      justify-content: flex-end;
      margin-top: -4px;
    }
    .onboarding-bottom-nav button {
      border: 1px solid rgba(255,255,255,0.18);
      border-radius: 12px;
      padding: 10px 18px;
      background: rgba(12,14,24,0.9);
      color: inherit;
      cursor: pointer;
      font-size: 15px;
      transition: transform 120ms ease, border-color 120ms ease, background 120ms ease;
    }
    .onboarding-bottom-nav button:disabled {
      opacity: 0.5;
      cursor: not-allowed;
      transform: none;
    }
    .onboarding-bottom-nav button:hover:not(:disabled) {
      border-color: rgba(255,255,255,0.35);
      transform: translateY(-1px);
    }
    .onboarding-bottom-nav button.primary {
      background: var(--chronos-accent-gradient);
      border-color: rgba(143,168,255,0.45);
      color: #fff;
      box-shadow: var(--chronos-accent-glow);
    }
    .onboarding-bottom-nav button.back-btn {
      background: rgba(12,16,28,0.6);
    }
    .onboarding-bottom-nav button.skip-btn {
      border-color: transparent;
      color: var(--chronos-text-soft);
      background: transparent;
    }
    .wizard-form {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .wizard-form label {
      display: flex;
      flex-direction: column;
      gap: 4px;
      font-size: 14px;
      color: var(--chronos-text);
    }
    .wizard-form input, .wizard-form textarea, .wizard-form select {
      border-radius: 8px;
      border: 1px solid var(--chronos-border-strong);
      padding: 8px 10px;
      background: rgba(9,14,22,0.7);
      color: inherit;
    }
    .list-card {
      border: 1px solid var(--chronos-border-strong);
      border-radius: 12px;
      padding: 12px;
      margin-top: 10px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      background: rgba(11,16,25,0.7);
    }
    .list-row {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .list-row input {
      flex: 1;
    }
    .pill {
      display: inline-flex;
      gap: 6px;
      align-items: center;
      padding: 4px 10px;
      border-radius: 999px;
      background: rgba(59,100,255,0.15);
      color: var(--chronos-text-soft);
      font-size: 13px;
    }
    .status-values {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .status-values .value-row {
      display: grid;
      grid-template-columns: 140px 1fr auto;
      gap: 8px;
      align-items: center;
    }
    .status-values .value-row input {
      width: 100%;
    }
    .status-values .value-row button {
      padding: 6px 10px;
      border-radius: 8px;
      border: 1px solid var(--chronos-border-strong);
      background: var(--chronos-surface-strong);
      color: inherit;
      cursor: pointer;
    }
    .items-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill,minmax(240px,1fr));
      gap: 12px;
      margin-top: 12px;
    }
    .items-grid label {
      border: 1px solid var(--chronos-border-strong);
      border-radius: 12px;
      padding: 10px;
      background: rgba(7,12,20,0.7);
      cursor: pointer;
    }
  `;
  document.head.appendChild(style);
  stylesInjected = true;
}

const state = {
  nickname: '',
  profile: null,
  categories: [],
  statuses: [],
  statusValues: {},
  currentStatus: {},
  preferences: {},
  // What this run really saved, for the last step (issue 32: it used to list
  // example items that were never created).
  saved: [],
};

function noteSaved(text){
  if (!state.saved.includes(text)) state.saved.push(text);
}

function statusSlug(name){
  return (name || '').toLowerCase().replace(/\s+/g, '_');
}
function statusRootKey(name){
  return (name || '')
    .split(' ')
    .map(part => part ? part[0].toUpperCase() + part.slice(1) : '')
    .join('_') + '_Settings';
}

async function loadProfile(){
  const data = await apiRequest('/api/profile');
  state.profile = data.profile || {};
  state.nickname = state.profile.nickname || state.nickname || 'Pilot';
}

async function saveProfile(nickname){
  await apiRequest('/api/profile', { method: 'POST', body: { nickname } });
  state.nickname = nickname;
}

async function loadCategories(){
  const data = await apiRequest('/api/settings?file=category_settings.yml');
  const categories = data.data?.Category_Settings || {};
  state.categories = Object.entries(categories)
    .sort((a, b) => (a[1].value || 0) - (b[1].value || 0))
    .map(([name, meta]) => ({
      name,
      description: meta.Description || '',
    }));
}

async function saveCategories(){
  const payload = {};
  state.categories.forEach((cat, idx) => {
    if (!cat.name) return;
    payload[cat.name] = {
      value: idx + 1,
      Description: cat.description || '',
    };
  });
  await apiRequest('/api/settings', {
    method: 'POST',
    body: { file: 'category_settings.yml', data: { Category_Settings: payload } },
  });
}

async function loadStatuses(){
  const data = await apiRequest('/api/settings?file=status_settings.yml');
  const entries = (data.data?.Status_Settings || []).slice().sort((a, b) => (a.Rank || 0) - (b.Rank || 0));
  state.statuses = entries.map(entry => ({
    name: entry.Name,
    description: entry.Description || '',
  }));
  for (const entry of state.statuses){
    const slug = statusSlug(entry.name);
    try {
      const valuesData = await apiRequest(`/api/settings?file=${slug}_settings.yml`);
      const rootVal = Object.values(valuesData.data || {})[0] || {};
      const arr = Object.entries(rootVal)
        .sort((a, b) => (a[1].value || 0) - (b[1].value || 0))
        .map(([label, meta]) => ({ label, description: meta.description || '' }));
      state.statusValues[slug] = arr;
    } catch {
      state.statusValues[slug] = [];
    }
  }
  const statusResp = await apiRequest('/api/status/current').catch(()=>({status:{}}));
  state.currentStatus = statusResp.status || {};
}

async function saveStatuses(){
  const payload = state.statuses.map((entry, idx) => ({
    Name: entry.name,
    Description: entry.description || '',
    Rank: idx + 1,
  }));
  await apiRequest('/api/settings', {
    method: 'POST',
    body: { file: 'status_settings.yml', data: { Status_Settings: payload } },
  });
  for (const entry of state.statuses){
    const slug = statusSlug(entry.name);
    const values = state.statusValues[slug] || [];
    const map = {};
    values.forEach((val, idx) => {
      if (!val.label) return;
      map[val.label] = {
        value: idx + 1,
        description: val.description || '',
      };
    });
    await apiRequest('/api/settings', {
      method: 'POST',
      body: { file: `${slug}_settings.yml`, data: { [statusRootKey(entry.name)]: map } },
    });
  }
}

async function updateCurrentStatus(){
  await apiRequest('/api/status/update', { method: 'POST', body: state.currentStatus });
}

async function loadPreferences(){
  const data = await apiRequest('/api/preferences');
  state.preferences = data.preferences || {};
}

async function savePreferences(){
  await apiRequest('/api/preferences', { method: 'POST', body: state.preferences });
}

// Steps 4 and 5 used to clone example items ("Weekday Example", "Learn Guitar
// Example", ...) through /api/item/copy. alpha_v0.3 no longer ships them, the
// server answered 200 for every missing one (issue 23) and the last step listed
// them as created (issue 32). The steps now open the wizards that build the real
// thing and show what exists on disk.

// Names of the user's day templates (kind 'template') or items, or null when the
// server could not be asked.
async function listNames(kind, type){
  try {
    if (kind === 'template'){
      const data = await apiRequest(`/api/template/list?type=${encodeURIComponent(type)}`);
      return Array.isArray(data?.templates) ? data.templates.map(String) : [];
    }
    const data = await apiRequest(`/api/items?type=${encodeURIComponent(type)}`);
    return (Array.isArray(data?.items) ? data.items : []).map(i => String(i?.name || '')).filter(Boolean);
  } catch {
    return null;
  }
}

// Opens another wizard on top of onboarding (Home does the same).
async function openWizard(name){
  if (typeof window.ChronosLaunchWizard === 'function') return window.ChronosLaunchWizard(name);
  const mod = await import(`../${name}/index.js`);
  return mod.launch({ bus: window.ChronosBus }, {});
}

// Calls onClose whenever another wizard's overlay is removed (closed or finished),
// while `container` is still on the page. Returns a function that stops watching.
function watchOtherWizards(container, onClose){
  const observer = new MutationObserver((records) => {
    if (!document.body.contains(container)){ observer.disconnect(); return; }
    const closed = records.some(r => [...r.removedNodes].some(n =>
      n instanceof Element && n.classList.contains('chronos-wizard-overlay') && !n.classList.contains('onboarding-overlay')));
    if (closed) onClose();
  });
  observer.observe(document.body, { childList: true });
  return () => observer.disconnect();
}

function describeNames(names, none){
  if (names === null) return 'Could not check right now.';
  return names.length ? names.join(', ') : none;
}

function wizardButton(label, wizard, ctx){
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.textContent = label;
  btn.addEventListener('click', async () => {
    try { await openWizard(wizard); }
    catch (err){ ctx.setStatus(`Could not open ${label.replace(/^Open /, '')}: ${err?.message || err}`); }
  });
  return btn;
}

async function runCli(command, args = [], properties = {}){
  return apiRequest('/api/cli', { method: 'POST', body: { command, args, properties } });
}

function buildListRow(cat, idx, onChange){
  const row = document.createElement('div');
  row.className = 'list-row';
  const name = document.createElement('input');
  name.placeholder = 'Name';
  name.value = cat.name || '';
  name.addEventListener('input', ()=> {
    cat.name = name.value;
    onChange?.();
  });
  const desc = document.createElement('input');
  desc.placeholder = 'Description';
  desc.value = cat.description || '';
  desc.addEventListener('input', ()=> {
    cat.description = desc.value;
    onChange?.();
  });
  const up = document.createElement('button');
  up.textContent = '↑';
  up.addEventListener('click', ()=> {
    if (idx === 0) return;
    const tmp = state.categories[idx-1];
    state.categories[idx-1] = cat;
    state.categories[idx] = tmp;
    onChange?.(true);
  });
  const down = document.createElement('button');
  down.textContent = '↓';
  down.addEventListener('click', ()=> {
    if (idx === state.categories.length - 1) return;
    const tmp = state.categories[idx+1];
    state.categories[idx+1] = cat;
    state.categories[idx] = tmp;
    onChange?.(true);
  });
  const remove = document.createElement('button');
  remove.textContent = '✕';
  remove.addEventListener('click', ()=> {
    state.categories.splice(idx, 1);
    onChange?.(true);
  });
  row.append(name, desc, up, down, remove);
  return row;
}

function renderCategoryStep(ctx){
  const container = ctx.container;
  container.innerHTML = '';
  const info = document.createElement('p');
  info.textContent = 'Drag/adjust the order so Chronos knows what matters first. These categories drive filters and template scoring.';
  container.appendChild(info);
  const listCard = document.createElement('div');
  listCard.className = 'list-card';
  container.appendChild(listCard);
  const rebuild = (force=false)=>{
    listCard.innerHTML = '';
    state.categories.forEach((cat, idx) => {
      listCard.appendChild(buildListRow(cat, idx, (needRebuild)=> { if (needRebuild) rebuild(true); }));
    });
  };
  rebuild();
  const addBtn = document.createElement('button');
  addBtn.textContent = 'Add Category';
  addBtn.addEventListener('click', ()=> {
    state.categories.push({ name: '', description: '' });
    rebuild(true);
  });
  container.appendChild(addBtn);
  return {
    async beforeNext(){
      await saveCategories();
      noteSaved('Life categories and their order');
      ctx.setStatus('Categories saved.');
      return true;
    }
  };
}

function renderStatusStep(ctx){
  const container = ctx.container;
  container.innerHTML = '';
  const wrap = document.createElement('div');
  wrap.style.display = 'grid';
  wrap.style.gridTemplateColumns = '240px 1fr';
  wrap.style.gap = '16px';
  container.appendChild(wrap);

  let activeIdx = 0;
  const list = document.createElement('div');
  list.className = 'list-card';
  const detail = document.createElement('div');
  detail.className = 'list-card';
  wrap.append(list, detail);

  function select(idx){
    activeIdx = idx;
    renderList();
    renderDetail();
  }

  function renderList(){
    list.innerHTML = '';
    state.statuses.forEach((entry, idx) => {
      const row = document.createElement('div');
      row.className = 'list-row';
      row.style.cursor = 'pointer';
      row.style.background = idx === activeIdx ? 'rgba(59,100,255,0.15)' : '';
      row.addEventListener('click', ()=> select(idx));
      const label = document.createElement('span');
      label.textContent = entry.name;
      row.appendChild(label);
      const up = document.createElement('button'); up.textContent='↑';
      up.addEventListener('click', (ev)=> { ev.stopPropagation(); if (idx>0){ const tmp = state.statuses[idx-1]; state.statuses[idx-1]=entry; state.statuses[idx]=tmp; select(idx-1);} });
      const down = document.createElement('button'); down.textContent='↓';
      down.addEventListener('click', (ev)=> { ev.stopPropagation(); if (idx<state.statuses.length-1){ const tmp = state.statuses[idx+1]; state.statuses[idx+1]=entry; state.statuses[idx]=tmp; select(idx+1);} });
      const remove = document.createElement('button'); remove.textContent='✕';
      remove.addEventListener('click', (ev)=> { ev.stopPropagation(); state.statuses.splice(idx,1); if (activeIdx>=state.statuses.length) activeIdx=Math.max(0,state.statuses.length-1); select(activeIdx); });
      row.append(up, down, remove);
      list.appendChild(row);
    });
    const add = document.createElement('button');
    add.textContent = 'Add Status';
    add.addEventListener('click', ()=> {
      state.statuses.push({ name: `Status ${state.statuses.length+1}`, description: '' });
      state.statusValues[statusSlug(`Status ${state.statuses.length}`)] = [];
      select(state.statuses.length-1);
    });
    list.appendChild(add);
  }

  function renderDetail(){
    detail.innerHTML = '';
    if (!state.statuses.length){
      const empty = document.createElement('p');
      empty.textContent = 'Add at least one status dimension.';
      detail.appendChild(empty);
      return;
    }
    const entry = state.statuses[activeIdx];
    const nameInput = document.createElement('input');
    nameInput.value = entry.name;
    let lastSlug = statusSlug(entry.name);
    nameInput.addEventListener('input', ()=> {
      entry.name = nameInput.value;
      const newSlug = statusSlug(entry.name);
      if (newSlug !== lastSlug){
        state.statusValues[newSlug] = state.statusValues[lastSlug] || state.statusValues[newSlug] || [];
        if (newSlug !== lastSlug){
          delete state.statusValues[lastSlug];
        }
        lastSlug = newSlug;
      }
    });
    const descInput = document.createElement('textarea');
    descInput.value = entry.description || '';
    descInput.rows = 2;
    descInput.addEventListener('input', ()=> entry.description = descInput.value);
    detail.append(labelled('Name', nameInput), labelled('Description', descInput));
    const valuesWrap = document.createElement('div');
    valuesWrap.className = 'status-values';
    const slug = statusSlug(entry.name);
    state.statusValues[slug] = state.statusValues[slug] || [];
    const valueRows = state.statusValues[slug];
    const rebuildValues = ()=>{
      valuesWrap.innerHTML = '';
      valueRows.forEach((val, idx) => {
        const row = document.createElement('div');
        row.className = 'value-row';
        const label = document.createElement('input'); label.placeholder='Label'; label.value = val.label || '';
        label.addEventListener('input', ()=> val.label = label.value);
        const desc = document.createElement('input'); desc.placeholder='Description'; desc.value = val.description || '';
        desc.addEventListener('input', ()=> val.description = desc.value);
        const del = document.createElement('button'); del.textContent='Remove';
        del.addEventListener('click', ()=> { valueRows.splice(idx,1); rebuildValues(); });
        row.append(label, desc, del);
        valuesWrap.appendChild(row);
      });
    };
    rebuildValues();
    const addValue = document.createElement('button');
    addValue.textContent = 'Add Value';
    addValue.addEventListener('click', ()=> { valueRows.push({ label: '', description: '' }); rebuildValues(); });
    detail.append(labelled('Scale Values', valuesWrap), addValue);

    const statusRow = document.createElement('div');
    statusRow.style.marginTop = '10px';
    const select = document.createElement('select');
    const options = valueRows.length ? valueRows : [{ label: 'low' }, { label: 'medium' }, { label: 'high' }];
    options.forEach(opt => {
      const option = document.createElement('option');
      option.value = opt.label;
      option.textContent = opt.label;
      select.appendChild(option);
    });
    const key = statusSlug(entry.name);
    select.value = state.currentStatus[key] || options[0].label;
    select.addEventListener('change', ()=> { state.currentStatus[key] = select.value; });
    statusRow.appendChild(select);
    detail.append(labelled('Current feeling', select));
  }

  function labelled(label, node){
    const wrap = document.createElement('label');
    wrap.textContent = label;
    wrap.appendChild(node);
    return wrap;
  }

  renderList();
  renderDetail();
  return {
    async beforeNext(){
      await saveStatuses();
      await updateCurrentStatus();
      noteSaved('Status dimensions and how you feel right now');
      ctx.setStatus('Statuses saved and current values updated.');
      return true;
    }
  };
}

function renderDayStep(ctx){
  const container = ctx.container;
  container.innerHTML = '';
  const intro = document.createElement('p');
  intro.textContent = 'Chronos plans every day on a day template: your sleep, work, meals and commute, the fixed points everything else flows around. Life Setup builds yours in a few minutes.';
  container.appendChild(intro);

  const card = document.createElement('div');
  card.className = 'list-card';
  const summary = document.createElement('div');
  summary.className = 'onboarding-day-summary';
  summary.textContent = 'Checking your day templates...';
  const buttons = document.createElement('div');
  buttons.className = 'list-row';
  buttons.append(wizardButton('Open Life Setup', 'life_setup', ctx), wizardButton('Open Chore Setup', 'chore_setup', ctx));
  card.append(summary, buttons);
  container.appendChild(card);

  const more = document.createElement('p');
  more.textContent = 'Chore Setup adds the repeating upkeep (dishes, laundry, bills). Routines, such as a morning routine, are built in the Routine Builder view and put on your day in the Day Builder, so Chronos plans them.';
  container.appendChild(more);

  const refresh = async () => {
    const days = await listNames('template', 'day');
    state.dayTemplates = days;
    if (days === null) summary.textContent = 'Could not check your day templates right now.';
    else if (!days.length) summary.textContent = 'You have no day template yet, so Chronos has no day to plan.';
    else summary.textContent = `Your day ${days.length === 1 ? 'template' : 'templates'}: ${days.join(', ')}.`;
  };
  void refresh();
  const stop = watchOtherWizards(container, refresh);
  return {
    cleanup(){ stop(); },
    async beforeNext(){ return true; },
  };
}

function renderGoalStep(ctx){
  const container = ctx.container;
  container.innerHTML = '';
  const info = document.createElement('p');
  info.textContent = 'Goals tell Chronos what you are aiming for; it pushes the habits and tasks linked to them. Commitments are promises such as "3 workouts a week": Chronos pushes their habit harder as the week runs out.';
  container.appendChild(info);

  const card = document.createElement('div');
  card.className = 'list-card';
  const summary = document.createElement('div');
  summary.className = 'onboarding-goal-summary';
  summary.textContent = 'Checking your goals...';
  const buttons = document.createElement('div');
  buttons.className = 'list-row';
  buttons.append(wizardButton('Open Goal Planning', 'goal_planning', ctx));
  card.append(summary, buttons);
  container.appendChild(card);

  const how = document.createElement('p');
  how.textContent = 'To make a commitment, use the capture box on Home: choose Commitment, then how often, per what, and the habit it counts. Everything here can also wait: Home keeps a checklist.';
  container.appendChild(how);

  const refresh = async () => {
    const [goals, commitments] = await Promise.all([listNames('item', 'goal'), listNames('item', 'commitment')]);
    state.goals = goals;
    state.commitments = commitments;
    summary.textContent = `Goals: ${describeNames(goals, 'none yet')}. Commitments: ${describeNames(commitments, 'none yet')}.`;
  };
  void refresh();
  const stop = watchOtherWizards(container, refresh);
  return {
    cleanup(){ stop(); },
    async beforeNext(){ return true; },
  };
}

function renderPreferencesStep(ctx){
  const container = ctx.container;
  container.innerHTML = '';
  const info = document.createElement('p');
  info.textContent = 'Teach Chronos and any AI copilot how to speak to you.';
  container.appendChild(info);
  const form = document.createElement('div');
  form.className = 'wizard-form';
  Object.keys(state.preferences).forEach(key => {
    const val = state.preferences[key];
    const input = document.createElement('input');
    input.value = String(val);
    input.addEventListener('input', ()=> state.preferences[key] = input.value);
    const label = document.createElement('label');
    label.textContent = key;
    label.appendChild(input);
    form.appendChild(label);
  });
  container.appendChild(form);
  const cliWrap = document.createElement('div');
  cliWrap.className = 'list-card';
  const btn = document.createElement('button');
  btn.textContent = "Run 'today'";
  const output = document.createElement('pre');
  output.style.whiteSpace = 'pre-wrap';
  output.style.maxHeight = '160px';
  output.style.overflow = 'auto';
  btn.addEventListener('click', async ()=>{
    btn.disabled = true;
    try{
      const resp = await runCli('today', []);
      output.textContent = resp.stdout || 'No output.';
    } catch (err){
      output.textContent = err.message;
    } finally {
      btn.disabled = false;
    }
  });
  cliWrap.append(btn, output);
  container.appendChild(cliWrap);
  return {
    async beforeNext(){
      await savePreferences();
      noteSaved('How Chronos and an AI copilot talk to you');
      ctx.setStatus('Preferences saved.');
      return true;
    }
  };
}

function renderWrapStep(ctx){
  const container = ctx.container;
  container.innerHTML = '';
  const summary = document.createElement('p');
  summary.textContent = `Nice work, @${state.nickname || 'Pilot'}! Re-run this wizard anytime from the menu.`;
  container.appendChild(summary);
  const addList = (title, rows) => {
    const head = document.createElement('p');
    head.textContent = title;
    const list = document.createElement('ul');
    rows.forEach(text => {
      const li = document.createElement('li');
      li.textContent = text;
      list.appendChild(li);
    });
    container.append(head, list);
  };
  // Only what this run saved, then what is on disk now (asked again, not remembered).
  addList('Saved in this run:', state.saved.length ? state.saved : ['Nothing (every step was skipped).']);
  const nextLine = document.createElement('p');
  nextLine.textContent = 'Checking your day...';
  container.appendChild(nextLine);
  void (async () => {
    const [days, goals, commitments] = await Promise.all([
      listNames('template', 'day'), listNames('item', 'goal'), listNames('item', 'commitment'),
    ]);
    nextLine.remove();
    addList('You have now:', [
      `Day templates: ${describeNames(days, 'none')}`,
      `Goals: ${describeNames(goals, 'none')}`,
      `Commitments: ${describeNames(commitments, 'none')}`,
    ]);
    const next = document.createElement('p');
    next.textContent = (days && !days.length)
      ? 'Next: press "Set up my day skeleton" on Home (Life Setup). Without a day template Chronos has no day to plan.'
      : 'Next: on Home, press "Plan my day".';
    container.appendChild(next);
  })();
  return {};
}

function labelled(text, node){
  const wrap = document.createElement('label');
  wrap.textContent = text;
  wrap.appendChild(node);
  return wrap;
}

const steps = [
  {
    id: 'intro',
    title: 'Welcome',
    async render(ctx){
      if (!state.profile) await loadProfile();
      const container = ctx.container;
      container.innerHTML = '';
      const p = document.createElement('p');
      p.textContent = 'Chronos loves learning who you are. Set your nickname so @nickname matches your vibe.';
      container.appendChild(p);
      const input = document.createElement('input');
      input.value = state.nickname || '';
      container.appendChild(labelled('Nickname', input));
      return {
        async beforeNext(){
          const name = input.value.trim() || 'Pilot';
          await saveProfile(name);
          noteSaved(`Nickname: ${name}`);
          ctx.setStatus(`Saved nickname ${name}.`);
          return true;
        }
      };
    }
  },
  {
    id: 'categories',
    title: 'Life Categories',
    async render(ctx){
      if (!state.categories.length) await loadCategories();
      return renderCategoryStep(ctx);
    }
  },
  {
    id: 'statuses',
    title: 'Status & Check-In',
    async render(ctx){
      if (!state.statuses.length) await loadStatuses();
      return renderStatusStep(ctx);
    }
  },
  {
    id: 'templates',
    title: 'Your Day',
    async render(ctx){
      return renderDayStep(ctx);
    }
  },
  {
    id: 'goals',
    title: 'Goals & Commitments',
    async render(ctx){
      return renderGoalStep(ctx);
    }
  },
  {
    id: 'preferences',
    title: 'Preferences & Warm Start',
    async render(ctx){
      if (!Object.keys(state.preferences).length) await loadPreferences();
      return renderPreferencesStep(ctx);
    }
  },
  {
    id: 'wrap',
    title: 'All set',
    async render(ctx){
      return renderWrapStep(ctx);
    }
  },
];

export async function launch(context, options = {}){
  injectStyles();
  const overlay = document.createElement('div');
  overlay.className = 'onboarding-overlay chronos-wizard-overlay';
  overlay.dataset.wizardOverlay = OVERLAY_TAG;

  const shell = document.createElement('div');
  shell.className = 'onboarding-shell chronos-wizard-shell';

  const headerWrap = document.createElement('div');
  headerWrap.className = 'onboarding-header chronos-wizard-header';

  const hero = document.createElement('div');
  hero.className = 'onboarding-hero';
  const heroIcon = document.createElement('div');
  heroIcon.className = 'onboarding-hero-icon';
  heroIcon.innerHTML = `
    <svg viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <circle cx="32" cy="32" r="28" fill="none" stroke="currentColor" stroke-width="2" stroke-opacity="0.35"></circle>
      <path d="M16 36L32 20L48 36" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"></path>
      <path d="M20 40L32 28L44 40" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" opacity="0.7"></path>
    </svg>
  `;
  const heroCopy = document.createElement('div');
  heroCopy.className = 'onboarding-hero-copy';
  const heroBadge = document.createElement('div');
  heroBadge.className = 'onboarding-badge';
  heroBadge.textContent = 'Chronos Engine';
  const heroTitle = document.createElement('h1');
  heroTitle.textContent = 'Flight Deck Onboarding';
  const heroSubtitle = document.createElement('p');
  heroSubtitle.textContent = 'Tune nickname, categories, statuses, and templates in one guided flow.';
  const progress = document.createElement('div');
  progress.className = 'onboarding-progress';
  heroCopy.append(heroBadge, heroTitle, heroSubtitle, progress);
  hero.append(heroIcon, heroCopy);

  const stepper = document.createElement('div');
  stepper.className = 'onboarding-stepper chronos-wizard-stepper';
  const stepperButtons = [];
  steps.forEach((step, idx) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'stepper-node';
    const index = document.createElement('span');
    index.className = 'step-index';
    index.textContent = String(idx + 1);
    const label = document.createElement('span');
    label.className = 'stepper-title';
    label.textContent = step.title;
    btn.append(index, label);
    btn.addEventListener('click', ()=> {
      if (idx <= stepIndex){
        stepIndex = idx;
        loadStep();
      }
    });
    stepper.appendChild(btn);
    stepperButtons.push(btn);
  });

  headerWrap.append(hero, stepper);

  const content = document.createElement('div');
  content.className = 'onboarding-content';
  const body = document.createElement('div');
  body.className = 'onboarding-body chronos-wizard-body';
  content.appendChild(body);

  const statusLine = document.createElement('div');
  statusLine.className = 'wizard-status-line chronos-wizard-status';
  const footer = document.createElement('div');
  footer.className = 'onboarding-footer chronos-wizard-footer';
  footer.append(statusLine);

  const bottomNav = document.createElement('div');
  bottomNav.className = 'onboarding-bottom-nav';
  const bottomBackBtn = document.createElement('button');
  bottomBackBtn.className = 'back-btn';
  bottomBackBtn.textContent = 'Back';
  const bottomSkipBtn = document.createElement('button');
  bottomSkipBtn.className = 'skip-btn';
  bottomSkipBtn.textContent = 'Skip Step';
  const bottomNextBtn = document.createElement('button');
  bottomNextBtn.className = 'primary';
  bottomNextBtn.textContent = 'Next';
  bottomNav.append(bottomBackBtn, bottomSkipBtn, bottomNextBtn);

  shell.append(headerWrap, content, footer, bottomNav);
  overlay.appendChild(shell);
  document.body.appendChild(overlay);
  const helpBtn = context?.createHelpButton?.('Onboarding', {
    className: 'wizard-help-btn icon-btn help-btn',
    fallbackLabel: 'Chronos Onboarding Wizard'
  });
  if (helpBtn) {
    helpBtn.classList.add('wizard-help-btn');
    shell.appendChild(helpBtn);
  }

  if (context?.bus){
    try { context.bus.emit('wizard:opened', { wizard: options?.wizard }); } catch {}
  }

  let stepIndex = 0;
  let currentHooks = null;

  const ctx = {
    container: body,
    setStatus(msg){ statusLine.textContent = msg || ''; },
  };

  function syncStepper(){
    stepperButtons.forEach((btn, idx) => {
      btn.classList.toggle('active', idx === stepIndex);
      btn.classList.toggle('completed', idx < stepIndex);
    });
    progress.textContent = `Step ${stepIndex + 1} of ${steps.length} · ${steps[stepIndex].title}`;
  }

  async function loadStep(){
    ctx.setStatus('');
    if (currentHooks && typeof currentHooks.cleanup === 'function'){
      try { currentHooks.cleanup(); } catch {}
    }
    syncStepper();
    const step = steps[stepIndex];
    bottomNextBtn.textContent = stepIndex === 0
      ? 'Begin'
      : (stepIndex === steps.length - 1 ? 'Finish' : 'Next');
    bottomSkipBtn.style.display = stepIndex === steps.length - 1 ? 'none' : '';
    bottomBackBtn.disabled = stepIndex === 0;
    currentHooks = await step.render(ctx);
  }

  async function goNext(skip=false){
    if (!skip && currentHooks?.beforeNext){
      const ok = await currentHooks.beforeNext();
      if (ok === false) return;
    }
    if (stepIndex < steps.length - 1){
      stepIndex += 1;
      await loadStep();
    } else {
      try {
        await runCli('achievements', ['event', 'onboarding_completed'], { source: 'wizard:onboarding' });
      } catch {}
      // Remember that onboarding was finished, so Home's checklist ticks
      // "Introduce yourself" even with the default nickname (issue 37, 2026-12-08).
      try {
        await apiRequest('/api/profile', { method: 'POST', body: { onboarding_completed: new Date().toISOString().slice(0, 10) } });
      } catch {}
      overlay.remove();
    }
  }
  async function goBack(){
    if (stepIndex === 0) return;
    stepIndex -= 1;
    await loadStep();
  }

  bottomBackBtn.addEventListener('click', ()=> goBack());
  bottomSkipBtn.addEventListener('click', ()=> goNext(true));
  bottomNextBtn.addEventListener('click', ()=> goNext(false));
  overlay.addEventListener('click', (ev)=> { if (ev.target === overlay) overlay.remove(); });

  await loadStep();
}
