// Smart Student Study Planner & Performance Tracker
// Student Frontend Controller

document.addEventListener("DOMContentLoaded", () => {
  let subjects = [];
  let tasks = [];
  let studyPlanData = null;
  let performanceData = null;

  let subjectChart = null;
  let statusChart = null;
  let countdownTimerInterval = null;

  const quotes = [
    "“Success is the sum of small efforts, repeated day in and day out.”",
    "“Procrastination makes easy things hard and hard things harder.”",
    "“Push yourself, because no one else is going to do it for you.”",
    "“Study hard, for the well is deep, and our brains are shallow.”",
    "“The secret of getting ahead is getting started.”"
  ];

  init();

  async function init() {
    setupModals();
    setRandomQuote();
    await checkCurrentUser();
    await loadPresets();
    await refreshAllData();

    if (countdownTimerInterval) clearInterval(countdownTimerInterval);
    countdownTimerInterval = setInterval(updateExamTimersTicker, 1000);
  }

  function setRandomQuote() {
    const quoteEl = document.getElementById("quote-text");
    if (quoteEl) {
      const q = quotes[Math.floor(Math.random() * quotes.length)];
      quoteEl.textContent = q;
    }
  }

  async function checkCurrentUser() {
    try {
      const res = await fetch("/api/user/me");
      if (res.ok) {
        const user = await res.json();
        const el = document.getElementById("user-name-display");
        if (el) el.textContent = user.name || "Student";
      }
    } catch (err) {
      console.error("Auth check failed:", err);
    }
  }

  // Load Preset Suggestions for Autocomplete
  async function loadPresets() {
    const datalist = document.getElementById("preset-suggestions");
    if (!datalist) return;

    try {
      const res = await fetch("/api/presets");
      if (res.ok) {
        const presets = await res.json();
        datalist.innerHTML = presets.map(p => `<option value="${escapeHtml(p.name)}">Category: ${p.category} | Difficulty ${p.default_difficulty}/5</option>`).join("");
      }
    } catch (err) {
      console.error("Error loading presets:", err);
    }
  }

  async function refreshAllData() {
    await Promise.all([
      loadStudyPlan(),
      loadSubjects(),
      loadTasks(),
      loadPerformanceReport()
    ]);
  }

  // --- 1. STUDY PLAN ---
  async function loadStudyPlan() {
    try {
      const res = await fetch("/api/study-plan");
      if (!res.ok) return;
      studyPlanData = await res.json();

      const reminderBanner = document.getElementById("reminder-banner");
      if (reminderBanner) {
        const remCount = studyPlanData.remaining_today_count || 0;
        reminderBanner.innerHTML = `🔥 <strong>${remCount} tasks</strong> remaining today (${studyPlanData.allocated_today_hours} hrs target)`;
      }

      const asciiDisplay = document.getElementById("ascii-progress-display");
      if (asciiDisplay) {
        asciiDisplay.textContent = studyPlanData.ascii_progress;
      }

      const asciiPctText = document.getElementById("overall-pct-text");
      if (asciiPctText) {
        asciiPctText.textContent = `${studyPlanData.overall_progress_pct}% Completed`;
      }

      // Today's Plan list
      renderTaskList("todays-plan-container", studyPlanData.todays_plan);
      // Ranked Study Plan tab list
      renderTaskList("ranked-study-plan-container", studyPlanData.all_ranked_tasks);
    } catch (err) {
      console.error("Error loading study plan:", err);
    }
  }

  function renderTaskList(containerId, planTasks) {
    const container = document.getElementById(containerId);
    if (!container) return;

    if (!planTasks || planTasks.length === 0) {
      container.innerHTML = `
        <div class="empty-state-box">
          <div style="font-size:2.5rem; margin-bottom:0.5rem;">🎉</div>
          <h3>All clear!</h3>
          <p>No tasks found in this section.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = planTasks.map(task => `
      <div class="task-card ${task.status === 'completed' ? 'completed' : ''}">
        <div class="task-left">
          <div class="custom-checkbox" onclick="toggleTaskStatus(${task.id})">
            ${task.status === 'completed' ? '✓' : ''}
          </div>
          <div>
            <div class="task-title">${escapeHtml(task.title)}</div>
            <div class="task-meta">
              <span class="subj-pill" style="background: ${task.subject_color || '#06b6d4'}">${escapeHtml(task.subject_name)}</span>
              <span>📅 Exam in ${task.days_to_exam}d</span>
              <span>⏱ ${task.estimated_hours} hrs</span>
            </div>
          </div>
        </div>
        <div class="task-right">
          <span class="badge-priority ${task.priority_badge || 'low'}">${task.priority_category || 'Normal'}</span>
          <span class="task-time-lbl">${task.estimated_hours}h</span>
        </div>
      </div>
    `).join("");
  }

  // --- 2. SUBJECTS ---
  async function loadSubjects() {
    try {
      const res = await fetch("/api/subjects");
      if (!res.ok) return;
      subjects = await res.json();
      renderSubjectsGrid(subjects);
      populateSubjectDropdowns(subjects);
    } catch (err) {
      console.error("Error loading subjects:", err);
    }
  }

  function renderSubjectsGrid(subjs) {
    const container = document.getElementById("subjects-grid-container");
    if (!container) return;

    if (subjs.length === 0) {
      container.innerHTML = `
        <div class="empty-state-box" style="grid-column: 1/-1;">
          <div style="font-size:2.5rem; margin-bottom:0.5rem;">📚</div>
          <h3>No subjects added yet</h3>
          <p>Click "+ Add Subject" to get started!</p>
        </div>
      `;
      return;
    }

    container.innerHTML = subjs.map(s => `
      <div class="glass-card subject-card" style="border-top: 4px solid ${s.color};">
        <div class="subject-header">
          <h3 class="subject-title">${escapeHtml(s.name)}</h3>
          <button class="btn-danger-sm" onclick="deleteSubject(${s.id})">Delete</button>
        </div>
        <div style="font-size:0.85rem; color:var(--text-muted); margin-bottom: 0.5rem;">
          Difficulty: <strong>Level ${s.difficulty}/5</strong> | Units: <strong>${s.total_units}</strong>
        </div>
        <div style="font-size:0.85rem; color:var(--text-muted); margin-bottom: 0.5rem;">
          📅 Exam: <strong>${formatDateDisplay(s.exam_date)}</strong>
        </div>
        
        <div class="progress-bar-container">
          <div class="progress-bar-fill" style="width: ${s.progress_pct}%; background: ${s.color};"></div>
        </div>
        <div style="display:flex; justify-content:space-between; font-size:0.8rem; color:var(--text-muted); margin-top:0.25rem;">
          <span>Progress: ${s.completed_tasks}/${s.total_tasks} Tasks</span>
          <span style="color:var(--text-main); font-weight:700;">${s.progress_pct}%</span>
        </div>
      </div>
    `).join("");
  }

  function populateSubjectDropdowns(subjs) {
    const sel = document.getElementById("task-subject-select");
    if (!sel) return;
    sel.innerHTML = `<option value="">Select Subject...</option>` + subjs.map(s => `<option value="${s.id}">${escapeHtml(s.name)}</option>`).join("");
  }

  // --- 3. ALL TASKS ---
  async function loadTasks() {
    try {
      const res = await fetch("/api/tasks");
      if (!res.ok) return;
      tasks = await res.json();
      renderAllTasksList(tasks);
    } catch (err) {
      console.error("Error loading tasks:", err);
    }
  }

  function renderAllTasksList(taskList) {
    const container = document.getElementById("all-tasks-container");
    if (!container) return;

    if (taskList.length === 0) {
      container.innerHTML = `
        <div class="empty-state-box">
          <div style="font-size:2.5rem; margin-bottom:0.5rem;">☑️</div>
          <h3>No tasks found</h3>
          <p>Click "+ Add New Task" to create one.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = taskList.map(t => `
      <div class="task-card ${t.status === 'completed' ? 'completed' : ''}">
        <div class="task-left">
          <div class="custom-checkbox" onclick="toggleTaskStatus(${t.id})">
            ${t.status === 'completed' ? '✓' : ''}
          </div>
          <div>
            <div class="task-title">${escapeHtml(t.title)}</div>
            <div class="task-meta">
              <span class="subj-pill" style="background:${t.subject_color || '#06b6d4'};">${escapeHtml(t.subject_name)}</span>
              ${t.deadline ? `<span>📅 Deadline: ${t.deadline}</span>` : ''}
              <span>⏱ ${t.estimated_hours} hrs</span>
            </div>
          </div>
        </div>
        <div class="task-right">
          <button class="btn-danger-sm" onclick="deleteTask(${t.id})">Delete</button>
        </div>
      </div>
    `).join("");
  }

  window.toggleTaskStatus = async function(taskId) {
    try {
      const res = await fetch(`/api/tasks/${taskId}/toggle`, { method: "PATCH" });
      if (res.ok) {
        showToast("Task status updated! ✨");
        await refreshAllData();
      }
    } catch (err) {
      console.error("Error toggling task:", err);
    }
  };

  window.deleteSubject = async function(subId) {
    if (!confirm("Are you sure you want to delete this subject and all its tasks?")) return;
    try {
      const res = await fetch(`/api/subjects/${subId}`, { method: "DELETE" });
      if (res.ok) {
        showToast("Subject deleted");
        await refreshAllData();
      }
    } catch (err) {
      console.error("Error deleting subject:", err);
    }
  };

  window.deleteTask = async function(taskId) {
    try {
      const res = await fetch(`/api/tasks/${taskId}`, { method: "DELETE" });
      if (res.ok) {
        showToast("Task deleted");
        await refreshAllData();
      }
    } catch (err) {
      console.error("Error deleting task:", err);
    }
  };

  // --- 4. PERFORMANCE & EXAMS ---
  async function loadPerformanceReport() {
    try {
      const res = await fetch("/api/performance-report");
      if (!res.ok) return;
      performanceData = await res.json();

      const elTotal = document.getElementById("stat-total-tasks");
      if (elTotal) elTotal.textContent = performanceData.total_tasks;
      
      const elComp = document.getElementById("stat-completed-tasks");
      if (elComp) elComp.textContent = performanceData.completed_tasks;
      
      const elRate = document.getElementById("stat-completion-rate");
      if (elRate) elRate.textContent = `${performanceData.completion_rate}%`;

      const elStrong = document.getElementById("perf-strong-subject");
      if (elStrong) elStrong.textContent = performanceData.strongest_subject;

      const elWeak = document.getElementById("perf-weak-subject");
      if (elWeak) elWeak.textContent = performanceData.weakest_subject;

      renderExamCountdowns(performanceData.exam_countdowns);
      renderCharts();
    } catch (err) {
      console.error("Error loading performance report:", err);
    }
  }

  function renderExamCountdowns(countdowns) {
    const container = document.getElementById("exam-countdown-container");
    if (!container) return;

    if (!countdowns || countdowns.length === 0) {
      container.innerHTML = `
        <div class="empty-state-box" style="grid-column:1/-1;">
          <div style="font-size:2.5rem; margin-bottom:0.5rem;">⏳</div>
          <h3>No registered exams</h3>
          <p>Add subjects with exam dates to see countdown timers.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = countdowns.map(c => `
      <div class="glass-card exam-card" style="--exam-color: ${c.color};">
        <div class="exam-subject-name" style="color:${c.color};">${escapeHtml(c.subject_name)} Exam</div>
        <div style="font-size:0.8rem; color:var(--text-muted);">Exam Date: ${formatDateDisplay(c.exam_date)}</div>
        
        <div class="countdown-digits">
          <div class="time-unit">
            <div class="unit-number">${c.days}</div>
            <div class="unit-label">Days</div>
          </div>
          <div class="time-unit">
            <div class="unit-number">${c.hours}</div>
            <div class="unit-label">Hours</div>
          </div>
          <div class="time-unit">
            <div class="unit-number">${c.minutes}</div>
            <div class="unit-label">Mins</div>
          </div>
        </div>

        <div style="font-size:0.82rem; font-weight:600; color: ${c.days <= 5 ? 'var(--accent-rose)' : 'var(--accent-emerald)'}; text-align:center;">
          ${c.is_overdue ? '⚠️ Exam Passed' : `🔥 ${c.days} Days ${c.hours} Hours Remaining`}
        </div>
      </div>
    `).join("");
  }

  function updateExamTimersTicker() {
    if (!performanceData || !performanceData.exam_countdowns) return;
    performanceData.exam_countdowns.forEach(c => {
      if (c.seconds_total > 0) {
        c.seconds_total -= 1;
        c.days = Math.floor(c.seconds_total / 86400);
        c.hours = Math.floor((c.seconds_total % 86400) / 3600);
        c.minutes = Math.floor((c.seconds_total % 3600) / 60);
      }
    });
    renderExamCountdowns(performanceData.exam_countdowns);
  }

  function renderCharts() {
    if (!performanceData) return;

    const ctxBar = document.getElementById("subjectProgressChart");
    if (ctxBar) {
      if (subjectChart) subjectChart.destroy();
      subjectChart = new Chart(ctxBar, {
        type: 'bar',
        data: {
          labels: performanceData.subjects_breakdown.map(s => s.name),
          datasets: [{
            label: 'Completion Rate (%)',
            data: performanceData.subjects_breakdown.map(s => s.completion_rate),
            backgroundColor: performanceData.subjects_breakdown.map(s => s.color),
            borderRadius: 8
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: { beginAtZero: true, max: 100, grid: { color: 'rgba(255, 255, 255, 0.05)' }, ticks: { color: '#94a3b8' } },
            x: { grid: { display: false }, ticks: { color: '#f8fafc', font: { weight: 'bold' } } }
          },
          plugins: { legend: { display: false } }
        }
      });
    }

    const ctxDoughnut = document.getElementById("taskStatusChart");
    if (ctxDoughnut) {
      if (statusChart) statusChart.destroy();
      statusChart = new Chart(ctxDoughnut, {
        type: 'doughnut',
        data: {
          labels: ['Completed Tasks', 'Pending Tasks'],
          datasets: [{
            data: [performanceData.completed_tasks, performanceData.pending_tasks],
            backgroundColor: ['#10b981', '#f59e0b'],
            borderWidth: 0
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom', labels: { color: '#f8fafc', padding: 20 } } }
        }
      });
    }
  }

  function setupModals() {
    const addSubjBtn = document.getElementById("btn-open-add-subject");
    const addSubjModal = document.getElementById("modal-add-subject");
    const closeSubjModal = document.getElementById("close-add-subject-modal");

    if (addSubjBtn && addSubjModal) {
      addSubjBtn.addEventListener("click", () => addSubjModal.classList.add("active"));
    }
    if (closeSubjModal && addSubjModal) {
      closeSubjModal.addEventListener("click", () => addSubjModal.classList.remove("active"));
    }

    const addSubjForm = document.getElementById("form-add-subject");
    if (addSubjForm) {
      addSubjForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const body = {
          name: document.getElementById("subj-name-input").value.trim(),
          total_units: parseInt(document.getElementById("subj-units-input").value),
          difficulty: parseInt(document.getElementById("subj-diff-input").value),
          exam_date: document.getElementById("subj-exam-input").value,
          color: document.getElementById("subj-color-input").value
        };

        try {
          const res = await fetch("/api/subjects", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body)
          });
          if (res.ok) {
            showToast("Subject added successfully! 📚");
            addSubjModal.classList.remove("active");
            addSubjForm.reset();
            await refreshAllData();
          } else {
            const err = await res.json();
            showToast(err.error || "Failed to add subject", true);
          }
        } catch (err) {
          console.error(err);
        }
      });
    }

    const addTaskBtn = document.getElementById("btn-open-add-task");
    const addTaskModal = document.getElementById("modal-add-task");
    const closeTaskModal = document.getElementById("close-add-task-modal");

    if (addTaskBtn && addTaskModal) {
      addTaskBtn.addEventListener("click", () => addTaskModal.classList.add("active"));
    }
    if (closeTaskModal && addTaskModal) {
      closeTaskModal.addEventListener("click", () => addTaskModal.classList.remove("active"));
    }

    const addTaskForm = document.getElementById("form-add-task");
    if (addTaskForm) {
      addTaskForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const body = {
          subject_id: parseInt(document.getElementById("task-subject-select").value),
          title: document.getElementById("task-title-input").value.trim(),
          estimated_hours: parseFloat(document.getElementById("task-hours-input").value),
          deadline: document.getElementById("task-deadline-input").value
        };

        try {
          const res = await fetch("/api/tasks", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body)
          });
          if (res.ok) {
            showToast("Task added successfully! ✍️");
            addTaskModal.classList.remove("active");
            addTaskForm.reset();
            await refreshAllData();
          } else {
            const err = await res.json();
            showToast(err.error || "Failed to add task", true);
          }
        } catch (err) {
          console.error(err);
        }
      });
    }
  }

  function showToast(msg, isError = false) {
    const container = document.getElementById("toast-container");
    if (!container) return;

    const toast = document.createElement("div");
    toast.className = "toast";
    if (isError) {
      toast.style.borderColor = "var(--accent-rose)";
      toast.style.borderLeftColor = "var(--accent-rose)";
    }

    toast.innerHTML = `<span>${isError ? '⚠️' : '✅'}</span> <div>${escapeHtml(msg)}</div>`;
    container.appendChild(toast);

    setTimeout(() => { toast.remove(); }, 3500);
  }

  function formatDateDisplay(dtStr) {
    if (!dtStr) return "N/A";
    try {
      const dt = new Date(dtStr);
      return dt.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
    } catch {
      return dtStr;
    }
  }

  function escapeHtml(str) {
    if (!str) return "";
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
});
