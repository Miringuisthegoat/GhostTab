// popup.js  (ES module, MV3)
// ─────────────────────────────────────────────────────────────────────────────
// Handles: live dashboard + inline daily/weekly report panel.
// The report is rendered inside the same popup window — no new tab.
// ─────────────────────────────────────────────────────────────────────────────

const API = "http://localhost:8000";

// ── DOM refs ─────────────────────────────────────────────────────────────────
const mainView      = document.getElementById("mainView");
const reportView    = document.getElementById("reportView");
const btnBack       = document.getElementById("btnBackToMain");
const btnDaily      = document.getElementById("btnDailyReport");
const btnWeekly     = document.getElementById("btnWeeklyReport");
const reportTitle   = document.getElementById("reportTitle");
const reportSubtitle= document.getElementById("reportSubtitle");
const reportLoading = document.getElementById("reportLoading");
const reportContent = document.getElementById("reportContent");

// live dashboard refs
const focusScore      = document.getElementById("focusScore");
const productivityScore = document.getElementById("productivityScore");
const distractionScore  = document.getElementById("distractionScore");
const focusBar        = document.getElementById("focusBar");
const productivityBar = document.getElementById("productivityBar");
const distractionBar  = document.getElementById("distractionBar");
const sessionTime     = document.getElementById("sessionTime");
const tabSwitches     = document.getElementById("tabSwitches");
const burnoutScore    = document.getElementById("burnoutScore");
const currentDomain   = document.getElementById("currentDomain");
const currentCategory = document.getElementById("currentCategory");
const sitesList       = document.getElementById("sitesList");
const insightText     = document.getElementById("insightText");
const lastUpdated     = document.getElementById("lastUpdated");

// ── Chart instances ───────────────────────────────────────────────────────────
let categoryChartInstance   = null;
let reportMainChartInstance = null;
let reportCatChartInstance  = null;

// ── Colours ───────────────────────────────────────────────────────────────────
const CYAN   = "#00ffcc";
const PURPLE = "#a855f7";
const AMBER  = "#f59e0b";
const RED    = "#ef4444";
const CHART_COLORS = [CYAN, PURPLE, AMBER, RED, "#3b82f6", "#10b981", "#f97316"];

// ═════════════════════════════════════════════════════════════════════════════
// NAVIGATION
// ═════════════════════════════════════════════════════════════════════════════

function showMain() {
  reportView.classList.add("gt-hidden");
  mainView.classList.remove("gt-hidden");
  // destroy report charts so canvases are fresh next open
  reportMainChartInstance?.destroy(); reportMainChartInstance = null;
  reportCatChartInstance?.destroy();  reportCatChartInstance  = null;
}

function showReport(mode) {
  mainView.classList.add("gt-hidden");
  reportView.classList.remove("gt-hidden");
  // reset
  reportContent.classList.add("gt-hidden");
  reportLoading.classList.remove("gt-hidden");
  reportView.dataset.mode = mode;

  if (mode === "daily") {
    reportTitle.textContent   = "DAILY REPORT";
    reportSubtitle.textContent = new Date().toLocaleDateString("en-GB", { weekday:"long", day:"numeric", month:"long" }).toUpperCase();
    document.getElementById("reportChartLabel").textContent = "▸ FOCUS BY HOUR";
    loadDailyReport();
  } else {
    reportTitle.textContent   = "WEEKLY REPORT";
    reportSubtitle.textContent = "LAST 7 DAYS";
    document.getElementById("reportChartLabel").textContent = "▸ SCORE BY DAY";
    loadWeeklyReport();
  }
}

btnBack.addEventListener("click", showMain);
btnDaily.addEventListener("click", () => showReport("daily"));
btnWeekly.addEventListener("click", () => showReport("weekly"));

// ═════════════════════════════════════════════════════════════════════════════
// DAILY REPORT
// ═════════════════════════════════════════════════════════════════════════════

async function loadDailyReport() {
  const today = new Date().toISOString().slice(0, 10);
  try {
    const [statsRes, insightRes] = await Promise.all([
      fetch(`${API}/reports/daily?date=${today}`),
      fetch(`${API}/reports/generate-insight`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: "daily", date: today }),
      }),
    ]);

    const stats   = statsRes.ok   ? await statsRes.json()   : null;
    const insight = insightRes.ok ? await insightRes.json() : null;

    renderDailyReport(stats, insight);
  } catch (err) {
    renderDailyReport(null, null);
  }
}

function renderDailyReport(stats, insight) {
  // Scores strip
  const scores = stats?.scores ?? { focus: 0, productivity: 0, distraction: 0 };
  renderReportScores(scores);

  // Burnout
  renderBurnout(stats?.burnout_risk ?? 0);

  // Focus-by-hour bar chart
  const hourLabels = stats?.focus_hours?.map(h => `${h.hour}:00`) ?? [];
  const hourValues = stats?.focus_hours?.map(h => h.focus_score) ?? [];
  renderBarChart("reportMainChart", hourLabels, hourValues, "FOCUS SCORE", CYAN);

  // Category pie
  const catLabels = Object.keys(stats?.categories ?? {});
  const catValues = Object.values(stats?.categories ?? {});
  renderPieChart("reportCategoryChart", catLabels, catValues);

  // Domains
  renderDomainList("reportDomainList", stats?.top_domains ?? []);

  // AI narrative
  document.getElementById("reportNarrative").textContent =
    insight?.narrative ?? "Groq insight unavailable — check your API key.";

  // Single recommendation
  const recList = document.getElementById("reportRecList");
  recList.innerHTML = "";
  const rec = insight?.recommendation;
  if (rec) {
    recList.innerHTML = `<div class="gt-rec-item"><span class="gt-rec-num">→</span><span>${escHtml(rec)}</span></div>`;
  }

  finishLoading();
}

// ═════════════════════════════════════════════════════════════════════════════
// WEEKLY REPORT
// ═════════════════════════════════════════════════════════════════════════════

async function loadWeeklyReport() {
  const start = weekStartDate();
  try {
    const [statsRes, insightRes] = await Promise.all([
      fetch(`${API}/reports/weekly?start=${start}`),
      fetch(`${API}/reports/generate-insight`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: "weekly", start }),
      }),
    ]);

    const stats   = statsRes.ok   ? await statsRes.json()   : null;
    const insight = insightRes.ok ? await insightRes.json() : null;

    renderWeeklyReport(stats, insight);
  } catch (err) {
    renderWeeklyReport(null, null);
  }
}

function renderWeeklyReport(stats, insight) {
  // Avg scores across week
  const scores = stats?.avg_scores ?? { focus: 0, productivity: 0, distraction: 0 };
  renderReportScores(scores);

  // Burnout
  renderBurnout(stats?.avg_burnout ?? 0);

  // Day-by-day bar chart (multi-series: focus + productivity)
  const days = stats?.daily_breakdown ?? [];
  const labels = days.map(d => shortDay(d.date));
  const focusData = days.map(d => d.focus ?? 0);
  const prodData  = days.map(d => d.productivity ?? 0);
  renderMultiBarChart("reportMainChart", labels, focusData, prodData);

  // Category pie (weekly totals)
  const catLabels = Object.keys(stats?.categories ?? {});
  const catValues = Object.values(stats?.categories ?? {});
  renderPieChart("reportCategoryChart", catLabels, catValues);

  // Domains
  renderDomainList("reportDomainList", stats?.top_domains ?? []);

  // AI narrative
  document.getElementById("reportNarrative").textContent =
    insight?.narrative ?? "Groq insight unavailable — check your API key.";

  // 3 recommendations
  const recList = document.getElementById("reportRecList");
  recList.innerHTML = "";
  const recs = insight?.recommendations ?? [];
  if (recs.length) {
    recs.forEach((r, i) => {
      recList.innerHTML += `<div class="gt-rec-item"><span class="gt-rec-num">${i + 1}.</span><span>${escHtml(r)}</span></div>`;
    });
  } else {
    recList.innerHTML = `<div class="gt-rec-item"><span>No recommendations generated.</span></div>`;
  }

  finishLoading();
}

// ═════════════════════════════════════════════════════════════════════════════
// SHARED RENDER HELPERS
// ═════════════════════════════════════════════════════════════════════════════

function finishLoading() {
  reportLoading.classList.add("gt-hidden");
  reportContent.classList.remove("gt-hidden");
}

function renderReportScores({ focus, productivity, distraction }) {
  document.getElementById("reportScores").innerHTML = `
    <div class="gt-score-card" data-type="focus">
      <div class="gt-score-label">FOCUS</div>
      <div class="gt-score-value">${focus}</div>
      <div class="gt-score-bar"><div class="gt-score-fill" style="width:${focus}%"></div></div>
    </div>
    <div class="gt-score-card" data-type="productivity">
      <div class="gt-score-label">PRODUCTIVITY</div>
      <div class="gt-score-value">${productivity}</div>
      <div class="gt-score-bar"><div class="gt-score-fill" style="width:${productivity}%"></div></div>
    </div>
    <div class="gt-score-card" data-type="distraction">
      <div class="gt-score-label">DISTRACTION</div>
      <div class="gt-score-value">${distraction}</div>
      <div class="gt-score-bar"><div class="gt-score-fill" style="width:${distraction}%"></div></div>
    </div>`;
}

function renderBurnout(score) {
  const level = score < 34 ? "low" : score < 67 ? "medium" : "high";
  const label = level.toUpperCase();
  const icon  = level === "low" ? "🟢" : level === "medium" ? "🟡" : "🔴";
  document.getElementById("reportBurnout").innerHTML = `
    <div class="gt-burnout-badge ${level}">
      ${icon}
      <div>
        <div style="font-size:9px;letter-spacing:.1em;opacity:.7">BURNOUT RISK</div>
        <div><span class="gt-burnout-score-big">${score}</span> — ${label}</div>
      </div>
    </div>`;
}

function renderBarChart(canvasId, labels, data, label, color) {
  const ctx = document.getElementById(canvasId).getContext("2d");
  reportMainChartInstance?.destroy();
  reportMainChartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [{ label, data, backgroundColor: color + "99", borderColor: color, borderWidth: 1 }],
    },
    options: chartOptions(),
  });
}

function renderMultiBarChart(canvasId, labels, focusData, prodData) {
  const ctx = document.getElementById(canvasId).getContext("2d");
  reportMainChartInstance?.destroy();
  reportMainChartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        { label: "FOCUS",       data: focusData, backgroundColor: CYAN   + "99", borderColor: CYAN,   borderWidth: 1 },
        { label: "PRODUCTIVITY",data: prodData,  backgroundColor: PURPLE + "99", borderColor: PURPLE, borderWidth: 1 },
      ],
    },
    options: chartOptions(),
  });
}

function renderPieChart(canvasId, labels, data) {
  const ctx = document.getElementById(canvasId).getContext("2d");
  reportCatChartInstance?.destroy();
  reportCatChartInstance = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels,
      datasets: [{
        data,
        backgroundColor: CHART_COLORS.map(c => c + "cc"),
        borderColor: "#0a0a0f",
        borderWidth: 2,
      }],
    },
    options: {
      ...chartOptions(),
      cutout: "60%",
      plugins: {
        legend: {
          display: true,
          position: "bottom",
          labels: { color: "#888", font: { family: "Courier New", size: 9 }, padding: 8 },
        },
      },
    },
  });
}

function renderDomainList(containerId, domains) {
  const el = document.getElementById(containerId);
  if (!domains.length) {
    el.innerHTML = `<div class="gt-placeholder">No domain data available.</div>`;
    return;
  }
  const max = domains[0]?.time_seconds ?? 1;
  el.innerHTML = domains.slice(0, 5).map(d => {
    const pct = Math.round((d.time_seconds / max) * 100);
    const mins = Math.round(d.time_seconds / 60);
    return `
      <div class="gt-site-row">
        <div class="gt-site-info">
          <span class="gt-site-domain">${escHtml(d.domain)}</span>
          <span class="gt-site-time">${mins}m</span>
        </div>
        <div class="gt-score-bar" style="height:3px;margin-top:4px">
          <div class="gt-score-fill" style="width:${pct}%"></div>
        </div>
      </div>`;
  }).join("");
}

function chartOptions() {
  return {
    responsive: true,
    maintainAspectRatio: true,
    plugins: { legend: { display: false } },
    scales: {
      x: { ticks: { color: "#555", font: { family: "Courier New", size: 9 } }, grid: { color: "#ffffff08" } },
      y: { ticks: { color: "#555", font: { family: "Courier New", size: 9 } }, grid: { color: "#ffffff08" }, min: 0, max: 100 },
    },
  };
}

// ═════════════════════════════════════════════════════════════════════════════
// LIVE DASHBOARD  (existing logic — fill in from your existing popup.js)
// ═════════════════════════════════════════════════════════════════════════════

async function refreshDashboard() {
  let data;
  try {
    const res = await fetch(`${API}/api/analytics/current`);
    if (!res.ok) throw new Error("backend offline");
    data = await res.json();
  } catch {
    document.getElementById("statusDot").style.background = RED;
    document.getElementById("statusText").textContent = "OFFLINE";
    return;
  }

  // We got data back — mark LIVE now, before any rendering,
  // so a chart bug can't make a working backend look offline.
  document.getElementById("statusDot").style.background = CYAN;
  document.getElementById("statusText").textContent = "LIVE";

  setScore("focusScore",       "focusBar",       data.focus_score       ?? 0);
  setScore("productivityScore","productivityBar", data.productivity_score ?? 0);
  setScore("distractionScore", "distractionBar",  data.distraction_score  ?? 0);

  burnoutScore.textContent    = data.burnout_risk ?? "–";
  sessionTime.textContent     = formatMins(data.session_minutes ?? 0);
  tabSwitches.textContent     = data.tab_switches ?? 0;
  currentDomain.textContent   = data.current_domain   ?? "–";
  currentCategory.textContent = data.current_category ?? "–";
  lastUpdated.textContent     = new Date().toLocaleTimeString();

  renderTopSites(data.top_domains ?? []);

  try {
    renderCategoryChart(data.categories ?? {});
  } catch (err) {
    console.error("Category chart failed to render:", err);
  }

  if (data.insight) insightText.textContent = data.insight;
}

function setScore(valueId, barId, val) {
  document.getElementById(valueId).textContent = Math.round(val);
  document.getElementById(barId).style.width   = `${val}%`;
}

function renderTopSites(domains) {
  if (!domains.length) {
    sitesList.innerHTML = `<div class="gt-placeholder">No data yet. Start browsing.</div>`;
    return;
  }
  const max = domains[0]?.time_seconds ?? 1;
  sitesList.innerHTML = domains.slice(0, 5).map(d => {
    const pct  = Math.round((d.time_seconds / max) * 100);
    const mins = Math.round(d.time_seconds / 60);
    return `
      <div class="gt-site-row">
        <div class="gt-site-info">
          <span class="gt-site-domain">${escHtml(d.domain)}</span>
          <span class="gt-site-time">${mins}m</span>
        </div>
        <div class="gt-score-bar" style="height:3px;margin-top:4px">
          <div class="gt-score-fill" style="width:${pct}%"></div>
        </div>
      </div>`;
  }).join("");
}

function renderCategoryChart(cats) {
  const labels = Object.keys(cats);
  const data   = Object.values(cats);
  const ctx    = document.getElementById("categoryChart").getContext("2d");
  categoryChartInstance?.destroy();
  categoryChartInstance = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels,
      datasets: [{
        data,
        backgroundColor: CHART_COLORS.map(c => c + "cc"),
        borderColor: "#0a0a0f",
        borderWidth: 2,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      cutout: "60%",
      plugins: {
        legend: {
          display: true,
          position: "bottom",
          labels: {
            color: "#888",
            font: { family: "Courier New", size: 9 },
            padding: 8,
            boxWidth: 10,
          },
        },
      },
    },
  });
}

document.getElementById("resetBtn")?.addEventListener("click", async () => {
  await fetch(`${API}/api/analytics/reset`, { method: "POST" }).catch(() => {});
  refreshDashboard();
});

// ═════════════════════════════════════════════════════════════════════════════
// UTILS
// ═════════════════════════════════════════════════════════════════════════════

function formatMins(m) {
  if (m < 60) return `${m}m`;
  return `${Math.floor(m / 60)}h ${m % 60}m`;
}

function weekStartDate() {
  const d = new Date();
  d.setDate(d.getDate() - 6);
  return d.toISOString().slice(0, 10);
}

function shortDay(dateStr) {
  return new Date(dateStr).toLocaleDateString("en-GB", { weekday: "short" }).toUpperCase();
}

function escHtml(str) {
  return String(str).replace(/[&<>"']/g, c => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }[c]));
}

// ── Boot ──────────────────────────────────────────────────────────────────────
refreshDashboard();
setInterval(refreshDashboard, 10_000);