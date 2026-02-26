/* ============================================================
   App-Time — script.js
   All UI logic. Communicates with the Flask API.
============================================================ */

"use strict";

// ----------------------------------------------------------------
// State
// ----------------------------------------------------------------
let projects = []; // [{id, name}]
let tasks = []; // [{id, name, project_id, project_name}]
let timerState = { status: "idle", entry: null, task: null, paused_at: null };

let tickInterval = null; // setInterval handle for live clock
let timerStartMs = null; // Date.now() when entry started (ms)
let accumulatedMs = 0; // already-recorded paused seconds * 1000

// ----------------------------------------------------------------
// Helpers
// ----------------------------------------------------------------
function fmt2(n) {
  return String(Math.floor(n)).padStart(2, "0");
}

function secondsToHHMM(secs) {
  const s = Math.max(0, secs);
  return `${fmt2(s / 3600)}:${fmt2((s % 3600) / 60)}`;
}

function parseLocalDatetime(dtStr) {
  // dtStr is stored as 'YYYY-MM-DD HH:MM:00' in UTC; treat as UTC
  if (!dtStr) return null;
  return new Date(dtStr.replace(" ", "T") + "Z");
}

async function api(method, path, body) {
  const opts = {
    method,
    headers: { "Content-Type": "application/json" },
  };
  if (body !== undefined) opts.body = JSON.stringify(body);
  const res = await fetch(path, opts);
  if (res.status === 204) return null;
  const json = await res.json();
  if (!res.ok) throw new Error(json.error || "Request failed");
  return json;
}

// ----------------------------------------------------------------
// Date in top bar
// ----------------------------------------------------------------
function setTodayDate() {
  const el = document.getElementById("current-date");
  el.textContent = new Date().toLocaleDateString("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

// ----------------------------------------------------------------
// PROJECTS LIST
// ----------------------------------------------------------------
function renderProjects() {
  const list = document.getElementById("project-list");
  list.innerHTML = "";

  if (projects.length === 0) {
    list.innerHTML =
      '<li class="item-row" style="color:var(--text-muted);cursor:default;">No projects yet</li>';
    return;
  }

  projects.forEach((p) => {
    const li = document.createElement("li");
    li.className = "item-row";
    li.dataset.id = p.id;
    li.innerHTML = `
      <span class="item-name">${escHtml(p.name)}</span>
      <span class="item-actions">
        <button class="btn-row-icon edit" data-id="${p.id}" title="Edit">✏️</button>
        <button class="btn-row-icon del"  data-id="${p.id}" title="Delete">🗑️</button>
      </span>`;
    list.appendChild(li);
  });
}

function populateProjectDropdown() {
  const sel = document.getElementById("task-form-project");
  const current = sel.value;
  sel.innerHTML = '<option value="">No project</option>';
  projects.forEach((p) => {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = p.name;
    if (String(p.id) === current) opt.selected = true;
    sel.appendChild(opt);
  });
}

// ----------------------------------------------------------------
// TASKS LIST
// ----------------------------------------------------------------
function renderTasks() {
  const list = document.getElementById("task-list");
  list.innerHTML = "";

  if (tasks.length === 0) {
    list.innerHTML =
      '<li class="item-row" style="color:var(--text-muted);cursor:default;">No tasks yet</li>';
    return;
  }

  const activeTaskId = timerState.task ? timerState.task.id : null;

  tasks.forEach((t) => {
    const li = document.createElement("li");
    li.className = "item-row";
    li.dataset.id = t.id;

    if (t.id === activeTaskId) {
      li.classList.add(timerState.status === "paused" ? "paused" : "active");
    }

    li.innerHTML = `
      <span class="item-name">${escHtml(t.name)}</span>
      ${t.project_name ? `<span class="item-badge">${escHtml(t.project_name)}</span>` : ""}
      <span class="item-actions">
        <button class="btn-row-icon edit" data-id="${t.id}" title="Edit">✏️</button>
        <button class="btn-row-icon del"  data-id="${t.id}" title="Delete">🗑️</button>
      </span>`;
    list.appendChild(li);
  });
}

// ----------------------------------------------------------------
// TIMER UI
// ----------------------------------------------------------------
function startTick() {
  stopTick();
  tickInterval = setInterval(updateTimerDisplay, 10000); // re-check every 10s
}

function stopTick() {
  if (tickInterval) {
    clearInterval(tickInterval);
    tickInterval = null;
  }
}

function updateTimerDisplay() {
  if (timerState.status === "idle") return;

  const display = document.getElementById("timer-display");
  let elapsedSecs;

  if (timerState.status === "paused") {
    // Show time up to when it was paused
    const pausedAt = parseLocalDatetime(timerState.paused_at);
    const startedAt = parseLocalDatetime(timerState.entry.started_at);
    elapsedSecs = Math.floor(
      (pausedAt - startedAt) / 1000 -
        (timerState.entry.paused_duration_seconds || 0),
    );
  } else {
    const startedAt = parseLocalDatetime(timerState.entry.started_at);
    elapsedSecs = Math.floor(
      (Date.now() - startedAt) / 1000 -
        (timerState.entry.paused_duration_seconds || 0),
    );
  }

  display.textContent = secondsToHHMM(elapsedSecs);
}

function renderTimerState() {
  const idle = document.getElementById("timer-idle");
  const active = document.getElementById("timer-active");
  const display = document.getElementById("timer-display");
  const btnPause = document.getElementById("btn-pause");
  const btnResume = document.getElementById("btn-resume");

  if (timerState.status === "idle") {
    idle.classList.remove("hidden");
    active.classList.add("hidden");
    stopTick();
    return;
  }

  idle.classList.add("hidden");
  active.classList.remove("hidden");

  // Task / project labels
  document.getElementById("timer-task-label").textContent =
    timerState.task.name;
  document.getElementById("timer-project-label").textContent = timerState.task
    .project_name
    ? timerState.task.project_name
    : "";

  // Started-at label
  const startedAt = parseLocalDatetime(timerState.entry.started_at);
  document.getElementById("timer-started-label").textContent =
    `Started at ${startedAt.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}`;

  if (timerState.status === "paused") {
    display.classList.add("paused");
    btnPause.classList.add("hidden");
    btnResume.classList.remove("hidden");
  } else {
    display.classList.remove("paused");
    btnPause.classList.remove("hidden");
    btnResume.classList.add("hidden");
    startTick();
  }

  updateTimerDisplay();
}

// ----------------------------------------------------------------
// REPORT
// ----------------------------------------------------------------
async function loadReport() {
  const data = await api("GET", "/api/report/today");

  // By task
  const taskBody = document.querySelector("#report-by-task tbody");
  const taskEmpty = document.getElementById("report-by-task-empty");
  taskBody.innerHTML = "";
  if (data.per_task.length === 0) {
    taskEmpty.classList.remove("hidden");
  } else {
    taskEmpty.classList.add("hidden");
    data.per_task.forEach((row, i) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="col-rank">${i + 1}</td>
        <td>${escHtml(row.task)}</td>
        <td class="col-project">${escHtml(row.project || "—")}</td>
        <td class="col-time">${row.total_time}</td>`;
      taskBody.appendChild(tr);
    });
  }

  // By project
  const projBody = document.querySelector("#report-by-project tbody");
  const projEmpty = document.getElementById("report-by-project-empty");
  projBody.innerHTML = "";
  if (data.per_project.length === 0) {
    projEmpty.classList.remove("hidden");
  } else {
    projEmpty.classList.add("hidden");
    data.per_project.forEach((row, i) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="col-rank">${i + 1}</td>
        <td>${escHtml(row.project || "—")}</td>
        <td class="col-time">${row.total_time}</td>`;
      projBody.appendChild(tr);
    });
  }
}

// ----------------------------------------------------------------
// LOAD DATA
// ----------------------------------------------------------------
async function loadAll() {
  [projects, tasks, timerState] = await Promise.all([
    api("GET", "/api/projects"),
    api("GET", "/api/tasks"),
    api("GET", "/api/timer/state"),
  ]);
  renderProjects();
  populateProjectDropdown();
  renderTasks();
  renderTimerState();
  await loadReport();
}

// ----------------------------------------------------------------
// FORMS — Projects
// ----------------------------------------------------------------
function showProjectForm(id = null, name = "") {
  const form = document.getElementById("project-form");
  document.getElementById("project-form-id").value = id || "";
  document.getElementById("project-form-name").value = name;
  form.classList.remove("hidden");
  document.getElementById("project-form-name").focus();
}

function hideProjectForm() {
  document.getElementById("project-form").classList.add("hidden");
}

document.getElementById("add-project-btn").addEventListener("click", () => {
  showProjectForm();
});

document
  .getElementById("project-form-cancel")
  .addEventListener("click", hideProjectForm);

document
  .getElementById("project-form")
  .addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("project-form-id").value;
    const name = document.getElementById("project-form-name").value.trim();
    if (!name) return;
    try {
      if (id) {
        await api("PUT", `/api/projects/${id}`, { name });
      } else {
        await api("POST", "/api/projects", { name });
      }
      hideProjectForm();
      [projects] = await Promise.all([api("GET", "/api/projects")]);
      tasks = await api("GET", "/api/tasks"); // task project_name may have changed
      renderProjects();
      populateProjectDropdown();
      renderTasks();
    } catch (err) {
      alert(err.message);
    }
  });

// ----------------------------------------------------------------
// FORMS — Tasks
// ----------------------------------------------------------------
function showTaskForm(id = null, name = "", projectId = "") {
  const form = document.getElementById("task-form");
  document.getElementById("task-form-id").value = id || "";
  document.getElementById("task-form-name").value = name;
  populateProjectDropdown();
  document.getElementById("task-form-project").value = projectId || "";
  form.classList.remove("hidden");
  document.getElementById("task-form-name").focus();
}

function hideTaskForm() {
  document.getElementById("task-form").classList.add("hidden");
}

document.getElementById("add-task-btn").addEventListener("click", () => {
  showTaskForm();
});

document
  .getElementById("task-form-cancel")
  .addEventListener("click", hideTaskForm);

document.getElementById("task-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = document.getElementById("task-form-id").value;
  const name = document.getElementById("task-form-name").value.trim();
  const projectId = document.getElementById("task-form-project").value || null;
  if (!name) return;
  try {
    if (id) {
      await api("PUT", `/api/tasks/${id}`, { name, project_id: projectId });
    } else {
      await api("POST", "/api/tasks", { name, project_id: projectId });
    }
    hideTaskForm();
    tasks = await api("GET", "/api/tasks");
    renderTasks();
  } catch (err) {
    alert(err.message);
  }
});

// ----------------------------------------------------------------
// CONFIRM DIALOG
// ----------------------------------------------------------------
let confirmResolve = null;

function showConfirm(message) {
  document.getElementById("confirm-message").textContent = message;
  document.getElementById("confirm-overlay").classList.remove("hidden");
  return new Promise((resolve) => {
    confirmResolve = resolve;
  });
}

document.getElementById("confirm-ok").addEventListener("click", () => {
  document.getElementById("confirm-overlay").classList.add("hidden");
  if (confirmResolve) {
    confirmResolve(true);
    confirmResolve = null;
  }
});

document.getElementById("confirm-cancel").addEventListener("click", () => {
  document.getElementById("confirm-overlay").classList.add("hidden");
  if (confirmResolve) {
    confirmResolve(false);
    confirmResolve = null;
  }
});

// ----------------------------------------------------------------
// EVENT DELEGATION — Left panel
// ----------------------------------------------------------------
document.getElementById("project-list").addEventListener("click", async (e) => {
  const editBtn = e.target.closest(".btn-row-icon.edit");
  const delBtn = e.target.closest(".btn-row-icon.del");

  if (editBtn) {
    e.stopPropagation();
    const id = Number(editBtn.dataset.id);
    const p = projects.find((x) => x.id === id);
    if (p) showProjectForm(p.id, p.name);
    return;
  }

  if (delBtn) {
    e.stopPropagation();
    const id = Number(delBtn.dataset.id);
    const p = projects.find((x) => x.id === id);
    const ok = await showConfirm(
      `Delete project "${p?.name}"? All associated tasks and their time entries will also be deleted.`,
    );
    if (!ok) return;
    await api("DELETE", `/api/projects/${id}`);
    projects = await api("GET", "/api/projects");
    tasks = await api("GET", "/api/tasks");
    timerState = await api("GET", "/api/timer/state");
    renderProjects();
    populateProjectDropdown();
    renderTasks();
    renderTimerState();
    await loadReport();
  }
});

document.getElementById("task-list").addEventListener("click", async (e) => {
  const editBtn = e.target.closest(".btn-row-icon.edit");
  const delBtn = e.target.closest(".btn-row-icon.del");
  const row = e.target.closest(".item-row");

  if (editBtn) {
    e.stopPropagation();
    const id = Number(editBtn.dataset.id);
    const t = tasks.find((x) => x.id === id);
    if (t) showTaskForm(t.id, t.name, t.project_id || "");
    return;
  }

  if (delBtn) {
    e.stopPropagation();
    const id = Number(delBtn.dataset.id);
    const t = tasks.find((x) => x.id === id);
    const ok = await showConfirm(
      `Delete task "${t?.name}"? All time entries for this task will also be deleted.`,
    );
    if (!ok) return;
    await api("DELETE", `/api/tasks/${id}`);
    tasks = await api("GET", "/api/tasks");
    timerState = await api("GET", "/api/timer/state");
    renderTasks();
    renderTimerState();
    await loadReport();
    return;
  }

  // Click row = start timer for this task
  if (row && !editBtn && !delBtn) {
    const id = Number(row.dataset.id);
    timerState = await api("POST", "/api/timer/start", { task_id: id });
    renderTasks();
    renderTimerState();
    await loadReport();
  }
});

// ----------------------------------------------------------------
// TIMER CONTROLS
// ----------------------------------------------------------------
document.getElementById("btn-pause").addEventListener("click", async () => {
  timerState = await api("POST", "/api/timer/pause");
  renderTasks();
  renderTimerState();
});

document.getElementById("btn-resume").addEventListener("click", async () => {
  timerState = await api("POST", "/api/timer/resume");
  renderTasks();
  renderTimerState();
});

document.getElementById("btn-stop").addEventListener("click", async () => {
  timerState = await api("POST", "/api/timer/stop");
  stopTick();
  renderTasks();
  renderTimerState();
  await loadReport();
});

document
  .getElementById("refresh-report-btn")
  .addEventListener("click", loadReport);

// ----------------------------------------------------------------
// SECURITY — escape HTML
// ----------------------------------------------------------------
function escHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ----------------------------------------------------------------
// INIT
// ----------------------------------------------------------------
setTodayDate();
loadAll();

// Refresh report every minute to keep totals live
setInterval(loadReport, 60_000);
