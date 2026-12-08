// Status needs and lighter versions (the Status Mapping wizard).
//
// Rewritten 2026-12-08 (issues 70 and 71, decided by the pilot: "batch one it is
// an OK from me"), after a throwaway walk of Sick day:
// - It was written for a developer ("Bulk-tag", "legacy top-level status keys",
//   "Merge mode") and never said that ticking Medium means "medium or better".
//   Now each ranked status (energy, health ...) is one choice, "at least".
// - Items were picked with a "Name contains" filter, so "Gym" also caught
//   "Short gym" and the commitment "Gym 3 times a week", with no way to untick
//   one. Now the items are a list, nothing ticked at the start.
// - `/api/items` did not send an item's current needs, so the wizard showed
//   "none" for every item: "Merge" overwrote existing needs, "Only items missing
//   status requirements" filtered nothing and Undo wiped needs an item had
//   before. The server now sends them (status_requirements, mini_of,
//   mini_variant).
// - A lighter version can be set for an item that already exists (issue 71):
//   before, only Home's capture box could, while creating the lighter one.
//   Saved the way Home saves it: `mini_of: <full item>` on the lighter item.
// Kept from before: custom values for a status with no ranked values, the kinds
// and the category / tag filters, the Merge and Replace modes and the old
// top-level keys (under "Advanced"), Undo.
// What Kairos does with the needs: docs/scheduling/status_scale_down_design.md.
const OVERLAY_TAG = "chronos-status-mapping-wizard";
let stylesInjected = false;
let overlayEl = null;
let keyHandler = null;
let refs = null;
let wizardState = null;
let contextRef = null;
let optionsRef = null;

const STEP_DEFS = [
  { name: "What it needs", key: "needs" },
  { name: "Which items", key: "items" },
  { name: "Lighter versions and save", key: "save" },
];

// Kinds Kairos plans and that can stand in for one another as a lighter version.
const DOABLE_TYPES = ["habit", "task", "routine", "subroutine", "microroutine"];
// Kairos skips `place` when it compares a status with what an item needs: it is
// a list of places, not a scale (kairos_v2._score_status_shortfall).
const LIST_DIMENSIONS = new Set(["place"]);

function apiBase() {
  const origin = window.location.origin;
  if (!origin || origin === "null" || origin.startsWith("file:")) return "http://127.0.0.1:7357";
  return origin;
}

async function apiRequest(path, { method = "GET", body } = {}) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    opts.body = JSON.stringify(body);
    opts.headers["Content-Type"] = "application/json";
  }
  const resp = await fetch(apiBase() + path, opts);
  const text = await resp.text();
  let data = text;
  try {
    data = JSON.parse(text);
  } catch {}
  if (!resp.ok || (data && data.ok === false)) {
    const err = (data && (data.error || data.stderr)) || text || `HTTP ${resp.status}`;
    throw new Error(err);
  }
  return data;
}

function injectStyles() {
  if (stylesInjected) return;
  const style = document.createElement("style");
  style.textContent = `
    .status-map-shell { width: min(1100px, 96vw); max-height: 94vh; }
    .status-map-top { display:flex; justify-content:space-between; gap:12px; align-items:flex-start; }
    .status-map-top h1 { margin:0; font-size: clamp(21px, 2.8vw, 30px); }
    .status-map-top p { margin:6px 0 0; color: var(--chronos-text-muted); max-width: 820px; }
    .status-map-close {
      border:1px solid var(--chronos-border-strong); border-radius:10px;
      background: rgba(15,18,30,.75); color: var(--chronos-text); cursor:pointer; padding:8px 12px;
    }
    .status-map-close:hover { filter: brightness(1.08); }
    .status-map-content { display:flex; flex-direction:column; gap:14px; }
    .status-map-shell .wizard-progress {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 8px;
    }
    .status-map-shell .wizard-progress .step {
      display: flex;
      gap: 10px;
      padding: 8px 10px;
      border-radius: 10px;
      background: rgba(255,255,255,0.02);
      border: 1px solid rgba(255,255,255,0.05);
      color: var(--chronos-text);
      font-size: 13px;
    }
    .status-map-shell .wizard-progress .step .bullet {
      width: 26px;
      height: 26px;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 600;
      border: 1px solid rgba(255,255,255,0.2);
      flex: 0 0 auto;
    }
    .status-map-shell .wizard-progress .step.active {
      border-color: var(--chronos-accent);
      background: var(--chronos-accent-soft);
    }
    .status-map-shell .wizard-progress .step.done {
      border-color: var(--chronos-success);
      background: var(--chronos-success-soft);
    }
    .status-map-shell .wizard-progress .step.active .bullet {
      border-color: var(--chronos-accent);
      color: var(--chronos-text);
    }
    .status-map-shell .wizard-progress .step.done .bullet {
      border-color: var(--chronos-success);
      color: var(--chronos-success);
    }
    .status-map-grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap:10px; }
    .status-card, .scope-card, .preview-card {
      background: rgba(8,12,22,.68);
      border: 1px solid var(--chronos-border-strong);
      border-radius: 12px;
      padding: 12px;
    }
    .status-card h3, .scope-card h3, .preview-card h3 { margin:0 0 8px; font-size: 14px; }
    .status-card .meta { font-size: 12px; color: var(--chronos-text-soft); margin-bottom: 8px; }
    .status-values { display:flex; flex-wrap:wrap; gap:8px; max-height:130px; overflow:auto; padding-right:3px; }
    .status-chip {
      display:inline-flex; align-items:center; gap:5px; padding:5px 9px; border-radius:999px;
      border:1px solid rgba(122,162,247,.35); background: rgba(18,24,40,.9); font-size:12px;
    }
    .status-chip input { margin: 0; }
    .status-extra, .status-need {
      width: 100%; margin-top: 4px; background: rgba(12,18,30,.9); color: var(--chronos-text);
      border:1px solid var(--chronos-border-strong); border-radius:8px; padding:8px 10px; outline:none;
    }
    .status-extra { margin-top: 10px; }
    .status-extra:focus, .status-need:focus, .scope-input:focus, .scope-select:focus {
      border-color: rgba(122,162,247,.75); box-shadow: 0 0 0 2px rgba(122,162,247,.2);
    }
    .status-intro { font-size: 13px; color: var(--chronos-text-soft); line-height: 1.45; }
    .scope-controls { display:grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap:10px; }
    .scope-input, .scope-select {
      width:100%; background: rgba(12,18,30,.9); color: var(--chronos-text);
      border:1px solid var(--chronos-border-strong); border-radius:8px; padding:8px 10px; outline:none;
    }
    .scope-inline { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
    .scope-buttons { display:flex; gap:8px; flex-wrap:wrap; margin-top:8px; }
    .scope-buttons button, .status-mini-btn {
      border:1px solid var(--chronos-border-strong); border-radius:9px; background: rgba(14,18,28,.9);
      color: var(--chronos-text); padding:6px 10px; cursor:pointer; font-size:12px;
    }
    .scope-buttons button:hover, .status-mini-btn:hover { filter: brightness(1.08); }
    .scope-card details summary { cursor: pointer; font-size: 13px; color: var(--chronos-text-soft); }
    .scope-card details[open] summary { margin-bottom: 10px; }
    .preview-table-wrap {
      border:1px solid var(--chronos-border-strong); border-radius: 10px; overflow:auto; max-height: 360px;
      background: rgba(8,12,20,.7);
    }
    .preview-table { width:100%; border-collapse: collapse; font-size: 12px; }
    .preview-table th, .preview-table td { border-bottom: 1px solid rgba(92,104,136,.35); padding: 8px 10px; text-align:left; vertical-align:top; }
    .preview-table th { position: sticky; top: 0; background: rgba(15,20,36,.96); z-index: 1; }
    .preview-table select { max-width: 260px; }
    .preview-table tr.ticked td { background: rgba(122,162,247,.08); }
    .tone-success { color: var(--chronos-success); }
    .tone-warn { color: var(--chronos-warning); }
    .tone-danger { color: var(--chronos-danger); }
    .tone-muted { color: var(--chronos-text-soft); }
    .status-map-footer-note { font-size: 12px; color: var(--chronos-text-soft); }
    @media (max-width: 680px) {
      .status-map-shell { width: min(1100px, 98vw); }
      .status-map-top { flex-direction: column; }
      .status-map-close { align-self:flex-end; }
      .status-map-shell .wizard-progress { grid-template-columns: 1fr; }
      .preview-table { font-size: 11px; }
    }
  `;
  document.head.appendChild(style);
  stylesInjected = true;
}

function asArray(value) {
  if (Array.isArray(value)) return value;
  if (value === null || value === undefined || value === "") return [];
  return [value];
}

function isObject(value) {
  return value && typeof value === "object" && !Array.isArray(value);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function slugStatus(name) {
  return String(name || "")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, "_");
}

function parseCSV(text) {
  return String(text || "")
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
}

function lower(value) {
  return String(value ?? "").trim().toLowerCase();
}

// "habit:Walk" or "Walk" -> "walk": how Kairos and Home read `mini_of`.
function pointedName(value) {
  const text = lower(value);
  return text.includes(":") ? text.split(":").slice(1).join(":").trim() : text;
}

function itemKey(item) {
  return `${lower(item.type)}:${lower(item.name)}`;
}

function normalizeStatusRequirements(raw) {
  if (!isObject(raw)) return {};
  const out = {};
  Object.entries(raw).forEach(([key, value]) => {
    const k = slugStatus(key);
    const vals = asArray(value).map((v) => String(v).trim()).filter(Boolean);
    if (k && vals.length) out[k] = vals;
  });
  return out;
}

function extractLegacyStatusRequirements(item, knownStatusKeys) {
  if (!isObject(item)) return {};
  const out = {};
  for (const key of knownStatusKeys) {
    if (!(key in item)) continue;
    const vals = asArray(item[key]).map((v) => String(v).trim()).filter(Boolean);
    if (vals.length) out[key] = vals;
  }
  return out;
}

function normalizeTags(tags) {
  if (Array.isArray(tags)) return tags.map((v) => String(v).trim().toLowerCase()).filter(Boolean);
  if (typeof tags === "string") {
    return tags
      .split(",")
      .map((v) => v.trim().toLowerCase())
      .filter(Boolean);
  }
  return [];
}

function dimensionBySlug(slug) {
  return (wizardState?.dimensions || []).find((d) => d.slug === slug) || null;
}

// A ranked status: its values best first (1 = best, as in the settings files).
function rankedValues(dim) {
  if (!dim?.scale) return [];
  return Object.keys(dim.scale).sort((a, b) => dim.scale[a] - dim.scale[b]);
}

// What the pilot chose, as saved: for a ranked status every value at least as
// good as the chosen one (Kairos takes the worst of them, so the list means
// "Medium or better"; readers that look for an exact value find today's value
// in it too). For a list status (Place) the ticked values and custom ones.
function buildDesiredStatusMap(state) {
  const out = {};
  for (const dim of state.dimensions) {
    if (dim.scale) {
      const chosen = state.need[dim.slug];
      if (!chosen) continue;
      const limit = dim.scale[chosen];
      const vals = rankedValues(dim).filter((v) => dim.scale[v] <= limit);
      if (vals.length) out[dim.slug] = vals;
      continue;
    }
    const set = state.selectedValues[dim.slug] || new Set();
    const vals = Array.from(set);
    vals.push(...parseCSV(state.manualValues[dim.slug] || ""));
    const cleaned = Array.from(new Set(vals.map((v) => String(v).trim()).filter(Boolean)));
    if (cleaned.length) out[dim.slug] = cleaned;
  }
  return out;
}

// set (the default): the statuses chosen here replace what the item had for
// them; its other needs stay. merge: values added to what it had. replace: the
// item's needs become exactly what was chosen here.
function mergeRequirements(currentReq, desiredReq, mode) {
  const current = normalizeStatusRequirements(currentReq);
  if (mode === "replace") return { ...desiredReq };
  if (mode === "merge") {
    const merged = { ...current };
    Object.entries(desiredReq).forEach(([key, values]) => {
      merged[key] = Array.from(new Set([...(merged[key] || []), ...values]));
    });
    return merged;
  }
  return { ...current, ...desiredReq };
}

// "energy: Medium or better; health: Good or better" for people, not YAML.
function formatReq(req) {
  if (!isObject(req) || !Object.keys(req).length) return "none";
  return Object.entries(req)
    .map(([key, value]) => {
      const vals = asArray(value).map((v) => String(v));
      const dim = dimensionBySlug(slugStatus(key));
      const label = dim?.name || key;
      if (dim?.scale) {
        const known = vals.filter((v) => dim.scale[v] !== undefined);
        if (known.length && known.length === vals.length) {
          const worst = known.reduce((a, b) => (dim.scale[a] >= dim.scale[b] ? a : b));
          const best = rankedValues(dim)[0];
          return `${label}: ${worst === best ? worst : `${worst} or better`}`;
        }
      }
      return `${label}: ${vals.join(", ")}`;
    })
    .join("; ");
}

function sameReq(a, b) {
  const norm = (r) => JSON.stringify(Object.keys(r || {}).sort().map((k) => [k, asArray(r[k]).map(String)]));
  return norm(normalizeStatusRequirements(a)) === norm(normalizeStatusRequirements(b));
}

function defaultState() {
  return {
    step: 0,
    busy: false,
    items: [],
    itemTypes: [],
    dimensions: [],
    need: {},
    selectedValues: {},
    manualValues: {},
    ticked: new Set(),
    lighter: new Map(),
    filters: {
      search: "",
      kind: "",
      categoryEquals: "",
      tagContains: "",
      onlyMissing: false,
      mode: "set",
      writeLegacyKeys: false,
    },
    lastBatch: null,
  };
}

async function loadStatusDimensions() {
  const candidates = ["status_settings.yml", "Status_Settings.yml"];
  let config = null;
  for (const file of candidates) {
    try {
      const resp = await apiRequest(`/api/settings?file=${encodeURIComponent(file)}`);
      if (resp?.ok && isObject(resp.data)) {
        config = resp.data;
        break;
      }
    } catch {}
  }
  const rows = asArray(config?.Status_Settings).filter(isObject).sort((a, b) => Number(a.Rank || 999) - Number(b.Rank || 999));
  const out = [];
  for (const row of rows) {
    const name = String(row.Name || "").trim();
    if (!name) continue;
    const slug = slugStatus(name);
    let values = [];
    let scale = null;
    try {
      const child = await apiRequest(`/api/settings?file=${encodeURIComponent(`${slug}_settings.yml`)}`);
      let childData = child?.data;
      if (isObject(childData) && Object.keys(childData).length === 1) {
        const first = childData[Object.keys(childData)[0]];
        if (isObject(first)) childData = first;
      }
      if (isObject(childData)) {
        values = Object.keys(childData).map((v) => String(v).trim()).filter(Boolean);
        // Ranked when every value has a number (1 = best), as Kairos reads them.
        const ranks = {};
        Object.entries(childData).forEach(([value, meta]) => {
          const n = Number(isObject(meta) ? meta.value : NaN);
          if (Number.isFinite(n)) ranks[String(value).trim()] = n;
        });
        if (!LIST_DIMENSIONS.has(slug) && values.length && Object.keys(ranks).length === values.length) scale = ranks;
      }
    } catch {}
    out.push({
      name,
      slug,
      description: String(row.Description || "").trim(),
      values,
      scale,
    });
  }
  return out;
}

async function loadItems() {
  const resp = await apiRequest("/api/items");
  const items = asArray(resp?.items).filter(isObject).filter((it) => String(it.name || "").trim());
  const itemTypes = Array.from(new Set(items.map((it) => String(it.type || "").trim().toLowerCase()).filter(Boolean))).sort();
  return { items, itemTypes };
}

// The item's lighter version as Kairos finds it: an item whose `mini_of` points
// at it, else its own `mini_variant` (kairos_v2._resolve_authored_mini_variant).
function currentLighter(item) {
  const name = lower(item.name);
  const holders = wizardState.items.filter((other) => pointedName(other.mini_of) === name && lower(other.name) !== name);
  if (holders.length) return { name: String(holders[0].name), via: "mini_of", holder: holders[0], more: holders.length - 1 };
  const variant = pointedName(item.mini_variant);
  if (variant) {
    const found = wizardState.items.find((other) => lower(other.name) === variant);
    return { name: found ? String(found.name) : String(item.mini_variant), via: "mini_variant", holder: null, more: 0 };
  }
  return null;
}

function currentNeeds(item) {
  const knownStatusKeys = wizardState.dimensions.map((d) => d.slug);
  const direct = normalizeStatusRequirements(item.status_requirements);
  const legacy = extractLegacyStatusRequirements(item, knownStatusKeys);
  return { direct, merged: { ...legacy, ...direct }, legacy };
}

// The list on step 2: every item the search and filters let through.
function shownItems() {
  const f = wizardState.filters;
  const needle = lower(f.search);
  const category = lower(f.categoryEquals);
  const tag = lower(f.tagContains);
  const order = (type) => {
    const i = DOABLE_TYPES.indexOf(type);
    return i === -1 ? DOABLE_TYPES.length : i;
  };
  return wizardState.items
    .filter((item) => {
      const type = lower(item.type);
      if (f.kind && type !== f.kind) return false;
      if (needle && !lower(item.name).includes(needle)) return false;
      if (category && lower(item.category) !== category) return false;
      if (tag && !normalizeTags(item.tags).some((t) => t.includes(tag))) return false;
      if (f.onlyMissing && Object.keys(currentNeeds(item).merged).length) return false;
      return true;
    })
    .sort((a, b) => order(lower(a.type)) - order(lower(b.type)) || lower(a.name).localeCompare(lower(b.name)));
}

function tickedItems() {
  return wizardState.items.filter((item) => wizardState.ticked.has(itemKey(item)));
}

// What saving would change, per ticked item.
function plannedChanges() {
  const desired = buildDesiredStatusMap(wizardState);
  const rows = [];
  for (const item of tickedItems()) {
    const needs = currentNeeds(item);
    const next = Object.keys(desired).length ? mergeRequirements(needs.direct, desired, wizardState.filters.mode) : needs.direct;
    const needsChange = Object.keys(desired).length > 0 && !sameReq(needs.direct, next);
    const lighterNow = currentLighter(item);
    const key = itemKey(item);
    const chosen = wizardState.lighter.has(key) ? wizardState.lighter.get(key) : undefined;
    const lighterChange = chosen !== undefined && lower(chosen) !== lower(lighterNow?.name || "");
    rows.push({ item, needs, next, needsChange, lighterNow, chosen, lighterChange });
  }
  return { desired, rows };
}

function setStatus(text, tone = "info") {
  if (!refs?.status) return;
  refs.status.textContent = text || "";
  refs.status.dataset.tone = tone;
  refs.status.classList.remove("tone-success", "tone-danger", "tone-warn", "tone-muted");
  if (tone === "success") refs.status.classList.add("tone-success");
  else if (tone === "error") refs.status.classList.add("tone-danger");
  else if (tone === "warn") refs.status.classList.add("tone-warn");
  else refs.status.classList.add("tone-muted");
}

function closeWizard() {
  if (keyHandler) {
    window.removeEventListener("keydown", keyHandler);
    keyHandler = null;
  }
  if (overlayEl?.parentNode) overlayEl.parentNode.removeChild(overlayEl);
  overlayEl = null;
  refs = null;
  wizardState = null;
  try {
    contextRef?.bus?.emit?.("wizard:closed", { wizard: optionsRef?.wizard || "StatusMapping" });
  } catch {}
}

function renderStepper() {
  if (!refs?.stepper) return;
  refs.stepper.innerHTML = "";
  STEP_DEFS.forEach((step, idx) => {
    const el = document.createElement("div");
    let cls = "";
    if (idx < wizardState.step) cls = "done";
    else if (idx === wizardState.step) cls = "active";
    el.className = `step ${cls}`.trim();
    const bullet = idx < wizardState.step ? "✓" : String(idx + 1);
    el.innerHTML = `<span class="bullet">${bullet}</span><span>${escapeHtml(step.name)}</span>`;
    refs.stepper.appendChild(el);
  });
}

function validateStep(stepIndex) {
  // Step 1 may be left empty: then only lighter versions change.
  if (stepIndex === 1 && !wizardState.ticked.size) {
    return { valid: false, message: "Tick at least one item." };
  }
  if (stepIndex === 2) {
    const { rows } = plannedChanges();
    if (!rows.length) return { valid: false, message: "Tick at least one item on the step before." };
    if (!rows.some((r) => r.needsChange || r.lighterChange)) {
      return { valid: false, message: "Nothing to save yet: choose a need on step 1 or a lighter version here." };
    }
  }
  return { valid: true, message: "" };
}

function renderNeedsStep(container) {
  const intro = document.createElement("div");
  intro.className = "status-intro";
  intro.innerHTML = `Say what the items you pick next need to be done well, for example <strong>Gym: energy Medium or better</strong>.
    On a day your status is below that (Home's status, or its <strong>Sick day</strong> button), Kairos plans the item's
    <strong>lighter version</strong> instead, if it has one (you can set it on the last step), or saves the item for a
    better day. Urgent or important items stay. Leave everything on "No need" if you only want to set lighter versions.`;
  container.appendChild(intro);

  const grid = document.createElement("div");
  grid.className = "status-map-grid";
  wizardState.dimensions.forEach((dim) => {
    const card = document.createElement("div");
    card.className = "status-card";
    card.dataset.dimension = dim.slug;
    const header = document.createElement("h3");
    header.textContent = dim.name;
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = dim.description || "Custom status";
    card.append(header, meta);

    if (dim.scale) {
      const label = document.createElement("label");
      label.className = "tone-muted";
      label.style.fontSize = "12px";
      label.textContent = "Needs at least";
      const select = document.createElement("select");
      select.className = "status-need";
      select.dataset.need = dim.slug;
      const ranked = rankedValues(dim);
      [["", "No need"], ...ranked.map((v, i) => [v, i === 0 ? v : `${v} or better`])].forEach(([value, text]) => {
        const opt = document.createElement("option");
        opt.value = value;
        opt.textContent = text;
        if ((wizardState.need[dim.slug] || "") === value) opt.selected = true;
        select.appendChild(opt);
      });
      select.addEventListener("change", () => {
        wizardState.need[dim.slug] = select.value;
        updateFooterControls();
      });
      label.appendChild(select);
      card.appendChild(label);
      grid.appendChild(card);
      return;
    }

    const valuesWrap = document.createElement("div");
    valuesWrap.className = "status-values";
    const selected = wizardState.selectedValues[dim.slug] || new Set();
    if (dim.values.length) {
      dim.values.forEach((value) => {
        const chip = document.createElement("label");
        chip.className = "status-chip";
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = selected.has(value);
        cb.addEventListener("change", () => {
          if (cb.checked) selected.add(value);
          else selected.delete(value);
          wizardState.selectedValues[dim.slug] = selected;
          updateFooterControls();
        });
        const text = document.createElement("span");
        text.textContent = value;
        chip.append(cb, text);
        valuesWrap.appendChild(chip);
      });
    } else {
      const muted = document.createElement("div");
      muted.className = "tone-muted";
      muted.textContent = "No values set up. Type them below.";
      valuesWrap.appendChild(muted);
    }
    const hint = document.createElement("div");
    hint.className = "meta";
    hint.style.marginTop = "6px";
    hint.textContent = LIST_DIMENSIONS.has(dim.slug)
      ? "Any of the ticked ones. Kairos does not use this one to lighten a day."
      : "Any of the ticked ones.";
    card.append(valuesWrap, hint);

    const extra = document.createElement("input");
    extra.className = "status-extra";
    extra.placeholder = "Other values (comma-separated)";
    extra.value = wizardState.manualValues[dim.slug] || "";
    extra.addEventListener("input", () => {
      wizardState.manualValues[dim.slug] = extra.value;
      updateFooterControls();
    });
    card.appendChild(extra);
    grid.appendChild(card);
  });
  container.appendChild(grid);
}

function renderItemsStep(container) {
  const f = wizardState.filters;
  const controls = document.createElement("div");
  controls.className = "scope-card";
  controls.innerHTML = `
    <h3>Tick the items this is for</h3>
    <div class="scope-controls">
      <div>
        <label>Find</label>
        <input class="scope-input" data-field="search" placeholder="Part of a name, e.g. gym">
      </div>
      <div>
        <label>Kind</label>
        <select class="scope-select" data-field="kind"></select>
      </div>
    </div>
    <div class="scope-buttons">
      <button type="button" data-act="tick-shown">Tick all shown</button>
      <button type="button" data-act="untick-all">Untick all</button>
    </div>
    <details style="margin-top:10px;">
      <summary>More filters</summary>
      <div class="scope-controls">
        <div>
          <label>Category is</label>
          <input class="scope-input" data-field="categoryEquals" placeholder="e.g. health">
        </div>
        <div>
          <label>Tag contains</label>
          <input class="scope-input" data-field="tagContains" placeholder="e.g. recovery">
        </div>
      </div>
      <div class="scope-inline" style="margin-top:10px;">
        <label><input type="checkbox" data-field="onlyMissing"> Only items with no needs yet</label>
      </div>
    </details>
  `;
  const kindSel = controls.querySelector('[data-field="kind"]');
  [["", "All kinds"], ...wizardState.itemTypes.map((t) => [t, t])].forEach(([value, text]) => {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = text;
    if (f.kind === value) opt.selected = true;
    kindSel.appendChild(opt);
  });

  const tableWrap = document.createElement("div");
  tableWrap.className = "preview-table-wrap";
  const count = document.createElement("div");
  count.className = "tone-muted";
  count.style.fontSize = "12px";

  const drawList = () => {
    const shown = shownItems();
    let html = `<table class="preview-table"><thead><tr><th></th><th>Item</th><th>Kind</th><th>Needs now</th><th>Lighter version now</th></tr></thead><tbody>`;
    if (!shown.length) html += `<tr><td colspan="5" class="tone-muted">No items match.</td></tr>`;
    shown.forEach((item) => {
      const key = itemKey(item);
      const ticked = wizardState.ticked.has(key);
      const lighter = currentLighter(item);
      html += `<tr class="${ticked ? "ticked" : ""}">
        <td><input type="checkbox" data-key="${escapeHtml(key)}" ${ticked ? "checked" : ""} aria-label="${escapeHtml(item.name)}"></td>
        <td>${escapeHtml(item.name)}</td>
        <td>${escapeHtml(lower(item.type))}</td>
        <td>${escapeHtml(formatReq(currentNeeds(item).merged))}</td>
        <td>${lighter ? escapeHtml(lighter.name) : '<span class="tone-muted">none</span>'}</td>
      </tr>`;
    });
    html += "</tbody></table>";
    tableWrap.innerHTML = html;
    tableWrap.querySelectorAll("input[data-key]").forEach((cb) => {
      cb.addEventListener("change", () => {
        if (cb.checked) wizardState.ticked.add(cb.dataset.key);
        else wizardState.ticked.delete(cb.dataset.key);
        cb.closest("tr")?.classList.toggle("ticked", cb.checked);
        count.textContent = `${wizardState.ticked.size} ticked.`;
        updateFooterControls();
      });
    });
    count.textContent = `${wizardState.ticked.size} ticked.`;
  };

  controls.querySelectorAll("[data-field]").forEach((input) => {
    const field = input.dataset.field;
    if (input.type === "checkbox") {
      input.checked = Boolean(f[field]);
      input.addEventListener("change", () => {
        f[field] = input.checked;
        drawList();
      });
    } else {
      input.value = f[field] ?? "";
      input.addEventListener(input.tagName === "SELECT" ? "change" : "input", () => {
        f[field] = input.value;
        drawList();
      });
    }
  });
  controls.querySelectorAll("[data-act]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.act === "tick-shown") shownItems().forEach((item) => wizardState.ticked.add(itemKey(item)));
      else wizardState.ticked.clear();
      drawList();
      updateFooterControls();
    });
  });

  drawList();
  container.append(controls, count, tableWrap);
}

function lighterOptions(item) {
  const own = lower(item.name);
  return wizardState.items
    .filter((other) => DOABLE_TYPES.includes(lower(other.type)) && lower(other.name) !== own)
    .sort((a, b) => lower(a.name).localeCompare(lower(b.name)))
    .map((other) => {
      const elsewhere = pointedName(other.mini_of);
      const note = elsewhere && elsewhere !== own ? ` (now the lighter version of ${other.mini_of})` : "";
      return { value: String(other.name), text: `${other.name}${note}` };
    });
}

function renderSaveStep(container) {
  const { desired, rows } = plannedChanges();
  const intro = document.createElement("div");
  intro.className = "status-intro";
  intro.innerHTML = Object.keys(desired).length
    ? `Needs to save: <strong>${escapeHtml(formatReq(desired))}</strong>. Pick a lighter version where you have one: on a day
       the item is too much, Kairos plans that one instead, and doing it counts for the item (its streak and its commitment).`
    : `No needs chosen on step 1: only the lighter versions you pick here change.`;
  container.appendChild(intro);

  const wrap = document.createElement("div");
  wrap.className = "preview-table-wrap";
  let html = `<table class="preview-table"><thead><tr><th>Item</th><th>Needs now</th><th>Needs after saving</th><th>Lighter version</th></tr></thead><tbody>`;
  rows.forEach((row, index) => {
    const nowLabel = row.lighterNow ? `${row.lighterNow.name}${row.lighterNow.more ? ` (+${row.lighterNow.more} more)` : ""}` : "";
    html += `<tr>
      <td>${escapeHtml(row.item.name)} <span class="tone-muted">(${escapeHtml(lower(row.item.type))})</span></td>
      <td>${escapeHtml(formatReq(row.needs.merged))}</td>
      <td>${row.needsChange ? escapeHtml(formatReq({ ...row.needs.legacy, ...row.next })) : '<span class="tone-muted">unchanged</span>'}</td>
      <td><select class="scope-select" data-row="${index}"></select>
        ${nowLabel ? `<div class="tone-muted" style="font-size:11px;margin-top:3px;">now: ${escapeHtml(nowLabel)}</div>` : ""}</td>
    </tr>`;
  });
  html += "</tbody></table>";
  wrap.innerHTML = html;
  wrap.querySelectorAll("select[data-row]").forEach((select) => {
    const row = rows[Number(select.dataset.row)];
    const key = itemKey(row.item);
    const current = row.chosen !== undefined ? row.chosen : (row.lighterNow?.name || "");
    const opts = [{ value: "", text: "(none)" }, ...lighterOptions(row.item)];
    if (current && !opts.some((o) => lower(o.value) === lower(current))) opts.push({ value: current, text: current });
    opts.forEach(({ value, text }) => {
      const opt = document.createElement("option");
      opt.value = value;
      opt.textContent = text;
      if (lower(value) === lower(current)) opt.selected = true;
      select.appendChild(opt);
    });
    select.addEventListener("change", () => {
      wizardState.lighter.set(key, select.value);
      updateFooterControls();
    });
  });
  container.appendChild(wrap);

  const advanced = document.createElement("div");
  advanced.className = "scope-card";
  advanced.innerHTML = `
    <details>
      <summary>Advanced</summary>
      <div class="scope-controls">
        <div>
          <label>When an item already has needs</label>
          <select class="scope-select" data-field="mode">
            <option value="set">Replace only the statuses chosen here, keep its others</option>
            <option value="merge">Add the values chosen here to what it has</option>
            <option value="replace">Replace all its needs with these</option>
          </select>
        </div>
      </div>
      <div class="scope-inline" style="margin-top:10px;">
        <label><input type="checkbox" data-field="writeLegacyKeys"> Also write each status as its own top-level key (older files)</label>
      </div>
    </details>
  `;
  const mode = advanced.querySelector('[data-field="mode"]');
  mode.value = wizardState.filters.mode;
  mode.addEventListener("change", () => {
    wizardState.filters.mode = mode.value;
    renderCurrentStep();
    advanced.querySelector("details")?.setAttribute("open", "");
  });
  const legacy = advanced.querySelector('[data-field="writeLegacyKeys"]');
  legacy.checked = Boolean(wizardState.filters.writeLegacyKeys);
  legacy.addEventListener("change", () => {
    wizardState.filters.writeLegacyKeys = legacy.checked;
  });
  container.appendChild(advanced);
}

function renderCurrentStep() {
  if (!refs?.body || !wizardState) return;
  const openAdvanced = !!refs.body.querySelector("details[open]");
  refs.body.innerHTML = "";
  const wrap = document.createElement("div");
  wrap.className = "status-map-content";
  if (wizardState.step === 0) renderNeedsStep(wrap);
  else if (wizardState.step === 1) renderItemsStep(wrap);
  else renderSaveStep(wrap);
  refs.body.appendChild(wrap);
  if (openAdvanced && wizardState.step === 2) wrap.querySelector("details")?.setAttribute("open", "");
  renderStepper();
  updateFooterControls();
}

function updateFooterControls() {
  if (!refs || !wizardState) return;
  const validation = validateStep(wizardState.step);
  refs.prev.disabled = wizardState.busy || wizardState.step === 0;
  refs.next.disabled = wizardState.busy || wizardState.step >= STEP_DEFS.length - 1 || !validation.valid;
  refs.apply.disabled = wizardState.busy || wizardState.step !== STEP_DEFS.length - 1 || !validation.valid;
  refs.undo.disabled = wizardState.busy || !wizardState.lastBatch?.ops?.length;
  refs.validation.textContent = validation.valid ? "" : validation.message;
  refs.validation.className = validation.valid ? "tone-muted" : "tone-warn";
}

function moveStep(delta) {
  const target = wizardState.step + delta;
  if (target < 0 || target >= STEP_DEFS.length) return;
  const validation = validateStep(wizardState.step);
  if (delta > 0 && !validation.valid) return;
  wizardState.step = target;
  renderCurrentStep();
}

async function postItem(type, name, properties) {
  return apiRequest("/api/item", { method: "POST", body: { type, name, properties } });
}

async function reloadItems() {
  try {
    const refreshed = await loadItems();
    wizardState.items = refreshed.items;
    wizardState.itemTypes = refreshed.itemTypes;
  } catch {}
}

async function applyChanges() {
  if (wizardState.busy) return;
  const { desired, rows } = plannedChanges();
  const work = rows.filter((r) => r.needsChange || r.lighterChange);
  if (!work.length) {
    setStatus("Nothing to save.", "warn");
    return;
  }
  wizardState.busy = true;
  updateFooterControls();
  setStatus(`Saving ${work.length} item(s)...`, "info");

  const ops = [];
  const failures = [];
  const knownStatusKeys = wizardState.dimensions.map((d) => d.slug);
  const byName = (name) => wizardState.items.find((it) => lower(it.name) === lower(name) && DOABLE_TYPES.includes(lower(it.type)))
    || wizardState.items.find((it) => lower(it.name) === lower(name));
  const record = async (type, name, properties, before) => {
    try {
      await postItem(type, name, properties);
      ops.push({ type, name, before });
    } catch (err) {
      failures.push({ type, name, error: String(err?.message || err) });
    }
  };

  for (const row of work) {
    const { item } = row;
    if (row.needsChange) {
      const properties = { status_requirements: Object.keys(row.next).length ? row.next : null };
      const before = { status_requirements: Object.keys(row.needs.direct).length ? row.needs.direct : null };
      if (wizardState.filters.writeLegacyKeys) {
        Object.entries(desired).forEach(([key, vals]) => {
          properties[key] = vals.length <= 1 ? (vals[0] || null) : vals;
          before[key] = row.needs.legacy[key] ? (row.needs.legacy[key].length <= 1 ? row.needs.legacy[key][0] : row.needs.legacy[key]) : null;
        });
      }
      await record(item.type, item.name, properties, before);
    }
    if (row.lighterChange) {
      const now = row.lighterNow;
      // One lighter version per item, saved one way: `mini_of` on the lighter one.
      if (now?.via === "mini_of" && now.holder && lower(now.holder.name) !== lower(row.chosen)) {
        await record(now.holder.type, now.holder.name, { mini_of: null }, { mini_of: now.holder.mini_of ?? null });
      }
      if (item.mini_variant) {
        await record(item.type, item.name, { mini_variant: null }, { mini_variant: item.mini_variant });
      }
      if (row.chosen) {
        const lighter = byName(row.chosen);
        if (lighter) await record(lighter.type, lighter.name, { mini_of: String(item.name) }, { mini_of: lighter.mini_of ?? null });
        else failures.push({ type: "", name: row.chosen, error: "not found" });
      }
    }
  }

  wizardState.lastBatch = { ops };
  wizardState.lighter.clear();
  wizardState.busy = false;
  await reloadItems();
  renderCurrentStep();
  if (failures.length) {
    setStatus(`Saved ${ops.length} change(s), ${failures.length} failed.`, "warn");
    console.warn("[Chronos][StatusMappingWizard] failures", failures);
  } else {
    setStatus(`Saved ${ops.length} change(s). Undo works until you close this.`, "success");
  }
  try {
    contextRef?.bus?.emit?.("wizard:status_mapping:applied", {
      updated: ops.length,
      failed: failures.length,
      map: desired,
    });
  } catch {}
}

async function undoLastBatch() {
  const batch = wizardState?.lastBatch;
  if (!batch?.ops?.length || wizardState.busy) return;
  wizardState.busy = true;
  updateFooterControls();
  setStatus(`Undoing ${batch.ops.length} change(s)...`, "warn");
  const failures = [];
  for (const op of [...batch.ops].reverse()) {
    try {
      await postItem(op.type, op.name, op.before);
    } catch (err) {
      failures.push({ type: op.type, name: op.name, error: String(err?.message || err) });
    }
  }
  wizardState.lastBatch = null;
  wizardState.busy = false;
  await reloadItems();
  renderCurrentStep();
  if (failures.length) {
    setStatus(`Undo finished with ${failures.length} failure(s).`, "warn");
    console.warn("[Chronos][StatusMappingWizard] undo failures", failures);
  } else {
    setStatus("Undone: the items are as they were.", "success");
  }
}

function buildUI() {
  overlayEl = document.createElement("div");
  overlayEl.className = "chronos-wizard-overlay";
  overlayEl.dataset.wizardOverlay = OVERLAY_TAG;
  overlayEl.innerHTML = `
    <div class="chronos-wizard-shell status-map-shell">
      <div class="status-map-top">
        <div>
          <h1>Status needs and lighter versions</h1>
          <p>How an item behaves on a bad day: what it needs (energy, health ...) and the lighter version Kairos plans instead when you are below that.</p>
        </div>
        <button class="status-map-close" data-close type="button">Close</button>
      </div>
      <div class="wizard-progress chronos-wizard-stepper" data-stepper></div>
      <div class="chronos-wizard-body" data-body></div>
      <div class="chronos-wizard-footer">
        <div class="chronos-wizard-status">
          <div data-status class="tone-muted"></div>
          <div data-validation class="tone-muted"></div>
        </div>
        <div class="chronos-wizard-actions">
          <button type="button" data-prev>Back</button>
          <button type="button" data-next class="primary">Next</button>
          <button type="button" data-apply class="primary">Save</button>
          <button type="button" data-undo>Undo</button>
        </div>
      </div>
    </div>
  `;
  document.body.appendChild(overlayEl);
  refs = {
    body: overlayEl.querySelector("[data-body]"),
    stepper: overlayEl.querySelector("[data-stepper]"),
    prev: overlayEl.querySelector("[data-prev]"),
    next: overlayEl.querySelector("[data-next]"),
    apply: overlayEl.querySelector("[data-apply]"),
    undo: overlayEl.querySelector("[data-undo]"),
    status: overlayEl.querySelector("[data-status]"),
    validation: overlayEl.querySelector("[data-validation]"),
    close: overlayEl.querySelector("[data-close]"),
  };
  refs.prev.addEventListener("click", () => moveStep(-1));
  refs.next.addEventListener("click", () => moveStep(1));
  refs.apply.addEventListener("click", () => {
    applyChanges().catch((err) => {
      wizardState.busy = false;
      updateFooterControls();
      setStatus(String(err?.message || err), "error");
    });
  });
  refs.undo.addEventListener("click", () => {
    undoLastBatch().catch((err) => {
      wizardState.busy = false;
      updateFooterControls();
      setStatus(String(err?.message || err), "error");
    });
  });
  refs.close.addEventListener("click", closeWizard);
  overlayEl.addEventListener("click", (ev) => {
    if (ev.target === overlayEl) closeWizard();
  });
  keyHandler = (ev) => {
    if (ev.key === "Escape") closeWizard();
  };
  window.addEventListener("keydown", keyHandler);
}

export async function launch(context, options = {}) {
  injectStyles();
  contextRef = context || null;
  optionsRef = options || {};
  wizardState = defaultState();
  buildUI();
  setStatus("Loading your statuses and items...", "info");
  try {
    const [dimensions, data] = await Promise.all([loadStatusDimensions(), loadItems()]);
    wizardState.dimensions = dimensions;
    wizardState.items = data.items;
    wizardState.itemTypes = data.itemTypes;
    dimensions.forEach((dim) => {
      wizardState.need[dim.slug] = "";
      wizardState.selectedValues[dim.slug] = new Set();
      wizardState.manualValues[dim.slug] = "";
    });
    renderCurrentStep();
    if (!dimensions.length) {
      setStatus("No statuses are set up (status_settings.yml).", "warn");
    } else {
      setStatus(`${data.items.length} items.`, "success");
    }
    try {
      contextRef?.bus?.emit?.("wizard:opened", { wizard: options?.wizard || "StatusMapping" });
    } catch {}
  } catch (err) {
    setStatus(`Could not load: ${String(err?.message || err)}`, "error");
    console.error("[Chronos][StatusMappingWizard] launch error", err);
  }
}
