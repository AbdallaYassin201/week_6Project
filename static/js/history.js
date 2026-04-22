// history.js
let currentPage = 1;
const limit = 10;

async function loadHistory(filters = {}) {
  const tbody = document.getElementById('history-tbody');
  const pagination = document.getElementById('pagination');
  tbody.innerHTML = '<tr><td colspan="5">Loading...</td></tr>';

  const params = new URLSearchParams({
    page: currentPage,
    limit,
    ...filters
  });
  const response = await fetch(`/api/history?${params}`, {
    credentials: 'same-origin'
});
  const data = await response.json();

  renderTable(data.analyses);
  renderPagination(data);
}

function renderTable(analyses) {
  const tbody = document.getElementById('history-tbody');
  if (analyses.length === 0) {
    tbody.innerHTML = '<tr><td colspan="5">No analyses found.</td></tr>';
    return;
  }
  tbody.innerHTML = analyses.map(a => `
    <tr>
      <td>${new Date(a.analysis_timestamp).toLocaleString()}</td>
      <td>${escapeHtml(a.input_text.substring(0, 50))}${a.input_text.length > 50 ? '…' : ''}</td>
      <td><span class="sentiment-badge sentiment-${a.sentiment_label}">${a.sentiment_label}</span></td>
      <td>${(a.confidence_score * 100).toFixed(1)}%</td>
      <td>
        <button class="btn-outline small" onclick="viewDetails(${a.id})">View</button>
        <button class="btn-outline small" onclick="deleteAnalysis(${a.id})">Del</button>
      </td>
    </tr>
  `).join('');
}

function renderPagination(data) {
  const pagination = document.getElementById('pagination');
  let html = '';
  for (let i = 1; i <= data.pages; i++) {
    html += `<button class="${i === data.page ? 'active' : ''}" onclick="goToPage(${i})">${i}</button>`;
  }
  pagination.innerHTML = html;
}

function goToPage(page) {
  currentPage = page;
  applyFilters();
}

function applyFilters() {
  const sentiment = document.getElementById('filter-sentiment').value;
  loadHistory({ sentiment });
}

function viewDetails(id) { alert('View details for analysis ID: ' + id); }
function deleteAnalysis(id) { if(confirm('Delete?')) alert('Delete ID: ' + id); }
function exportCSV() { alert('Export CSV'); }
function exportPDF() { alert('Export PDF'); }
function escapeHtml(text) { return text.replace(/</g, '&lt;').replace(/>/g, '&gt;'); }

document.addEventListener('DOMContentLoaded', () => {
  loadHistory();
  document.getElementById('filter-sentiment').addEventListener('change', applyFilters);
});