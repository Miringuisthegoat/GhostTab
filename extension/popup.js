/**
 * GhostTab Popup Controller
 * Fetches live stats from background worker, renders dashboard, updates charts
 */

import { renderCategoryChart } from './charts.js';

// ─── DOM References ──────────────────────────────────────────────────────────
const $ = id => document.getElementById(id);

const els = {
  focusScore:       $('focusScore'),
  productivityScore:$('productivityScore'),
  distractionScore: $('distractionScore'),
  focusBar:         $('focusBar'),
  productivityBar:  $('productivityBar'),
  distractionBar:   $('distractionBar'),
  sessionTime:      $('sessionTime'),
  tabSwitches:      $('tabSwitches'),
  burnoutScore:     $('burnoutScore'),
  burnoutChip:      $('burnoutChip'),
  currentDomain:    $('currentDomain'),
  currentCategory:  $('currentCategory'),
  sitesList:        $('sitesList'),
  insightText:      $('insightText'),
  lastUpdated:      $('lastUpdated'),
  statusDot:        $('statusDot'),
  statusText:       $('statusText'),
  resetBtn:         $('resetBtn'),
};

// ─── Category Config ─────────────────────────────────────────────────────────
const CATEGORY_META = {
  productive:    { label: 'Productive',    color: '#00ff88', icon: '⚡' },
  educational:   { label: 'Educational',   color: '#00d4ff', icon: '📚' },
  social_media:  { label: 'Social Media',  color: '#ff6b35', icon: '📱' },
  entertainment: { label: 'Entertainment', color: '#ff3366', icon: '🎮' },
  distracting:   { label: 'Distracting',   color: '#ffcc00', icon: '⚠️' },
  news:          { label: 'News',          color: '#aa88ff', icon: '📰' },
  uncategorized: { label: 'Other',         color: '#555566', icon: '○' }
};

// ─── AI Insight Engine ───────────────────────────────────────────────────────
function generateInsight(scores, topDomains, activityLog) {
  const { focusScore, productivityScore, distractionScore, burnoutProbability, tabSwitchCount, sessionDurationMin } = scores;

  const hour = new Date().getHours();
  const insights = [];

  // Focus analysis
  if (focusScore >= 80) {
    insights.push("Your focus is exceptionally high right now. This is your peak cognitive window — protect it.");
  } else if (focusScore < 40) {
    insights.push("Focus levels are critically low. Consider a 10-minute screen break to reset cognitive load.");
  }

  // Tab switching behavior
  const switchRate = tabSwitchCount / Math.max(sessionDurationMin, 1);
  if (switchRate > 5) {
    insights.push("Rapid tab switching detected — averaging " + switchRate.toFixed(1) + " switches/min. This pattern is associated with decision fatigue.");
  } else if (switchRate < 1 && tabSwitchCount > 5) {
    insights.push("Low tab-switching rate signals deep work engagement. You're in flow state.");
  }

  // Time of day analysis
  if (hour >= 22 || hour <= 4) {
    insights.push("Late-night browsing detected. Cognitive performance degrades significantly past midnight.");
  } else if (hour >= 8 && hour <= 11) {
    insights.push("Morning sessions typically yield 23% higher productivity. Make the most of this window.");
  } else if (hour >= 14 && hour <= 16) {
    insights.push("Post-lunch cognitive dip detected. This is peak distraction risk period.");
  }

  // Distraction patterns
  const topDomainCategories = topDomains.map(d => d.category);
  const socialCount = topDomainCategories.filter(c => c === 'social_media').length;
  if (socialCount >= 2) {
    insights.push("Multiple social media platforms in your top sites. Social fragmentation is reducing your cognitive bandwidth.");
  }

  // Burnout signals
  if (burnoutProbability >= 70) {
    insights.push("🔴 HIGH BURNOUT RISK. Session exceeds healthy cognitive limits. Schedule recovery time.");
  } else if (burnoutProbability >= 40) {
    insights.push("Moderate burnout signals. Consider a structured break within the next 30 minutes.");
  }

  // Productivity patterns
  if (productivityScore >= 75) {
    insights.push("Exceptional productivity session. Your focus-to-distraction ratio is in the top percentile.");
  } else if (productivityScore < 30) {
    insights.push("Low productivity ratio detected. Identify and block your top 3 distraction domains.");
  }

  // Default
  if (insights.length === 0) {
    insights.push("Behavioral patterns nominal. GhostTab is monitoring your session in real time.");
  }

  return insights[Math.floor(Math.random() * Math.min(insights.length, 3))];
}

// ─── Formatting Helpers ──────────────────────────────────────────────────────
function formatDuration(seconds) {
  if (seconds < 60) return `${seconds}s`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m`;
  return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
}

function scoreClass(value) {
  if (value >= 70) return 'high';
  if (value >= 40) return 'mid';
  return 'low';
}

// ─── Counter Animations ──────────────────────────────────────────────────────
function animateValue(el, target, duration = 600) {
  const start = parseInt(el.textContent) || 0;
  const startTime = performance.now();

  function update(now) {
    const elapsed = now - startTime;
    const progress = Math.min(elapsed / duration, 1);
    const eased = 1 - Math.pow(1 - progress, 3);
    el.textContent = Math.round(start + (target - start) * eased);
    if (progress < 1) requestAnimationFrame(update);
  }

  requestAnimationFrame(update);
}

// ─── Render Functions ─────────────────────────────────────────────────────────

function renderScores(scores) {
  const { focusScore, productivityScore, distractionScore, burnoutProbability,
          sessionDurationMin, tabSwitchCount } = scores;

  // Animated score values
  animateValue(els.focusScore, focusScore);
  animateValue(els.productivityScore, productivityScore);
  animateValue(els.distractionScore, distractionScore);

  // Score bars
  els.focusBar.style.width        = `${focusScore}%`;
  els.productivityBar.style.width = `${productivityScore}%`;
  els.distractionBar.style.width  = `${distractionScore}%`;

  // Color classes
  els.focusBar.className        = `gt-score-fill ${scoreClass(focusScore)}`;
  els.productivityBar.className = `gt-score-fill ${scoreClass(productivityScore)}`;
  els.distractionBar.className  = `gt-score-fill ${scoreClass(100 - distractionScore)}`;

  // Session meta
  els.sessionTime.textContent = formatDuration(sessionDurationMin * 60);
  els.tabSwitches.textContent = tabSwitchCount;

  // Burnout
  animateValue(els.burnoutScore, burnoutProbability);
  els.burnoutChip.className = `gt-meta-chip ${burnoutProbability >= 60 ? 'danger' : burnoutProbability >= 35 ? 'warn' : ''}`;
}

function renderCurrentSite(currentSession) {
  if (currentSession) {
    const meta = CATEGORY_META[currentSession.category] || CATEGORY_META.uncategorized;
    els.currentDomain.textContent   = currentSession.domain;
    els.currentCategory.textContent = `${meta.icon} ${meta.label.toUpperCase()}`;
    els.currentCategory.style.color = meta.color;
  } else {
    els.currentDomain.textContent   = 'No active tab';
    els.currentCategory.textContent = '–';
  }
}

function renderTopSites(topDomains) {
  if (!topDomains || topDomains.length === 0) {
    els.sitesList.innerHTML = '<div class="gt-placeholder">No data yet. Start browsing.</div>';
    return;
  }

  const maxDuration = Math.max(...topDomains.map(d => d.duration), 1);

  els.sitesList.innerHTML = topDomains.slice(0, 7).map(site => {
    const meta = CATEGORY_META[site.category] || CATEGORY_META.uncategorized;
    const barWidth = Math.round((site.duration / maxDuration) * 100);

    return `
      <div class="gt-site-row">
        <div class="gt-site-info">
          <span class="gt-site-icon">${meta.icon}</span>
          <span class="gt-site-domain">${site.domain}</span>
          <span class="gt-site-visits">${site.visits}×</span>
        </div>
        <div class="gt-site-bar-wrap">
          <div class="gt-site-bar" style="width:${barWidth}%; background:${meta.color}"></div>
          <span class="gt-site-time">${formatDuration(site.duration)}</span>
        </div>
      </div>
    `;
  }).join('');
}

function renderLastUpdated() {
  const now = new Date();
  els.lastUpdated.textContent = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

// ─── Main Data Load ──────────────────────────────────────────────────────────
let categoryChart = null;

async function loadStats() {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage({ type: 'GET_STATS' }, (response) => {
      if (chrome.runtime.lastError || !response) {
        // Fallback to storage cache
        chrome.storage.local.get(['latestScores', 'topDomains'], (data) => {
          resolve({ scores: data.latestScores, topDomains: data.topDomains, fromCache: true });
        });
        return;
      }
      resolve(response);
    });
  });
}

async function refresh() {
  const data = await loadStats();
  if (!data || !data.scores) return;

  const { scores, topDomains = [], currentSession, activityLog = [] } = data;

  // Update status
  if (data.fromCache) {
    els.statusDot.classList.add('offline');
    els.statusText.textContent = 'CACHED';
  } else {
    els.statusDot.classList.remove('offline');
    els.statusText.textContent = 'LIVE';
  }

  renderScores(scores);
  renderCurrentSite(currentSession);
  renderTopSites(topDomains);
  renderLastUpdated();

  // Category chart
  const categoryData = scores.categoryTotals || {};
  if (Object.keys(categoryData).length > 0) {
    categoryChart = renderCategoryChart('categoryChart', categoryData, CATEGORY_META, categoryChart);
  }

  // AI insight (refresh every ~10 seconds)
  if (!window._lastInsightTime || Date.now() - window._lastInsightTime > 10000) {
    els.insightText.classList.add('fade-in');
    els.insightText.textContent = generateInsight(scores, topDomains, activityLog);
    window._lastInsightTime = Date.now();
    setTimeout(() => els.insightText.classList.remove('fade-in'), 600);
  }
}

// ─── Event Listeners ─────────────────────────────────────────────────────────
els.resetBtn.addEventListener('click', async () => {
  els.resetBtn.classList.add('spinning');
  await new Promise(resolve => {
    chrome.runtime.sendMessage({ type: 'RESET_SESSION' }, resolve);
  });
  setTimeout(() => {
    els.resetBtn.classList.remove('spinning');
    refresh();
  }, 500);
});

// ─── Boot ─────────────────────────────────────────────────────────────────────
refresh();
setInterval(refresh, 3000); // Refresh every 3s while popup is open
