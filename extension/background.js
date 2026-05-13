/**
 * GhostTab Background Service Worker
 * Core intelligence engine — tracks tab activity, measures time, detects patterns
 */

// ─── Constants ────────────────────────────────────────────────────────────────
const BACKEND_URL = 'http://localhost:8000';
const SYNC_INTERVAL_SECONDS = 30;
const IDLE_THRESHOLD_SECONDS = 60;

// ─── State ────────────────────────────────────────────────────────────────────
let activeTabId = null;
let activeTabUrl = null;
let sessionStart = Date.now();
let tabSwitchCount = 0;
let lastSyncTime = Date.now();

/**
 * In-memory activity log. Each entry represents a focused session on a URL.
 * { url, domain, startTime, endTime, duration, category }
 */
let activityLog = [];

/** Currently tracked session — gets committed when user leaves the tab */
let currentSession = null;

// ─── Website Categorizer ──────────────────────────────────────────────────────
const CATEGORY_MAP = {
  productive: [
    'github.com', 'gitlab.com', 'stackoverflow.com', 'docs.google.com',
    'notion.so', 'linear.app', 'figma.com', 'vercel.com', 'netlify.com',
    'aws.amazon.com', 'console.cloud.google.com', 'azure.microsoft.com',
    'trello.com', 'asana.com', 'jira.atlassian.com', 'clickup.com',
    'obsidian.md', 'roamresearch.com', 'airtable.com', 'monday.com'
  ],
  educational: [
    'coursera.org', 'udemy.com', 'khanacademy.org', 'edx.org', 'mit.edu',
    'wikipedia.org', 'britannica.com', 'medium.com', 'dev.to', 'css-tricks.com',
    'smashingmagazine.com', 'hackernoon.com', 'arxiv.org', 'scholar.google.com',
    'freecodecamp.org', 'w3schools.com', 'mdn.mozilla.org', 'javascript.info'
  ],
  social_media: [
    'twitter.com', 'x.com', 'facebook.com', 'instagram.com', 'linkedin.com',
    'reddit.com', 'tiktok.com', 'snapchat.com', 'pinterest.com', 'tumblr.com',
    'discord.com', 'slack.com', 'telegram.org', 'whatsapp.com'
  ],
  entertainment: [
    'youtube.com', 'netflix.com', 'twitch.tv', 'hulu.com', 'disneyplus.com',
    'primevideo.com', 'spotify.com', 'soundcloud.com', 'crunchyroll.com',
    'hbomax.com', 'peacocktv.com', 'vimeo.com', 'dailymotion.com'
  ],
  distracting: [
    'buzzfeed.com', 'boredpanda.com', '9gag.com', 'thechive.com', 'imgur.com',
    'tumblr.com', 'quora.com', 'cheezburger.com', 'ebaumsworld.com'
  ],
  news: [
    'bbc.com', 'cnn.com', 'nytimes.com', 'theguardian.com', 'reuters.com',
    'ap.org', 'bloomberg.com', 'wsj.com', 'techcrunch.com', 'theverge.com',
    'wired.com', 'ars technica.com', 'engadget.com', 'hacker news.ycombinator.com'
  ]
};

/**
 * Categorize a domain using keyword matching + heuristics
 */
function categorizeDomain(domain) {
  const clean = domain.replace(/^www\./, '').toLowerCase();

  for (const [category, domains] of Object.entries(CATEGORY_MAP)) {
    if (domains.some(d => clean.includes(d) || d.includes(clean))) {
      return category;
    }
  }

  // Heuristic fallbacks
  if (clean.includes('mail') || clean.includes('email')) return 'productive';
  if (clean.includes('bank') || clean.includes('finance')) return 'productive';
  if (clean.includes('game') || clean.includes('play')) return 'entertainment';
  if (clean.includes('shop') || clean.includes('store') || clean.includes('amazon')) return 'distracting';
  if (clean.includes('news') || clean.includes('blog')) return 'news';

  return 'uncategorized';
}

/**
 * Extract clean domain from a URL
 */
function extractDomain(url) {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

// ─── Session Management ───────────────────────────────────────────────────────

/**
 * Commit the current in-progress session to activity log
 */
function commitCurrentSession() {
  if (!currentSession) return;

  const endTime = Date.now();
  const duration = Math.round((endTime - currentSession.startTime) / 1000);

  // Filter out extremely short visits (< 2 seconds = accidental click)
  if (duration >= 2) {
    activityLog.push({
      ...currentSession,
      endTime,
      duration
    });
  }

  currentSession = null;
}

/**
 * Start tracking a new session for the given tab
 */
function startNewSession(tabId, url) {
  commitCurrentSession();

  if (!url || url.startsWith('chrome://') || url.startsWith('chrome-extension://')) {
    return;
  }

  const domain = extractDomain(url);
  const category = categorizeDomain(domain);

  currentSession = {
    tabId,
    url,
    domain,
    category,
    startTime: Date.now()
  };

  activeTabId = tabId;
  activeTabUrl = url;
}

// ─── Scoring Engine ───────────────────────────────────────────────────────────

/**
 * Compute live intelligence scores from activity log
 */
function computeScores() {
  const now = Date.now();
  const sessionDurationMin = (now - sessionStart) / 60000;

  // Aggregate time per category
  const categoryTotals = {};
  let totalTracked = 0;

  for (const entry of activityLog) {
    if (!categoryTotals[entry.category]) categoryTotals[entry.category] = 0;
    categoryTotals[entry.category] += entry.duration;
    totalTracked += entry.duration;
  }

  // Include current in-progress session
  if (currentSession) {
    const liveSeconds = Math.round((now - currentSession.startTime) / 1000);
    const cat = currentSession.category;
    if (!categoryTotals[cat]) categoryTotals[cat] = 0;
    categoryTotals[cat] += liveSeconds;
    totalTracked += liveSeconds;
  }

  const productiveSeconds = (categoryTotals['productive'] || 0) + (categoryTotals['educational'] || 0);
  const distractingSeconds = (categoryTotals['social_media'] || 0) + (categoryTotals['entertainment'] || 0) + (categoryTotals['distracting'] || 0);

  // Tab-switch penalty (rapid switching = distraction signal)
  const switchRate = tabSwitchCount / Math.max(sessionDurationMin, 1);
  const switchPenalty = Math.min(switchRate * 2, 20);

  // Compute scores 0-100
  const productivityScore = totalTracked > 0
    ? Math.max(0, Math.min(100, Math.round((productiveSeconds / totalTracked) * 100 - switchPenalty)))
    : 50;

  const distractionScore = totalTracked > 0
    ? Math.min(100, Math.round((distractingSeconds / totalTracked) * 100 + switchPenalty))
    : 0;

  const focusScore = Math.max(0, Math.min(100, Math.round(
    100 - (switchRate * 3) - (distractionScore * 0.3)
  )));

  // Late-night detection (burnout signal)
  const hour = new Date().getHours();
  const isLateNight = hour >= 22 || hour <= 5;
  const burnoutProbability = Math.min(100, Math.round(
    (sessionDurationMin / 60) * 15 + (isLateNight ? 25 : 0) + (switchRate * 5)
  ));

  return {
    productivityScore,
    distractionScore,
    focusScore,
    burnoutProbability,
    tabSwitchCount,
    totalTrackedSeconds: totalTracked,
    categoryTotals,
    sessionDurationMin: Math.round(sessionDurationMin)
  };
}

/**
 * Compute top visited domains in current session
 */
function getTopDomains() {
  const domainMap = {};

  for (const entry of activityLog) {
    if (!domainMap[entry.domain]) {
      domainMap[entry.domain] = { domain: entry.domain, duration: 0, visits: 0, category: entry.category };
    }
    domainMap[entry.domain].duration += entry.duration;
    domainMap[entry.domain].visits += 1;
  }

  return Object.values(domainMap)
    .sort((a, b) => b.duration - a.duration)
    .slice(0, 10);
}

// ─── Chrome Event Listeners ───────────────────────────────────────────────────

/** Tab activated — user switched to a different tab */
chrome.tabs.onActivated.addListener(async ({ tabId }) => {
  tabSwitchCount++;

  try {
    const tab = await chrome.tabs.get(tabId);
    if (tab.url) {
      startNewSession(tabId, tab.url);
    }
  } catch (err) {
    console.warn('[GhostTab] Could not get tab info:', err);
  }
});

/** Tab updated — navigation happened inside the current tab */
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === 'complete' && tab.url && tabId === activeTabId) {
    startNewSession(tabId, tab.url);
  }
});

/** Window focus changed */
chrome.windows.onFocusChanged.addListener((windowId) => {
  if (windowId === chrome.windows.WINDOW_ID_NONE) {
    // Browser lost focus — pause tracking
    commitCurrentSession();
  }
});

/** Tab closed */
chrome.tabs.onRemoved.addListener((tabId) => {
  if (tabId === activeTabId) {
    commitCurrentSession();
    activeTabId = null;
    activeTabUrl = null;
  }
});

// ─── Alarm: Periodic Backend Sync ────────────────────────────────────────────

chrome.alarms.create('ghosttab-sync', { periodInMinutes: 0.5 });

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name !== 'ghosttab-sync') return;

  const scores = computeScores();
  const topDomains = getTopDomains();

  const payload = {
    timestamp: Date.now(),
    scores,
    topDomains,
    activityLog: activityLog.slice(-50), // Last 50 entries
    sessionStart
  };

  try {
    await fetch(`${BACKEND_URL}/api/sync`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
  } catch {
    // Backend offline — store locally for later sync
    chrome.storage.local.set({ pendingSync: payload });
  }

  // Also cache latest scores for popup to read instantly
  chrome.storage.local.set({
    latestScores: scores,
    topDomains,
    activityLogSnapshot: activityLog.slice(-100),
    lastUpdated: Date.now()
  });
});

// ─── Message Handler (Popup Communication) ───────────────────────────────────

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message.type === 'GET_STATS') {
    const scores = computeScores();
    const topDomains = getTopDomains();

    sendResponse({
      scores,
      topDomains,
      activityLog: activityLog.slice(-50),
      currentSession,
      sessionStart,
      tabSwitchCount
    });
  }

  if (message.type === 'RESET_SESSION') {
    commitCurrentSession();
    activityLog = [];
    tabSwitchCount = 0;
    sessionStart = Date.now();
    currentSession = null;
    sendResponse({ success: true });
  }

  // Required for async response
  return true;
});

// ─── Startup ──────────────────────────────────────────────────────────────────

(async () => {
  // Resume tracking on the currently active tab
  try {
    const [activeTab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (activeTab?.url) {
      startNewSession(activeTab.id, activeTab.url);
    }
  } catch (err) {
    console.warn('[GhostTab] Startup error:', err);
  }

  console.log('[GhostTab] 👻 Intelligence engine initialized');
})();
