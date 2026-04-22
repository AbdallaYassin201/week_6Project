// auth.js
document.addEventListener('DOMContentLoaded', () => {
  const loginForm = document.getElementById('login-form');
  const registerForm = document.getElementById('register-form');

  async function handleAuthSubmit(url, formData) {
    const submitBtn = document.querySelector('button[type="submit"]');
    const originalText = submitBtn.textContent;
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner"></span> Loading...';

    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(Object.fromEntries(formData))
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Authentication failed');
      window.location.href = data.redirect || '/analyze';
    } catch (error) {
      showMessage(error.message, 'danger');
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = originalText;
    }
  }

  if (loginForm) {
    loginForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const formData = new FormData(loginForm);
      handleAuthSubmit('/api/login', formData);
    });
  }

  if (registerForm) {
    registerForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const formData = new FormData(registerForm);
      if (formData.get('password') !== formData.get('confirm_password')) {
        showMessage('Passwords do not match', 'danger');
        return;
      }
      handleAuthSubmit('/api/register', formData);
    });
  }
});

function showMessage(msg, type) {
  const alertDiv = document.createElement('div');
  alertDiv.className = `alert alert-${type}`;
  alertDiv.textContent = msg;
  const container = document.querySelector('.auth-card');
  container.insertBefore(alertDiv, container.firstChild);
  setTimeout(() => alertDiv.remove(), 5000);
}