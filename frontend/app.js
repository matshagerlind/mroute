const ZONE_COLORS = {
  1: "#96a0ae",
  2: "#1fa0ff",
  3: "#34c759",
  4: "#f5a623",
  5: "#ef5350",
  6: "#bc5ccf",
};

const ICONS = {
  up: `<svg width="13" height="13" viewBox="0 0 16 16" fill="none"><path d="M4 10l4-4 4 4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  down: `<svg width="13" height="13" viewBox="0 0 16 16" fill="none"><path d="M4 6l4 4 4-4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  dup: `<svg width="13" height="13" viewBox="0 0 16 16" fill="none"><rect x="5.5" y="5.5" width="7.5" height="7.5" rx="1.2" stroke="currentColor" stroke-width="1.4"/><path d="M10.5 5.5V3.7A1.2 1.2 0 0 0 9.3 2.5H3.7A1.2 1.2 0 0 0 2.5 3.7v5.6a1.2 1.2 0 0 0 1.2 1.2h1.8" stroke="currentColor" stroke-width="1.4"/></svg>`,
  del: `<svg width="13" height="13" viewBox="0 0 16 16" fill="none"><path d="M4.2 4.2l7.6 7.6M11.8 4.2l-7.6 7.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>`,
  repeat: `<svg width="14" height="14" viewBox="0 0 16 16" fill="none"><path d="M12.5 5.5H4.2A2.2 2.2 0 0 0 2 7.7v.6M3.5 10.5h8.3A2.2 2.2 0 0 0 14 8.3v-.6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M10.5 3.3l2.2 2.2-2.2 2.2M5.5 8.3L3.3 10.5l2.2 2.2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
};

function renderMiniSparkline(summary) {
  if (!summary || !summary.segments || !summary.segments.length || !summary.total_duration_seconds) {
    return "";
  }
  const w = 48;
  const h = 18;
  const maxPct = Math.max(115, ...summary.segments.map((s) => s.percent_ftp));
  const total = summary.total_duration_seconds;
  const bars = summary.segments
    .map((seg) => {
      const x = ((seg.start_seconds / total) * w).toFixed(2);
      const bw = Math.max(1.2, (seg.duration_seconds / total) * w - 0.5).toFixed(2);
      const bh = Math.max(2, (seg.percent_ftp / maxPct) * (h - 2)).toFixed(2);
      const y = (h - bh).toFixed(2);
      const fill = ZONE_COLORS[seg.zone] || ZONE_COLORS[2];
      return `<rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="0.6" fill="${fill}" />`;
    })
    .join("");
  return `<svg class="mini-sparkline" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">${bars}</svg>`;
}

const state = {
  settings: { ftp: 250, erg_tolerance_watts: 3 },
  garmin: { connected: false, display_name: null },
  savedWorkouts: [],
  templates: [],
  activeWorkoutId: null,
  workout: {
    name: "New Cycling Workout",
    description: "",
    items: [],
  },
  summary: null,
};

function uid() {
  return Math.random().toString(36).slice(2, 10);
}

function formatDuration(sec) {
  const s = Math.max(0, Math.round(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const rem = s % 60;
  if (h > 0) {
    return `${h}:${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  }
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

function todayISO() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function showToast(msg, type = "info") {
  const container = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {}
    throw new Error(detail);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return res;
}

function defaultStep(stepType = "interval") {
  const presets = {
    warmup: { name: "Warm Up", duration_seconds: 600, value: 58 },
    interval: { name: "Interval", duration_seconds: 300, value: 95 },
    recovery: { name: "Recovery", duration_seconds: 180, value: 55 },
    cooldown: { name: "Cool Down", duration_seconds: 300, value: 50 },
    rest: { name: "Rest", duration_seconds: 120, value: 45 },
  };
  const p = presets[stepType] || presets.interval;
  return {
    type: "step",
    id: uid(),
    name: p.name,
    step_type: stepType,
    duration_seconds: p.duration_seconds,
    power: { mode: "percent_ftp", value: p.value },
    cadence: null,
  };
}

function defaultRepeatGroup() {
  return {
    type: "repeat",
    id: uid(),
    iterations: 4,
    steps: [defaultStep("interval"), defaultStep("recovery")],
  };
}

function stepWattsLabel(step) {
  if (!step.power) return "Open";
  const ftp = state.settings.ftp || 250;
  if (step.power.mode === "percent_ftp") {
    const w = Math.round((ftp * step.power.value) / 100);
    return `→ ${w} W`;
  }
  const pct = Math.round((step.power.value / ftp) * 100);
  return `→ ${pct}%`;
}

/* ---------- Preview & Chart ---------- */

let previewTimer = null;
function schedulePreview() {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(refreshPreview, 60);
}

async function refreshPreview() {
  try {
    const summary = await api("/api/workouts/preview", {
      method: "POST",
      body: JSON.stringify(state.workout),
    });
    state.summary = summary;
    renderMetrics(summary);
    renderChart(summary);
  } catch (err) {
    console.error("Preview error:", err);
  }
}

function renderMetrics(summary) {
  document.getElementById("metricDuration").textContent = formatDuration(
    summary.total_duration_seconds
  );
  document.getElementById("metricTss").textContent = summary.estimated_tss.toFixed(0);
  document.getElementById("metricIf").textContent = summary.intensity_factor.toFixed(2);
  document.getElementById("metricNp").textContent = `${summary.normalized_power} W`;
  document.getElementById("metricAvg").textContent = `${summary.avg_watts} W`;
}

function renderChart(summary) {
  const container = document.getElementById("chartContainer");
  const svg = document.getElementById("powerChart");
  const tooltip = document.getElementById("chartTooltip");
  svg.innerHTML = "";

  const W = Math.max(360, Math.round(container.clientWidth || 900));
  const H = Math.max(180, Math.round(container.clientHeight || 220));
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);

  const padL = 44;
  const padR = 14;
  const padT = 16;
  const padB = 26;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  if (!summary || !summary.segments.length || summary.total_duration_seconds === 0) {
    svg.innerHTML = `<text x="${W / 2}" y="${H / 2}" fill="#8f9aa8" font-size="13" text-anchor="middle">Add workout blocks below to preview your power profile</text>`;
    return;
  }

  const maxPct = Math.max(
    130,
    ...summary.segments.map((s) => s.percent_ftp + 15)
  );
  const totalSec = summary.total_duration_seconds;

  const yForPct = (pct) => padT + plotH - (pct / maxPct) * plotH;

  // Baseline (0%)
  const baseLine = document.createElementNS("http://www.w3.org/2000/svg", "line");
  baseLine.setAttribute("x1", padL);
  baseLine.setAttribute("x2", W - padR);
  baseLine.setAttribute("y1", padT + plotH);
  baseLine.setAttribute("y2", padT + plotH);
  baseLine.setAttribute("stroke", "#3d4452");
  baseLine.setAttribute("stroke-width", "1");
  svg.appendChild(baseLine);

  // Grid lines & Y-axis labels
  [50, 75, 100, 125].forEach((pct) => {
    if (pct > maxPct) return;
    const y = Math.round(yForPct(pct)) + 0.5;
    const isFtp = pct === 100;
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", padL);
    line.setAttribute("x2", W - padR);
    line.setAttribute("y1", y);
    line.setAttribute("y2", y);
    line.setAttribute("stroke", isFtp ? "rgba(245, 166, 35, 0.8)" : "#2c323d");
    line.setAttribute("stroke-width", isFtp ? "1.25" : "1");
    line.setAttribute("stroke-dasharray", isFtp ? "5 3" : "2 3");
    svg.appendChild(line);

    const lbl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    lbl.setAttribute("x", padL - 8);
    lbl.setAttribute("y", y + 3.5);
    lbl.setAttribute("fill", isFtp ? "#f7b84b" : "#9aa4b2");
    lbl.setAttribute("font-size", "10.5");
    lbl.setAttribute("font-weight", isFtp ? "700" : "500");
    lbl.setAttribute("text-anchor", "end");
    lbl.textContent = isFtp ? "FTP" : `${pct}%`;
    svg.appendChild(lbl);
  });

  // Bars
  summary.segments.forEach((seg) => {
    const x = padL + (seg.start_seconds / totalSec) * plotW;
    const bw = Math.max(2, (seg.duration_seconds / totalSec) * plotW - 1.5);
    const y = yForPct(seg.percent_ftp);
    const bh = Math.max(2, padT + plotH - y);
    const zoneColor = ZONE_COLORS[seg.zone] || ZONE_COLORS[2];

    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", x);
    rect.setAttribute("y", y);
    rect.setAttribute("width", bw);
    rect.setAttribute("height", bh);
    rect.setAttribute("rx", "1.5");
    rect.setAttribute("fill", zoneColor);
    rect.setAttribute("fill-opacity", "0.9");
    rect.setAttribute("class", "chart-bar");

    rect.addEventListener("mousemove", (ev) => {
      const box = container.getBoundingClientRect();
      const cadStr = seg.cadence
        ? `<div class="tt-row"><span>Cadence</span><strong>${seg.cadence.low}–${seg.cadence.high} RPM</strong></div>`
        : "";
      tooltip.innerHTML = `
        <div class="tt-head"><span class="tt-dot" style="background:${zoneColor}"></span><strong>${escapeHtml(seg.name)}</strong><span class="tt-zone">Z${seg.zone}</span></div>
        <div class="tt-row"><span>Duration</span><strong>${formatDuration(seg.duration_seconds)}</strong></div>
        <div class="tt-row"><span>Power</span><strong>${seg.target_watts} W <span class="tt-muted">(${seg.percent_ftp}%)</span></strong></div>
        <div class="tt-row"><span>ERG Band</span><strong>${seg.low_watts}–${seg.high_watts} W</strong></div>
        ${cadStr}
      `;
      tooltip.classList.remove("hidden");
      const left = Math.min(box.width - 196, Math.max(8, ev.clientX - box.left + 12));
      const top = Math.max(8, ev.clientY - box.top - 76);
      tooltip.style.left = `${left}px`;
      tooltip.style.top = `${top}px`;
    });

    rect.addEventListener("mouseleave", () => {
      tooltip.classList.add("hidden");
    });

    rect.addEventListener("click", () => {
      const targetEl = document.querySelector(`[data-step-id="${seg.step_id}"]`);
      if (targetEl) {
        targetEl.scrollIntoView({ behavior: "smooth", block: "center" });
        targetEl.classList.add("highlight");
        setTimeout(() => targetEl.classList.remove("highlight"), 1200);
      }
    });

    svg.appendChild(rect);
  });

  // X-axis time markers
  const ticks = 4;
  for (let i = 0; i <= ticks; i++) {
    const t = Math.round((totalSec * i) / ticks);
    const x = padL + (plotW * i) / ticks;

    const tick = document.createElementNS("http://www.w3.org/2000/svg", "line");
    tick.setAttribute("x1", x);
    tick.setAttribute("x2", x);
    tick.setAttribute("y1", padT + plotH);
    tick.setAttribute("y2", padT + plotH + 4);
    tick.setAttribute("stroke", "#4a5363");
    tick.setAttribute("stroke-width", "1");
    svg.appendChild(tick);

    const lbl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    lbl.setAttribute("x", x);
    lbl.setAttribute("y", H - 7);
    lbl.setAttribute("fill", "#9aa4b2");
    lbl.setAttribute("font-size", "10.5");
    lbl.setAttribute("font-weight", "500");
    lbl.setAttribute("text-anchor", i === ticks ? "end" : i === 0 ? "start" : "middle");
    lbl.textContent = formatDuration(t);
    svg.appendChild(lbl);
  }
}

/* ---------- Block Builder Rendering ---------- */

function buildStepElement(step, parentList, idx) {
  const el = document.createElement("div");
  el.className = "step-card";
  el.dataset.stepId = step.id;
  el.dataset.stepType = step.step_type;

  const mins = Math.floor(step.duration_seconds / 60);
  const secs = step.duration_seconds % 60;
  const powerMode = step.power ? step.power.mode : "percent_ftp";
  const powerVal = step.power ? step.power.value : 65;
  const cadLow = step.cadence ? step.cadence.low : "";
  const cadHigh = step.cadence ? step.cadence.high : "";

  el.innerHTML = `
    <select class="ctrl-select js-type" title="Step Type">
      <option value="warmup" ${step.step_type === "warmup" ? "selected" : ""}>Warm Up</option>
      <option value="interval" ${step.step_type === "interval" ? "selected" : ""}>Interval</option>
      <option value="recovery" ${step.step_type === "recovery" ? "selected" : ""}>Recovery</option>
      <option value="cooldown" ${step.step_type === "cooldown" ? "selected" : ""}>Cool Down</option>
      <option value="rest" ${step.step_type === "rest" ? "selected" : ""}>Rest</option>
    </select>

    <input class="ctrl-input js-name" type="text" value="${escapeHtml(step.name)}" placeholder="Step name" />

    <div class="ctrl-group ctrl-duration" title="Duration (minutes : seconds)">
      <span class="input-unit-box">
        <input class="ctrl-input num-sm js-min" type="number" min="0" max="600" value="${mins}" />
        <span class="unit-tag">m</span>
      </span>
      <span class="input-unit-box">
        <input class="ctrl-input num-sm js-sec" type="number" min="0" max="59" value="${secs}" />
        <span class="unit-tag">s</span>
      </span>
    </div>

    <div class="ctrl-group ctrl-power" title="Target Power (% FTP or Watts)">
      <input class="ctrl-input num-md js-power-val" type="number" min="20" max="1500" step="1" value="${powerVal}" />
      <select class="ctrl-select js-power-mode">
        <option value="percent_ftp" ${powerMode === "percent_ftp" ? "selected" : ""}>% FTP</option>
        <option value="watts" ${powerMode === "watts" ? "selected" : ""}>W</option>
      </select>
      <span class="watts-preview js-watts-preview">${stepWattsLabel(step)}</span>
    </div>

    <div class="ctrl-group ctrl-cadence" title="Optional Cadence Target (RPM)">
      <span class="cad-label">RPM</span>
      <input class="ctrl-input num-sm js-cad-low" type="number" min="30" max="160" placeholder="—" value="${cadLow}" />
      <span class="cad-sep">–</span>
      <input class="ctrl-input num-sm js-cad-high" type="number" min="30" max="160" placeholder="—" value="${cadHigh}" />
    </div>

    <div class="row-actions">
      <button class="icon-btn js-up" title="Move Up" aria-label="Move Up">${ICONS.up}</button>
      <button class="icon-btn js-down" title="Move Down" aria-label="Move Down">${ICONS.down}</button>
      <button class="icon-btn js-dup" title="Duplicate" aria-label="Duplicate">${ICONS.dup}</button>
      <button class="icon-btn danger js-del" title="Delete" aria-label="Delete">${ICONS.del}</button>
    </div>
  `;

  el.querySelector(".js-type").addEventListener("change", (e) => {
    step.step_type = e.target.value;
    el.dataset.stepType = step.step_type;
    schedulePreview();
  });

  el.querySelector(".js-name").addEventListener("input", (e) => {
    step.name = e.target.value;
    schedulePreview();
  });

  const updateDur = () => {
    const m = Math.max(0, parseInt(el.querySelector(".js-min").value || "0", 10));
    const s = Math.max(0, Math.min(59, parseInt(el.querySelector(".js-sec").value || "0", 10)));
    step.duration_seconds = Math.max(5, m * 60 + s);
    schedulePreview();
  };
  el.querySelector(".js-min").addEventListener("input", updateDur);
  el.querySelector(".js-sec").addEventListener("input", updateDur);

  const updatePower = () => {
    const mode = el.querySelector(".js-power-mode").value;
    const val = Math.max(0, parseFloat(el.querySelector(".js-power-val").value || "0"));
    step.power = { mode, value: val };
    el.querySelector(".js-watts-preview").textContent = stepWattsLabel(step);
    schedulePreview();
  };
  el.querySelector(".js-power-val").addEventListener("input", updatePower);
  el.querySelector(".js-power-mode").addEventListener("change", () => {
    const newMode = el.querySelector(".js-power-mode").value;
    const ftp = state.settings.ftp || 250;
    const curVal = parseFloat(el.querySelector(".js-power-val").value || "0");
    const converted =
      newMode === "watts"
        ? Math.round((ftp * curVal) / 100)
        : Math.round((curVal / ftp) * 100);
    el.querySelector(".js-power-val").value = converted;
    updatePower();
  });

  const updateCadence = () => {
    const lo = parseInt(el.querySelector(".js-cad-low").value, 10);
    const hi = parseInt(el.querySelector(".js-cad-high").value, 10);
    if (!Number.isNaN(lo) && !Number.isNaN(hi) && lo >= 30 && hi >= lo) {
      step.cadence = { low: lo, high: hi };
    } else if (!Number.isNaN(lo) && lo >= 30 && Number.isNaN(hi)) {
      step.cadence = { low: lo, high: lo + 10 };
    } else {
      step.cadence = null;
    }
    schedulePreview();
  };
  el.querySelector(".js-cad-low").addEventListener("change", updateCadence);
  el.querySelector(".js-cad-high").addEventListener("change", updateCadence);

  el.querySelector(".js-up").addEventListener("click", () => {
    if (idx > 0) {
      [parentList[idx - 1], parentList[idx]] = [parentList[idx], parentList[idx - 1]];
      renderBlocks();
      schedulePreview();
    }
  });
  el.querySelector(".js-down").addEventListener("click", () => {
    if (idx < parentList.length - 1) {
      [parentList[idx + 1], parentList[idx]] = [parentList[idx], parentList[idx + 1]];
      renderBlocks();
      schedulePreview();
    }
  });
  el.querySelector(".js-dup").addEventListener("click", () => {
    const clone = structuredClone(step);
    clone.id = uid();
    parentList.splice(idx + 1, 0, clone);
    renderBlocks();
    schedulePreview();
  });
  el.querySelector(".js-del").addEventListener("click", () => {
    parentList.splice(idx, 1);
    renderBlocks();
    schedulePreview();
  });

  return el;
}

function renderBlocks() {
  const list = document.getElementById("blocksList");
  list.innerHTML = "";

  if (!state.workout.items.length) {
    list.innerHTML = `<div class="empty-hint">No blocks yet — click "+ Warm Up", "+ Interval", or "+ Repeat Group" above.</div>`;
    return;
  }

  state.workout.items.forEach((item, idx) => {
    if (item.type === "repeat") {
      const box = document.createElement("div");
      box.className = "repeat-card";
      box.innerHTML = `
        <div class="repeat-header">
          <div class="repeat-title">
            <span class="repeat-ico">${ICONS.repeat}</span>
            <span>Repeat</span>
            <input class="ctrl-input num-sm js-iters" type="number" min="1" max="50" value="${item.iterations}" />
            <span class="repeat-sub">times</span>
          </div>
          <div class="row-actions">
            <button class="btn btn-sm btn-outline js-add-child">+ Step</button>
            <button class="icon-btn js-up" title="Move Up" aria-label="Move Up">${ICONS.up}</button>
            <button class="icon-btn js-down" title="Move Down" aria-label="Move Down">${ICONS.down}</button>
            <button class="icon-btn js-dup" title="Duplicate Group" aria-label="Duplicate Group">${ICONS.dup}</button>
            <button class="icon-btn danger js-del" title="Delete Group" aria-label="Delete Group">${ICONS.del}</button>
          </div>
        </div>
        <div class="repeat-children"></div>
      `;

      box.querySelector(".js-iters").addEventListener("input", (e) => {
        item.iterations = Math.max(1, Math.min(50, parseInt(e.target.value || "1", 10)));
        schedulePreview();
      });
      box.querySelector(".js-add-child").addEventListener("click", () => {
        item.steps.push(defaultStep("interval"));
        renderBlocks();
        schedulePreview();
      });
      box.querySelector(".js-up").addEventListener("click", () => {
        if (idx > 0) {
          [state.workout.items[idx - 1], state.workout.items[idx]] = [
            state.workout.items[idx],
            state.workout.items[idx - 1],
          ];
          renderBlocks();
          schedulePreview();
        }
      });
      box.querySelector(".js-down").addEventListener("click", () => {
        if (idx < state.workout.items.length - 1) {
          [state.workout.items[idx + 1], state.workout.items[idx]] = [
            state.workout.items[idx],
            state.workout.items[idx + 1],
          ];
          renderBlocks();
          schedulePreview();
        }
      });
      box.querySelector(".js-dup").addEventListener("click", () => {
        const clone = structuredClone(item);
        clone.id = uid();
        clone.steps.forEach((s) => (s.id = uid()));
        state.workout.items.splice(idx + 1, 0, clone);
        renderBlocks();
        schedulePreview();
      });
      box.querySelector(".js-del").addEventListener("click", () => {
        state.workout.items.splice(idx, 1);
        renderBlocks();
        schedulePreview();
      });

      const childWrap = box.querySelector(".repeat-children");
      item.steps.forEach((child, cIdx) => {
        childWrap.appendChild(buildStepElement(child, item.steps, cIdx));
      });
      list.appendChild(box);
    } else {
      list.appendChild(buildStepElement(item, state.workout.items, idx));
    }
  });
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/* ---------- Sidebar Rendering ---------- */

function renderSavedWorkouts() {
  const el = document.getElementById("savedWorkoutsList");
  if (!state.savedWorkouts.length) {
    el.innerHTML = `<div class="empty-hint">No saved workouts yet. Pick a template below or build one!</div>`;
    return;
  }
  el.innerHTML = "";
  state.savedWorkouts.forEach(({ workout, summary }) => {
    const row = document.createElement("div");
    row.className = `workout-item ${state.activeWorkoutId === workout.id ? "active" : ""}`;
    row.innerHTML = `
      <div class="workout-item-info">
        <div class="workout-item-title">${escapeHtml(workout.name)}</div>
        <div class="workout-item-meta">${formatDuration(summary.total_duration_seconds)} · ${summary.estimated_tss.toFixed(0)} TSS${workout.garmin_workout_id ? ' · <span class="synced-badge">Synced</span>' : ""}</div>
      </div>
      <div class="workout-item-right">
        ${renderMiniSparkline(summary)}
        <button class="icon-btn danger js-del-saved" title="Delete" aria-label="Delete">${ICONS.del}</button>
      </div>
    `;
    row.addEventListener("click", (e) => {
      if (e.target.closest(".js-del-saved")) return;
      loadWorkoutIntoEditor(workout, workout.id);
    });
    row.querySelector(".js-del-saved").addEventListener("click", () => {
      openDeleteModal(workout);
    });
    el.appendChild(row);
  });
}

function renderTemplates() {
  const el = document.getElementById("templatesList");
  el.innerHTML = "";
  state.templates.forEach((tpl) => {
    const row = document.createElement("div");
    row.className = "workout-item";
    row.innerHTML = `
      <div class="workout-item-info">
        <div class="workout-item-title">${escapeHtml(tpl.workout.name)}</div>
        <div class="workout-item-meta">${tpl.category} · ${formatDuration(tpl.summary.total_duration_seconds)} · ${tpl.summary.estimated_tss.toFixed(0)} TSS</div>
      </div>
      <div class="workout-item-right">
        ${renderMiniSparkline(tpl.summary)}
      </div>
    `;
    row.addEventListener("click", () => {
      const clone = structuredClone(tpl.workout);
      loadWorkoutIntoEditor(clone, null);
      showToast(`Loaded template: ${tpl.workout.name}`);
    });
    el.appendChild(row);
  });
}

function loadWorkoutIntoEditor(w, savedId) {
  state.activeWorkoutId = savedId;
  state.workout = {
    name: w.name,
    description: w.description || "",
    items: structuredClone(w.items || []),
  };
  document.getElementById("workoutName").value = state.workout.name;
  document.getElementById("workoutDesc").value = state.workout.description;
  renderSavedWorkouts();
  renderBlocks();
  refreshPreview();
}

/* ---------- Garmin Status & Modal ---------- */

function renderGarminStatus() {
  const area = document.getElementById("garminStatusArea");
  if (state.garmin.connected) {
    area.innerHTML = `
      <span class="inline-setting">
        <span class="status-dot connected"></span>
        <span>${escapeHtml(state.garmin.display_name || "Garmin")}</span>
      </span>
      <button id="garminLogoutBtn" class="btn btn-sm btn-outline">Disconnect</button>
    `;
    document.getElementById("garminLogoutBtn").addEventListener("click", async () => {
      await api("/api/garmin/logout", { method: "POST" });
      state.garmin = { connected: false, display_name: null };
      renderGarminStatus();
      showToast("Disconnected from Garmin Connect");
    });
  } else {
    area.innerHTML = `
      <button id="garminConnectBtn" class="btn btn-outline">
        <span class="status-dot disconnected"></span>
        Connect Garmin
      </button>
    `;
    document.getElementById("garminConnectBtn").addEventListener("click", openGarminModal);
  }
}

function openGarminModal() {
  document.getElementById("garminModal").classList.remove("hidden");
  document.getElementById("garminLoginForm").classList.remove("hidden");
  document.getElementById("garminMfaForm").classList.add("hidden");
  document.getElementById("garminModalError").classList.add("hidden");
}

function closeGarminModal() {
  document.getElementById("garminModal").classList.add("hidden");
}

function showModalError(msg) {
  const el = document.getElementById("garminModalError");
  el.textContent = msg;
  el.classList.remove("hidden");
}

let pendingDeleteWorkout = null;

function openDeleteModal(workout) {
  pendingDeleteWorkout = workout;
  document.getElementById("deleteWorkoutName").textContent = workout.name;
  document.getElementById("deleteWorkoutModal").classList.remove("hidden");
  document.getElementById("cancelDeleteBtn").focus();
}

function closeDeleteModal() {
  pendingDeleteWorkout = null;
  document.getElementById("deleteWorkoutModal").classList.add("hidden");
}

/* ---------- Save / Sync / Export Actions ---------- */

async function saveCurrentWorkout() {
  state.workout.name =
    document.getElementById("workoutName").value.trim() || "Untitled Workout";
  state.workout.description = document.getElementById("workoutDesc").value.trim();

  let res;
  if (state.activeWorkoutId) {
    res = await api(`/api/workouts/${state.activeWorkoutId}`, {
      method: "PUT",
      body: JSON.stringify(state.workout),
    });
  } else {
    res = await api("/api/workouts", {
      method: "POST",
      body: JSON.stringify(state.workout),
    });
  }
  state.activeWorkoutId = res.workout.id;
  await loadSavedWorkouts();
  return res.workout;
}

async function loadSavedWorkouts() {
  state.savedWorkouts = await api("/api/workouts");
  renderSavedWorkouts();
}

async function init() {
  document.getElementById("scheduleDate").value = todayISO();

  const [settings, templates, workouts, garminStatus] = await Promise.all([
    api("/api/settings"),
    api("/api/templates"),
    api("/api/workouts"),
    api("/api/garmin/status"),
  ]);

  state.settings = settings;
  state.templates = templates;
  state.savedWorkouts = workouts;
  state.garmin = garminStatus;

  document.getElementById("ftpInput").value = settings.ftp;
  document.getElementById("tolInput").value = settings.erg_tolerance_watts;

  renderGarminStatus();
  renderSavedWorkouts();
  renderTemplates();

  if (workouts.length > 0) {
    loadWorkoutIntoEditor(workouts[0].workout, workouts[0].workout.id);
  } else if (templates.length > 0) {
    loadWorkoutIntoEditor(templates[0].workout, null);
  }

  // Settings listeners
  const saveSettings = async () => {
    const ftp = Math.max(50, Math.min(600, parseInt(document.getElementById("ftpInput").value || "250", 10)));
    const tol = Math.max(0, Math.min(50, parseInt(document.getElementById("tolInput").value || "3", 10)));
    state.settings = await api("/api/settings", {
      method: "PUT",
      body: JSON.stringify({ ftp, erg_tolerance_watts: tol }),
    });
    renderBlocks();
    refreshPreview();
    state.templates = await api("/api/templates");
    renderTemplates();
    await loadSavedWorkouts();
  };
  document.getElementById("ftpInput").addEventListener("change", saveSettings);
  document.getElementById("tolInput").addEventListener("change", saveSettings);

  // Workout title/desc
  document.getElementById("workoutName").addEventListener("input", (e) => {
    state.workout.name = e.target.value;
  });
  document.getElementById("workoutDesc").addEventListener("input", (e) => {
    state.workout.description = e.target.value;
  });

  // Add step / repeat buttons
  document.querySelectorAll("[data-add-step]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.workout.items.push(defaultStep(btn.dataset.addStep));
      renderBlocks();
      schedulePreview();
    });
  });
  document.getElementById("addRepeatBtn").addEventListener("click", () => {
    state.workout.items.push(defaultRepeatGroup());
    renderBlocks();
    schedulePreview();
  });

  // New workout
  document.getElementById("newWorkoutBtn").addEventListener("click", () => {
    loadWorkoutIntoEditor(
      {
        name: "Custom Cycling Workout",
        description: "",
        items: [defaultStep("warmup"), defaultStep("interval"), defaultStep("cooldown")],
      },
      null
    );
  });

  // Save
  document.getElementById("saveBtn").addEventListener("click", async () => {
    try {
      await saveCurrentWorkout();
      showToast("Workout saved", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Re-render SVG chart cleanly on container resize so axis text never stretches
  const chartBox = document.getElementById("chartContainer");
  if (typeof ResizeObserver !== "undefined" && chartBox) {
    new ResizeObserver(() => {
      if (state.summary) renderChart(state.summary);
    }).observe(chartBox);
  }

  // Sync to Garmin
  document.getElementById("syncGarminBtn").addEventListener("click", async () => {
    if (!state.garmin.connected) {
      openGarminModal();
      showToast("Connect your Garmin account first", "info");
      return;
    }
    const btn = document.getElementById("syncGarminBtn");
    const lbl = btn.querySelector(".btn-label") || btn;
    btn.disabled = true;
    lbl.textContent = "Syncing...";
    try {
      const saved = await saveCurrentWorkout();
      const scheduleEnabled = document.getElementById("scheduleEnabled").checked;
      const scheduleDate = scheduleEnabled
        ? document.getElementById("scheduleDate").value || null
        : null;
      const res = await api(`/api/garmin/sync/${saved.id}`, {
        method: "POST",
        body: JSON.stringify({ schedule_date: scheduleDate }),
      });
      await loadSavedWorkouts();
      if (res.scheduled) {
        showToast(`Synced to Garmin & scheduled for ${res.schedule_date}!`, "success");
      } else {
        showToast("Synced to Garmin Connect!", "success");
      }
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      lbl.textContent = "Sync to Garmin";
    }
  });

  // Download .fit
  document.getElementById("downloadFitBtn").addEventListener("click", async () => {
    try {
      state.workout.name =
        document.getElementById("workoutName").value.trim() || "cycling-workout";
      const res = await fetch("/api/export-fit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(state.workout),
      });
      if (!res.ok) throw new Error("Failed to generate .fit file");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const cd = res.headers.get("content-disposition") || "";
      const match = cd.match(/filename="([^"]+)"/);
      a.download = match ? match[1] : "cycling-workout.fit";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast("Downloaded .fit workout file", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Modal handlers
  document.getElementById("closeModalBtn").addEventListener("click", closeGarminModal);
  document.getElementById("garminModal").addEventListener("click", (e) => {
    if (e.target.id === "garminModal") closeGarminModal();
  });

  document.getElementById("closeDeleteModalBtn").addEventListener("click", closeDeleteModal);
  document.getElementById("cancelDeleteBtn").addEventListener("click", closeDeleteModal);
  document.getElementById("deleteWorkoutModal").addEventListener("click", (e) => {
    if (e.target.id === "deleteWorkoutModal") closeDeleteModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !document.getElementById("deleteWorkoutModal").classList.contains("hidden")) {
      closeDeleteModal();
    }
  });
  document.getElementById("confirmDeleteBtn").addEventListener("click", async () => {
    if (!pendingDeleteWorkout) return;
    const workout = pendingDeleteWorkout;
    const btn = document.getElementById("confirmDeleteBtn");
    btn.disabled = true;
    btn.textContent = "Deleting...";
    try {
      await api(`/api/workouts/${workout.id}`, { method: "DELETE" });
      if (state.activeWorkoutId === workout.id) state.activeWorkoutId = null;
      await loadSavedWorkouts();
      closeDeleteModal();
      showToast("Workout deleted");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Delete";
    }
  });

  document.getElementById("garminLoginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("garminLoginSubmit");
    btn.disabled = true;
    btn.textContent = "Signing in...";
    document.getElementById("garminModalError").classList.add("hidden");
    try {
      const email = document.getElementById("garminEmail").value.trim();
      const password = document.getElementById("garminPassword").value;
      const res = await api("/api/garmin/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      if (res.mfa_required) {
        document.getElementById("garminLoginForm").classList.add("hidden");
        document.getElementById("garminMfaForm").classList.remove("hidden");
        document.getElementById("garminMfaCode").focus();
      } else {
        state.garmin = { connected: true, display_name: res.display_name };
        renderGarminStatus();
        closeGarminModal();
        showToast(`Connected as ${res.display_name}`, "success");
      }
    } catch (err) {
      showModalError(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Sign In";
    }
  });

  document.getElementById("garminMfaForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("garminMfaSubmit");
    btn.disabled = true;
    btn.textContent = "Verifying...";
    document.getElementById("garminModalError").classList.add("hidden");
    try {
      const code = document.getElementById("garminMfaCode").value.trim();
      const res = await api("/api/garmin/mfa", {
        method: "POST",
        body: JSON.stringify({ code }),
      });
      state.garmin = { connected: true, display_name: res.display_name };
      renderGarminStatus();
      closeGarminModal();
      showToast(`Connected as ${res.display_name}`, "success");
    } catch (err) {
      showModalError(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Verify Code";
    }
  });
}

init();
