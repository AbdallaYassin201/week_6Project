// profile.js
async function loadProfileStats() {
  const response = await fetch('/api/analytics');
  const data = await response.json();

  document.getElementById('total-analyses').textContent = data.total_analyses;
  document.getElementById('avg-confidence').textContent = (data.average_confidence * 100).toFixed(1) + '%';
// For /api/analytics
const response = await fetch('/api/analytics', { credentials: 'same-origin' });

// For /api/history?limit=5
const res = await fetch('/api/history?limit=5', { credentials: 'same-origin' });
  const dist = data.sentiment_distribution;
  const maxSentiment = Object.keys(dist).reduce((a, b) => dist[a] > dist[b] ? a : b);
  document.getElementById('common-sentiment').textContent = maxSentiment;

  loadRecentActivity();
}

async function loadRecentActivity() {
  const res = await fetch('/api/history?limit=5');
  const data = await res.json();
  const list = document.getElementById('activity-list');
  list.innerHTML = data.analyses.map(a => `
    <li>
      <span class="activity-time">${new Date(a.analysis_timestamp).toLocaleString()}</span>
      <span>“${escapeHtml(a.input_text.substring(0, 40))}…”</span>
      <span class="sentiment-badge sentiment-${a.sentiment_label}">${a.sentiment_label}</span>
    </li>
  `).join('');
}
function escapeHtml(text) { return text.replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
document.addEventListener('DOMContentLoaded', loadProfileStats);