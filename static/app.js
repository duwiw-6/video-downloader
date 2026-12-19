const $ = (selector) => document.querySelector(selector);
const api = async (path, options = {}) => {
  const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || `请求失败 (${response.status})`);
  return body;
};

let currentProbe = null;
let refreshTimer = null;

function toast(message) {
  document.querySelector(".toast")?.remove();
  const node = document.createElement("div");
  node.className = "toast";
  node.textContent = message;
  document.body.appendChild(node);
  setTimeout(() => node.remove(), 3200);
}

function formatBytes(bytes) {
  if (!bytes) return "大小未知";
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes, index = 0;
  while (value >= 1024 && index < units.length - 1) { value /= 1024; index++; }
  return `${value.toFixed(index ? 1 : 0)} ${units[index]}`;
}

function formatDuration(seconds) {
  if (!seconds) return "";
  const total = Math.round(seconds);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
}

function renderProbe(info) {
  currentProbe = info;
  const result = $("#probeResult");
  result.hidden = false;
  result.innerHTML = `
    <img src="${info.thumbnail || ""}" alt="" />
    <div>
      <h3 class="probe-title">${escapeHtml(info.title)}</h3>
      <p class="probe-meta">${escapeHtml(info.platform)} · ${escapeHtml(info.uploader || "未知作者")} · ${formatDuration(info.duration)}</p>
      <div class="probe-controls">
        <label>清晰度 / 格式
          <select id="formatSelect">
            <option value="">自动（最佳可用）</option>
            ${info.formats.map((item) => `<option value="${escapeHtml(item.format_id)}">${escapeHtml(item.label)}${item.filesize ? ` · ${formatBytes(item.filesize)}` : ""}</option>`).join("")}
          </select>
        </label>
        <button class="primary" id="downloadBtn">加入下载队列</button>
      </div>
      <p class="muted">可用字幕：${info.subtitles?.length ? escapeHtml(info.subtitles.join(", ")) : "无"}</p>
    </div>`;
  $("#downloadBtn").addEventListener("click", queueCurrent);
}

async function queueCurrent() {
  if (!currentProbe) return;
  const button = $("#downloadBtn");
  button.disabled = true;
  try {
    const settings = await api("/api/settings");
    await api("/api/tasks", {
      method: "POST",
      body: JSON.stringify({
        url: currentProbe.webpage_url,
        format_id: $("#formatSelect").value || null,
        subtitles: false,
        metadata: settings.write_metadata,
        audio_only: settings.audio_only,
        output_dir: settings.output_dir,
        proxy: settings.proxy,
      }),
    });
    toast("已加入下载队列");
    await refreshTasks();
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; }
}

function statusLabel(status) {
  return ({ queued: "排队中", probing: "解析中", downloading: "下载中", paused: "已暂停", completed: "已完成", failed: "失败", canceled: "已取消" })[status] || status;
}

function renderTasks(tasks) {
  const list = $("#taskList");
  $("#queueHint").textContent = tasks.length ? `${tasks.length} 个任务` : "还没有任务";
  if (!tasks.length) {
    list.innerHTML = `<div class="empty">粘贴链接开始你的第一个下载任务</div>`;
    return;
  }
  list.innerHTML = tasks.map((task) => {
    const actions = [];
    if (task.status === "downloading" || task.status === "queued") actions.push(`<button class="secondary" data-action="pause" data-id="${task.id}">暂停</button>`);
    if (task.status === "paused" || task.status === "failed" || task.status === "canceled") actions.push(`<button class="secondary" data-action="retry" data-id="${task.id}">${task.status === "paused" ? "继续" : "重试"}</button>`);
    if (!["completed", "canceled"].includes(task.status)) actions.push(`<button class="secondary" data-action="cancel" data-id="${task.id}">取消</button>`);
    return `<article class="task">
      <div>
        <p class="task-title">${escapeHtml(task.title || "等待解析")}</p>
        <div class="task-url">${escapeHtml(task.url)}</div>
      </div>
      <div class="task-actions"><span class="status ${task.status}">${statusLabel(task.status)}</span>${actions.join("")}</div>
      <div class="progress-wrap">
        <div class="progress"><i style="width:${Math.max(0, Math.min(100, task.progress || 0))}%"></i></div>
        <div class="task-meta">
          <span>${Number(task.progress || 0).toFixed(1)}%</span>
          ${task.speed ? `<span>${escapeHtml(task.speed)}</span>` : ""}
          ${task.eta ? `<span>ETA ${escapeHtml(task.eta)}</span>` : ""}
          ${task.filename ? `<span>${escapeHtml(task.filename.split(/[\\\\/]/).pop())}</span>` : ""}
        </div>
      </div>
      ${task.error ? `<div class="error">${escapeHtml(task.error)}</div>` : ""}
    </article>`;
  }).join("");
  list.querySelectorAll("button[data-action]").forEach((button) => {
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        await api(`/api/tasks/${button.dataset.id}/${button.dataset.action}`, { method: "POST" });
        await refreshTasks();
      } catch (error) { toast(error.message); }
      finally { button.disabled = false; }
    });
  });
}

async function refreshTasks() {
  try { renderTasks(await api("/api/tasks")); } catch (error) { toast(error.message); }
}

async function loadSettings() {
  const settings = await api("/api/settings");
  $("#outputDir").value = settings.output_dir || "";
  $("#maxConcurrent").value = settings.max_concurrent;
  $("#proxy").value = settings.proxy || "";
  $("#cookiesFile").value = settings.cookies_file || "";
  $("#defaultFormat").value = settings.default_format || "";
  $("#retries").value = settings.retries;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}

$("#probeForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.submitter;
  button.disabled = true;
  $("#probeResult").hidden = true;
  try {
    renderProbe(await api("/api/probe", { method: "POST", body: JSON.stringify({ url: $("#urlInput").value }) }));
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; }
});

$("#refreshBtn").addEventListener("click", refreshTasks);
$("#settingsBtn").addEventListener("click", async () => {
  await loadSettings();
  $("#settingsDialog").showModal();
});
$("#saveSettings").addEventListener("click", async () => {
  try {
    await api("/api/settings", {
      method: "PATCH",
      body: JSON.stringify({
        output_dir: $("#outputDir").value,
        max_concurrent: Number($("#maxConcurrent").value),
        proxy: $("#proxy").value || null,
        cookies_file: $("#cookiesFile").value || null,
        default_format: $("#defaultFormat").value,
        retries: Number($("#retries").value),
      }),
    });
    $("#settingsDialog").close();
    toast("设置已保存");
  } catch (error) { toast(error.message); }
});

refreshTasks();
refreshTimer = setInterval(refreshTasks, 1500);
window.addEventListener("beforeunload", () => clearInterval(refreshTimer));
