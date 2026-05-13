/**
 * GhostTab Charts Module
 * Manages all Chart.js visualizations with cyberpunk styling
 */

/**
 * Render / update the category donut chart
 */
export function renderCategoryChart(canvasId, categoryTotals, categoryMeta, existingChart) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return existingChart;

  // Build ordered data
  const entries = Object.entries(categoryTotals)
    .filter(([, v]) => v > 0)
    .sort(([, a], [, b]) => b - a);

  if (entries.length === 0) return existingChart;

  const labels  = entries.map(([k]) => (categoryMeta[k]?.label || k).toUpperCase());
  const data    = entries.map(([, v]) => v);
  const colors  = entries.map(([k]) => categoryMeta[k]?.color || '#555566');
  const borders = colors.map(c => c + '88');

  if (existingChart) {
    existingChart.data.labels           = labels;
    existingChart.data.datasets[0].data = data;
    existingChart.data.datasets[0].backgroundColor = borders;
    existingChart.data.datasets[0].borderColor      = colors;
    existingChart.update('none');
    return existingChart;
  }

  return new Chart(canvas, {
    type: 'doughnut',
    data: {
      labels,
      datasets: [{
        data,
        backgroundColor: borders,
        borderColor:      colors,
        borderWidth: 2,
        hoverBorderWidth: 3,
        hoverOffset: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      cutout: '68%',
      animation: { duration: 500, easing: 'easeInOutQuart' },
      plugins: {
        legend: {
          position: 'right',
          labels: {
            color: '#888899',
            font: { family: "'Courier New', monospace", size: 9 },
            boxWidth: 8,
            boxHeight: 8,
            padding: 6
          }
        },
        tooltip: {
          backgroundColor: '#0a0a0f',
          borderColor: '#333344',
          borderWidth: 1,
          titleColor: '#00ff88',
          bodyColor: '#ccccdd',
          titleFont: { family: "'Courier New', monospace", size: 11 },
          bodyFont:  { family: "'Courier New', monospace", size: 10 },
          callbacks: {
            label: (ctx) => {
              const secs = ctx.parsed;
              const mins = Math.floor(secs / 60);
              const s    = secs % 60;
              const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
              const pct   = Math.round((secs / total) * 100);
              return ` ${mins}m ${s}s  (${pct}%)`;
            }
          }
        }
      }
    }
  });
}

/**
 * Render a mini sparkline bar chart (for trend data)
 */
export function renderSparkline(canvasId, dataPoints, color = '#00ff88') {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;

  return new Chart(canvas, {
    type: 'bar',
    data: {
      labels: dataPoints.map((_, i) => i),
      datasets: [{
        data: dataPoints,
        backgroundColor: color + '44',
        borderColor: color,
        borderWidth: 1,
        borderRadius: 2
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: { legend: { display: false }, tooltip: { enabled: false } },
      scales: {
        x: { display: false },
        y: { display: false, min: 0, max: 100 }
      }
    }
  });
}
