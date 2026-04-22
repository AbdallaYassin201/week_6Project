// analyze.js
document.addEventListener('DOMContentLoaded', () => {
  const textarea = document.getElementById('analysis-text');
  const charCount = document.getElementById('char-count');
  const analyzeBtn = document.getElementById('analyze-btn');
  const resultSection = document.getElementById('result-section');
  const sentimentSpan = document.getElementById('sentiment-result');
  const confidenceFill = document.getElementById('confidence-fill');
  const confidencePercent = document.getElementById('confidence-percent');
  const scoresContainer = document.getElementById('scores-container');

  if (textarea) {
    textarea.addEventListener('input', () => {
      charCount.textContent = textarea.value.length;
    });
  }

  if (analyzeBtn) {
    analyzeBtn.addEventListener('click', async () => {
      const text = textarea.value.trim();
      if (!text) {
        alert('Please enter some text');
        return;
      }

      analyzeBtn.disabled = true;
      analyzeBtn.innerHTML = '<span class="spinner"></span> Analyzing...';
      resultSection.style.display = 'none';

      try {
        const response = await fetch('/api/analyze', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify({ text })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Analysis failed');

        sentimentSpan.textContent = data.sentiment.charAt(0).toUpperCase() + data.sentiment.slice(1);
        sentimentSpan.className = `sentiment-badge sentiment-${data.sentiment}`;
        const confPercent = (data.confidence * 100).toFixed(1);
        confidenceFill.style.width = confPercent + '%';
        confidencePercent.textContent = confPercent + '%';

        scoresContainer.innerHTML = `
          <div>Positive: ${(data.scores.positive * 100).toFixed(1)}%</div>
          <div>Neutral: ${(data.scores.neutral * 100).toFixed(1)}%</div>
          <div>Negative: ${(data.scores.negative * 100).toFixed(1)}%</div>
        `;

        resultSection.style.display = 'block';
      } catch (error) {
        alert(error.message);
      } finally {
        analyzeBtn.disabled = false;
        analyzeBtn.innerHTML = 'Analyze';
      }
    });
  }
});

function saveResult() { alert('Save feature coming soon!'); }
function shareResult() { alert('Share feature coming soon!'); }