const state = {
  liveEvents: [], attackEvents: [], events: [], detections: [], telemetry: [],
  liveStatus: null, liveEvidence: null, filter: "", view: "overview",
};

const views = {
  overview: { eyebrow: "Security Operations", title: "Dashboard", context: "Overview" },
  topology: { eyebrow: "Asset and Trust Visibility", title: "Grid", context: "Topology" },
  telemetry: { eyebrow: "Process Visibility", title: "Meter", context: "Telemetry" },
  detections: { eyebrow: "Rule Engine", title: "Detection", context: "Queue" },
  events: { eyebrow: "Evidence Stream", title: "Event", context: "Log" },
  "live-lab": { eyebrow: "Controlled Exercise", title: "Live Attack", context: "Lab" },
};

const qs = (selector) => document.querySelector(selector);
const qsa = (selector) => [...document.querySelectorAll(selector)];

async function getJSON(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.message || data.error || `Request failed: ${response.status}`);
  return data;
}

function setText(id, value) { qs(id).textContent = value; }

function updateClock() {
  const now = new Date();
  setText("#utc-date", now.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" }).toUpperCase());
  setText("#utc-time", now.toLocaleTimeString("en-GB", { hour12: false, timeZone: "UTC" }));
}

function toast(message, error = false) {
  const element = qs("#toast");
  element.textContent = message;
  element.classList.toggle("error", error);
  element.classList.add("show");
  clearTimeout(window.toastTimer);
  window.toastTimer = setTimeout(() => element.classList.remove("show"), 3500);
}

function showView(view) {
  const selected = views[view] ? view : "overview";
  state.view = selected;
  qsa(".view-section").forEach((section) => {
    const visible = section.dataset.view === selected;
    section.hidden = !visible;
    section.classList.toggle("active", visible);
  });
  qsa("nav a").forEach((link) => link.classList.toggle("active", link.hash === `#${selected}`));
  setText("#page-eyebrow", views[selected].eyebrow);
  setText("#page-title", views[selected].title);
  const context = document.createElement("span");
  context.id = "page-context";
  context.textContent = ` ${views[selected].context}`;
  qs("#page-title").append(context);
  document.title = `${views[selected].title} ${views[selected].context} · SmartGrid SOC`;
  window.scrollTo({ top: 0, behavior: "instant" });
  if (selected === "telemetry") requestAnimationFrame(drawChart);
}

function viewFromHash() {
  showView(location.hash.slice(1) || "overview");
}

function renderMetrics() {
  const monitorEvents = state.liveStatus?.total_events || 0;
  setText("#metric-events", monitorEvents + state.attackEvents.length);
  setText("#metric-events-note", `${monitorEvents} telemetry + ${state.attackEvents.length} attack records`);
  setText("#metric-alerts", state.detections.length);
  setText("#metric-recall", state.liveStatus?.connected ? "ONLINE" : "OFFLINE");
}

function renderScenarios() {
  const scenarios = [
    ["01", "Abnormal communication", "Unapproved Kali → OT Modbus read", "attack_abnormal_communication"],
    ["02", "Unauthorized configuration", "Protected register write without ticket", "attack_unauthorized_configuration"],
    ["03", "Unusual telemetry", "Live 400 V and 999 kW process state", "attack_unusual_telemetry"],
  ];
  const detected = new Set(state.detections.map((item) => item.scenario));
  qs("#scenario-list").innerHTML = scenarios.map(([number, title, detail, scenario]) => `
    <article class="scenario"><span class="scenario-number">${number}</span><div><strong>${title}</strong><small>${detail}<br>${scenario.replaceAll("_", " ")}</small></div><span class="scenario-status">${detected.has(scenario) ? "DETECTED" : "READY"}</span></article>
  `).join("");
  const badge = qs("#scenario-badge");
  badge.textContent = detected.size ? `${detected.size} DETECTED` : "READY";
  badge.classList.toggle("danger", detected.size > 0);
}

function renderAlerts() {
  if (!state.detections.length) {
    qs("#alerts-list").innerHTML = '<article class="alert-item"><span class="severity-bar"></span><div><strong>No live detections yet</strong><p>Run the controlled live attacks to generate alerts and PCAP evidence.</p></div><div class="alert-meta"><span>READY</span><small>LIVE LAB</small></div></article>';
    return;
  }
  qs("#alerts-list").innerHTML = state.detections.map((alert) => `
    <article class="alert-item ${alert.severity}"><span class="severity-bar"></span><div><strong>${escapeHTML(alert.name)}</strong><p>${escapeHTML(alert.scenario.replaceAll("_", " "))}</p></div><div class="alert-meta"><span>${alert.severity.toUpperCase()}</span><small>${alert.rule_id}</small></div></article>
  `).join("");
}

function eventActivity(event) {
  if (event.event_type === "telemetry") return `${event.voltage_v} V · ${event.demand_kw} kW`;
  if (event.action) return event.action.replaceAll("_", " ");
  return event.event_type;
}

function renderEvents() {
  const selected = state.events.filter((event) => !state.filter || event.ground_truth === state.filter).slice().reverse();
  qs("#event-rows").innerHTML = selected.map((event) => `
    <tr><td>${event.timestamp.slice(11, 23)}</td><td class="event-id">${event.event_id}</td><td>${escapeHTML(event.src_device || event.host || event.src_ip || "—")}</td><td>${escapeHTML(eventActivity(event))}</td><td>${escapeHTML(event.scenario.replaceAll("_", " "))}</td><td><span class="class-pill ${event.ground_truth}">${event.ground_truth}</span></td></tr>
  `).join("");
}

function escapeHTML(value) {
  return String(value).replace(/[&<>'"]/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" })[character]);
}

function drawChart() {
  const canvas = qs("#telemetry-chart");
  const wrap = canvas.parentElement;
  const ratio = window.devicePixelRatio || 1;
  const width = wrap.clientWidth - 30;
  const height = wrap.clientHeight - 20;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  const context = canvas.getContext("2d");
  context.scale(ratio, ratio);
  const padding = { left: 38, right: 14, top: 12, bottom: 24 };
  const plotWidth = width - padding.left - padding.right;
  const plotHeight = height - padding.top - padding.bottom;
  context.font = "8px ui-monospace, monospace";
  context.lineWidth = 1;

  [0, .25, .5, .75, 1].forEach((portion) => {
    const y = padding.top + plotHeight * portion;
    context.strokeStyle = "rgba(148,163,184,.35)";
    context.beginPath(); context.moveTo(padding.left, y); context.lineTo(width - padding.right, y); context.stroke();
    context.fillStyle = "#64748b";
    context.fillText(String(Math.round(450 * (1 - portion))), 3, y + 3);
  });

  const points = state.telemetry;
  if (!points.length) return;
  const x = (index) => padding.left + (index / Math.max(points.length - 1, 1)) * plotWidth;
  const y = (value) => padding.top + plotHeight - (Math.min(value, 450) / 450) * plotHeight;

  function line(key, color) {
    context.strokeStyle = color;
    context.lineWidth = 1.5;
    context.beginPath();
    points.forEach((point, index) => { const px = x(index), py = y(point[key]); index ? context.lineTo(px, py) : context.moveTo(px, py); });
    context.stroke();
    points.forEach((point, index) => { if (point.ground_truth === "attack") { context.fillStyle = color; context.beginPath(); context.arc(x(index), y(point[key]), 3, 0, Math.PI * 2); context.fill(); } });
  }
  line("voltage_v", "#2563eb");
  line("demand_kw", "#ea580c");
  context.fillStyle = "#64748b";
  context.fillText("NORMAL CYCLES", padding.left, height - 4);
  context.fillStyle = "#dc2626";
  context.fillText("ATTACK", width - 48, height - 4);
}

async function loadLiveEvidence() {
  const evidence = await getJSON("/api/live/evidence");
  state.liveEvidence = evidence;
  state.attackEvents = evidence.events;
  state.detections = evidence.detections;
  state.events = [...state.attackEvents, ...state.liveEvents].sort((left, right) => left.timestamp.localeCompare(right.timestamp));
  renderMetrics();
  renderScenarios();
  renderAlerts();
  renderEvents();
}

function renderMonitorStatus() {
  const status = state.liveStatus;
  const element = qs("#monitor-status");
  const connected = status?.connected;
  element.innerHTML = `<i></i> ${connected ? "LIVE FEED CONNECTED" : "LIVE FEED UNAVAILABLE"}`;
  element.classList.toggle("offline", !connected);
}

async function loadLiveStream() {
  try {
    const stream = await getJSON("/api/live/stream?limit=120");
    state.liveStatus = stream.status;
    state.liveEvents = stream.events;
    state.events = [...state.attackEvents, ...state.liveEvents].sort((left, right) => left.timestamp.localeCompare(right.timestamp));
    state.telemetry = state.liveEvents;
    renderMetrics();
    renderMonitorStatus();
    renderEvents();
    if (stream.status.last_sample_at) setText("#last-sample", stream.status.last_sample_at.slice(11, 19) + " UTC");
    if (state.view === "telemetry") drawChart();
  } catch (error) {
    state.liveStatus = { connected: false, total_events: 0 };
    renderMonitorStatus();
  }
}

function renderLiveStatus(status) {
  const stateLabel = qs("#live-state");
  const runButton = qs("#live-run-button");
  const downloadButton = qs("#live-download-button");
  stateLabel.textContent = status.message;
  stateLabel.className = `live-state ${status.available ? "ready" : "unavailable"}`;
  runButton.disabled = !status.available;
  downloadButton.classList.toggle("disabled", !status.bundle_ready);
  downloadButton.setAttribute("aria-disabled", String(!status.bundle_ready));
}

async function loadLiveStatus() {
  try {
    renderLiveStatus(await getJSON("/api/live/status"));
  } catch (error) {
    renderLiveStatus({ available: false, bundle_ready: false, message: error.message });
  }
}

async function runLiveAttacks() {
  const button = qs("#live-run-button");
  const stateLabel = qs("#live-state");
  let secondsRemaining = 25;
  button.disabled = true;
  button.textContent = `Attack active · ${secondsRemaining}s`;
  stateLabel.textContent = "LIVE ATTACK IN PROGRESS";
  stateLabel.className = "live-state unavailable";
  const countdown = window.setInterval(() => {
    secondsRemaining -= 1;
    button.textContent = secondsRemaining > 0 ? `Attack active · ${secondsRemaining}s` : "Finalizing evidence…";
  }, 1000);
  try {
    const result = await getJSON("/api/live/run", { method: "POST" });
    await loadLiveEvidence();
    await loadLiveStream();
    await loadLiveStatus();
    toast(`Live run complete: ${result.attack_events} attacks, ${result.pcap_bytes} PCAP bytes.`);
  } catch (error) {
    toast(error.message, true);
  } finally {
    window.clearInterval(countdown);
    button.textContent = "Run live attacks";
    await loadLiveStatus();
  }
}

function exportDetections() {
  const blob = new Blob([JSON.stringify(state.detections, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url; link.download = "smart-grid-detections.json"; link.click();
  URL.revokeObjectURL(url);
}

qsa(".filter").forEach((button) => button.addEventListener("click", () => { qsa(".filter").forEach((item) => item.classList.remove("active")); button.classList.add("active"); state.filter = button.dataset.filter; renderEvents(); }));
qs("#live-run-button").addEventListener("click", runLiveAttacks);
qs("#live-download-button").addEventListener("click", (event) => {
  if (event.currentTarget.getAttribute("aria-disabled") === "true") event.preventDefault();
});
qs("#export-button").addEventListener("click", exportDetections);
window.addEventListener("hashchange", viewFromHash);
window.addEventListener("resize", () => { if (state.view === "telemetry") drawChart(); });
updateClock(); setInterval(updateClock, 1000);
viewFromHash();
loadLiveEvidence().catch((error) => toast(`Unable to load live evidence: ${error.message}`, true));
loadLiveStatus();
loadLiveStream(); setInterval(loadLiveStream, 2000);
