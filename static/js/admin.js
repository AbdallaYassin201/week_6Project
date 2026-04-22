// admin.js
async function loadAdminStats() {
  const statsRes = await fetch('/api/admin/stats', { credentials: 'same-origin' });
  const stats = await statsRes.json();
  document.getElementById('total-users').textContent = stats.total_users;
  document.getElementById('total-analyses').textContent = stats.total_analyses;
  document.getElementById('model-accuracy').textContent = (stats.model_accuracy * 100).toFixed(1) + '%';
  document.getElementById('api-calls-today').textContent = stats.analyses_today;

  const chartRes = await fetch('/api/admin/chart-data', { credentials: 'same-origin' });
  const chartData = await chartRes.json();

  const distCtx = document.getElementById('sentimentChart').getContext('2d');
  new Chart(distCtx, {
    type: 'doughnut',
    data: {
      labels: ['Positive', 'Neutral', 'Negative'],
      datasets: [{
        data: [chartData.distribution.positive, chartData.distribution.neutral, chartData.distribution.negative],
        backgroundColor: ['#10b981', '#64748b', '#ef4444']
      }]
    }
  });

  const usageCtx = document.getElementById('usageChart').getContext('2d');
  new Chart(usageCtx, {
    type: 'line',
    data: {
      labels: chartData.usage.map(d => d.date),
      datasets: [{
        label: 'Analyses',
        data: chartData.usage.map(d => d.count),
        borderColor: '#6366f1'
      }]
    }
  });
}

document.getElementById('retrain-btn').addEventListener('click', async () => {
  if (!confirm('Retrain the sentiment model?')) return;
  const btn = document.getElementById('retrain-btn');
  btn.disabled = true;
  btn.textContent = 'Training...';
  await fetch('/api/admin/retrain', { method: 'POST', credentials: 'same-origin' });
  btn.disabled = false;
  btn.textContent = 'Retrain Model';
  alert('Model retraining initiated.');
});

document.addEventListener('DOMContentLoaded', loadAdminStats);