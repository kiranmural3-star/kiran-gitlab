// Smart Student Study Planner - Admin Panel Script

document.addEventListener("DOMContentLoaded", () => {
  initAdminDashboard();
  setupPresetModal();
});

async function initAdminDashboard() {
  const barCtx = document.getElementById("adminMostStudiedChart");
  const lineCtx = document.getElementById("adminSignupTrendChart");

  if (!barCtx && !lineCtx) return;

  try {
    const res = await fetch("/admin/api/stats");
    if (!res.ok) return;
    const stats = await res.json();

    // 1. Render Most Studied Subjects Bar Chart
    if (barCtx && stats.most_studied) {
      new Chart(barCtx, {
        type: 'bar',
        data: {
          labels: stats.most_studied.labels,
          datasets: [{
            label: 'Total Studied Hours',
            data: stats.most_studied.data,
            backgroundColor: ['#06b6d4', '#8b5cf6', '#10b981', '#f59e0b', '#ef4444', '#3b82f6'],
            borderRadius: 8
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: {
              beginAtZero: true,
              grid: { color: 'rgba(255, 255, 255, 0.05)' },
              ticks: { color: '#94a3b8' }
            },
            x: {
              grid: { display: false },
              ticks: { color: '#f8fafc', font: { weight: 'bold' } }
            }
          },
          plugins: { legend: { display: false } }
        }
      });
    }

    // 2. Render Signups Line Chart
    if (lineCtx && stats.signup_trend) {
      new Chart(lineCtx, {
        type: 'line',
        data: {
          labels: stats.signup_trend.labels,
          datasets: [{
            label: 'New Student Signups',
            data: stats.signup_trend.data,
            borderColor: '#06b6d4',
            backgroundColor: 'rgba(6, 182, 212, 0.15)',
            fill: true,
            tension: 0.4,
            pointBackgroundColor: '#8b5cf6'
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: {
              beginAtZero: true,
              ticks: { stepSize: 1, color: '#94a3b8' },
              grid: { color: 'rgba(255, 255, 255, 0.05)' }
            },
            x: {
              grid: { display: false },
              ticks: { color: '#94a3b8', maxTicksLimit: 10 }
            }
          },
          plugins: { legend: { display: false } }
        }
      });
    }
  } catch (err) {
    console.error("Failed to load admin stats:", err);
  }
}

// Toggle Student Status Handler
window.toggleStudentStatus = async function(studentId) {
  if (!confirm("Are you sure you want to change this student's account status?")) return;

  try {
    const res = await fetch(`/admin/students/${studentId}/toggle-status`, { method: "POST" });
    const data = await res.json();
    if (res.ok) {
      alert(data.message);
      window.location.reload();
    } else {
      alert(data.error || "Status update failed");
    }
  } catch (err) {
    console.error(err);
  }
};

// Preset Modal & Actions
function setupPresetModal() {
  const btnOpen = document.getElementById("btn-open-add-preset");
  const modal = document.getElementById("modal-add-preset");
  const btnClose = document.getElementById("close-add-preset-modal");

  if (btnOpen && modal) {
    btnOpen.addEventListener("click", () => modal.classList.add("active"));
  }
  if (btnClose && modal) {
    btnClose.addEventListener("click", () => modal.classList.remove("active"));
  }

  const form = document.getElementById("form-add-preset");
  if (form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const body = {
        name: document.getElementById("preset-name-input").value.trim(),
        default_difficulty: parseInt(document.getElementById("preset-diff-input").value),
        category: document.getElementById("preset-cat-input").value.trim()
      };

      try {
        const res = await fetch("/admin/presets", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body)
        });
        const data = await res.json();
        if (res.ok) {
          alert("Subject preset added successfully! 📚");
          window.location.reload();
        } else {
          alert(data.error || "Failed to add preset");
        }
      } catch (err) {
        console.error(err);
      }
    });
  }
}

window.deletePreset = async function(presetId) {
  if (!confirm("Delete this subject preset?")) return;

  try {
    const res = await fetch(`/admin/presets/${presetId}`, { method: "DELETE" });
    if (res.ok) {
      window.location.reload();
    } else {
      alert("Failed to delete preset");
    }
  } catch (err) {
    console.error(err);
  }
};
