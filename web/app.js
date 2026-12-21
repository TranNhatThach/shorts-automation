const state = {
  kind: "tech",
  episodes: { tech: [], kids: [] },
  selected: null,
  pollTimer: null,
  toastTimer: null,
  hadRunningJobs: false,
};

function escapeHtml(val) {
  return String(val ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function safeHttpsUrl(url) {
  try {
    const parsed = new URL(String(url));
    return parsed.protocol === "https:" ? parsed.href : null;
  } catch {
    return null;
  }
}

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  if (state.toastTimer) clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => el.classList.remove("show"), 3200);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}

function badgeHtml(status) {
  const s = escapeHtml(status || "unknown");
  if (["uploaded", "done", "ok"].includes(s)) return `<span class="badge badge-ok">${s}</span>`;
  if (["running", "rendered", "pending"].includes(s)) return `<span class="badge badge-warn">${s}</span>`;
  if (["failed", "error"].includes(s)) return `<span class="badge badge-err">${s}</span>`;
  return `<span class="badge badge-muted">${s}</span>`;
}

async function loadStatus() {
  const data = await api("/api/status");
  const grid = document.getElementById("stats-grid");
  grid.innerHTML = `
    <div class="card">
      <div class="stat-label">YouTube Shorts API</div>
      <div class="stat-value">${data.youtube.token_ready ? "Đã kết nối" : "Chưa xác thực"}</div>
      <div class="stat-sub">Hoạt hình đã đăng: <strong>${Number(data.queues.kids_uploaded)}/${Number(data.queues.kids_total)}</strong></div>
    </div>
    <div class="card">
      <div class="stat-label">TikTok Content API</div>
      <div class="stat-value">${data.tiktok.token_ready ? "Đã kết nối" : "Chưa xác thực"}</div>
      <div class="stat-sub">Bản nháp đã đẩy: <strong>${Number(data.queues.tiktok_uploaded)}/${Number(data.queues.tiktok_total)}</strong> (${escapeHtml(data.tiktok.default_mode)})</div>
    </div>
    <div class="card">
      <div class="stat-label">Thư viện Output</div>
      <div class="stat-value">${Number(data.storage.rendered_mp4_count)} video</div>
      <div class="stat-sub">Dung lượng output/: <strong>${escapeHtml(data.storage.output_mb)} MB</strong></div>
    </div>
    <div class="card">
      <div class="stat-label">Dung lượng ổ đĩa</div>
      <div class="stat-value">D: ${escapeHtml(data.storage.d_free_gb ?? "?")} GB</div>
      <div class="stat-sub">Ổ C còn trống: <strong>${escapeHtml(data.storage.c_free_gb ?? "?")} GB</strong></div>
    </div>
  `;

  const sel = document.getElementById("sel-voice");
  if (!sel.options.length && Array.isArray(data.voices)) {
    for (const v of data.voices) {
      const opt = document.createElement("option");
      opt.value = v;
      opt.textContent = v;
      sel.appendChild(opt);
    }
  }
}

async function loadEpisodes() {
  state.episodes = await api("/api/episodes");
  renderEpisodeList();
}

function renderEpisodeList() {
  const list = document.getElementById("episode-list");
  const items = state.episodes[state.kind] || [];
  if (!items.length) {
    list.innerHTML = `<div class="empty-state">Chưa có kịch bản nào trong mục này.</div>`;
    return;
  }
  list.innerHTML = "";
  for (const ep of items) {
    const btn = document.createElement("button");
    btn.className = "ep-item" + (state.selected && state.selected.filename === ep.filename && state.selected.kind === ep.kind ? " active" : "");
    btn.innerHTML = `
      <div class="ep-title">${escapeHtml(ep.title)}</div>
      <div class="ep-meta">
        <span>${escapeHtml(ep.filename)}</span>
        <span>${Number(ep.scene_count)} cảnh · ${Number(ep.word_count)} từ</span>
        ${ep.mp4_exists ? '<span class="badge badge-ok">MP4 sẵn</span>' : ""}
        ${ep.missing_art > 0 ? `<span class="badge badge-warn">Thiếu ${Number(ep.missing_art)} ảnh</span>` : ""}
      </div>
    `;
    btn.onclick = () => openEpisode(ep.kind, ep.filename).catch((e) => toast(e.message));
    list.appendChild(btn);
  }
}

async function openEpisode(kind, filename) {
  const res = await api(`/api/episodes/${encodeURIComponent(kind)}/${encodeURIComponent(filename)}`);
  state.selected = { kind, filename };
  document.getElementById("editor-title").textContent = `${kind === "kids" ? "🎨" : "🤖"} ${filename}`;
  document.getElementById("episode-editor").value = JSON.stringify(res.content, null, 2);
  document.getElementById("btn-save-ep").disabled = false;
  document.getElementById("btn-render-ep").disabled = false;
  document.getElementById("sel-voice").value = kind === "kids" ? "Trúc Ly" : "Hải Đăng";
  document.getElementById("inp-tempo").value = kind === "kids" ? "1.02" : "1.05";
  renderEpisodeList();
}

async function saveCurrentEpisode() {
  if (!state.selected) return;
  let parsed;
  try {
    parsed = JSON.parse(document.getElementById("episode-editor").value);
  } catch (err) {
    toast("JSON không hợp lệ: " + err.message);
    return;
  }
  await api(`/api/episodes/${encodeURIComponent(state.selected.kind)}/${encodeURIComponent(state.selected.filename)}`, {
    method: "PUT",
    body: JSON.stringify({ content: parsed }),
  });
  toast("Đã lưu " + state.selected.filename);
  await loadEpisodes();
}

async function createStarterEpisode() {
  const name = prompt("Nhập tên file mới (vd: ep08_moi.json):");
  if (!name) return;
  const filename = name.endsWith(".json") ? name : `${name}.json`;
  const stem = filename.replace(/\.json$/i, "");
  const template = state.kind === "kids"
    ? {
        id: stem,
        title: "Khám phá thú vị mới #hoathinh #khampha #dongvat",
        description: "Video hoạt hình khám phá cho gia đình.\n\n#Shorts #hoathinh",
        tags: ["hoathinh", "khampha", "Shorts"],
        category_id: "27",
        channel_tag: "KHÁM PHÁ NHÍ",
        scenes: [
          { label: "CÂU HỎI MỞ ĐẦU", image: `assets/${stem}/scene_01.png`, narration: "Đố các bạn biết một bí mật siêu thú vị hôm nay là gì nào?" },
        ],
      }
    : {
        id: stem,
        title: "Chủ đề AI & Game mới #ai #github #shorts",
        channel_tag: "AI & GAME LAB",
        scenes: [
          { type: "intro", kicker: "CHỦ ĐỀ MỚI", headline: "TIÊU ĐỀ NỔI BẬT", items: ["Ý 1", "Ý 2", "Ý 3"], narration: "Mở đầu ngắn gọn thu hút người xem trong 3 giây đầu." },
          { type: "outro", headline: "THEO DÕI KÊNH NHÉ", summary: "Tóm tắt ngắn gọn giá trị video.", cta: "Bình luận bên dưới!", note: "Hẹn tập tiếp theo!", narration: "Cảm ơn bạn đã xem, bình luận chủ đề tiếp theo bên dưới nhé!" },
        ],
      };
  await api(`/api/episodes/${encodeURIComponent(state.kind)}`, {
    method: "POST",
    body: JSON.stringify({ filename, content: template }),
  });
  toast("Đã tạo " + filename);
  await loadEpisodes();
  await openEpisode(state.kind, filename);
}

async function renderCurrentEpisode() {
  if (!state.selected) return;
  const voice = document.getElementById("sel-voice").value;
  const tempo = parseFloat(document.getElementById("inp-tempo").value || "1.05");
  const engine = document.getElementById("sel-engine").value;
  const job = await api("/api/jobs/render", {
    method: "POST",
    body: JSON.stringify({ kind: state.selected.kind, filename: state.selected.filename, voice, tempo, engine }),
  });
  toast(`Đã bắt đầu render (Job ${job.id})`);
  switchTab("queues");
  await loadJobs();
}

async function loadOutputs() {
  const { outputs } = await api("/api/outputs");
  const grid = document.getElementById("outputs-grid");
  if (!outputs.length) {
    grid.innerHTML = `<div class="empty-state">Chưa có video nào trong <code>output/</code>. Hãy chọn kịch bản và bấm Render Video.</div>`;
    return;
  }
  grid.innerHTML = "";
  for (const v of outputs) {
    const card = document.createElement("div");
    card.className = "card video-card";
    const safeName = escapeHtml(v.filename);
    const safeVideo = escapeHtml(v.video_url);
    const safePreview = v.preview_url ? escapeHtml(v.preview_url) : "";
    card.innerHTML = `
      <video controls preload="metadata" src="${safeVideo}" ${safePreview ? `poster="${safePreview}"` : ""}></video>
      <div class="video-name" title="${safeName}">${safeName}</div>
      <div class="stat-sub" style="margin-bottom:10px">${escapeHtml(v.size_mb)} MB</div>
      <div class="btn-group">
        <button class="btn btn-primary btn-sm" data-pub="youtube">📺 Đăng YouTube</button>
        <button class="btn btn-accent btn-sm" data-pub="tiktok">🎵 Nháp TikTok</button>
        <button class="btn btn-danger btn-sm" data-del="1">🗑 Xóa</button>
      </div>
    `;
    card.querySelector('[data-pub="youtube"]').onclick = async () => {
      try {
        const title = prompt("Tiêu đề YouTube Shorts:", v.stem) || v.stem;
        const job = await api("/api/jobs/publish", {
          method: "POST",
          body: JSON.stringify({ filename: v.filename, platform: "youtube", title, privacy: "public" }),
        });
        toast(`Đang đăng YouTube (Job ${job.id})`);
        switchTab("queues");
        await loadJobs();
      } catch (e) {
        toast(e.message);
      }
    };
    card.querySelector('[data-pub="tiktok"]').onclick = async () => {
      try {
        const job = await api("/api/jobs/publish", {
          method: "POST",
          body: JSON.stringify({ filename: v.filename, platform: "tiktok", tiktok_mode: "inbox" }),
        });
        toast(`Đang đẩy nháp TikTok (Job ${job.id})`);
        switchTab("queues");
        await loadJobs();
      } catch (e) {
        toast(e.message);
      }
    };
    card.querySelector('[data-del="1"]').onclick = async () => {
      try {
        if (!confirm(`Xóa ${v.filename} khỏi thư mục output/?`)) return;
        await api(`/api/outputs/${encodeURIComponent(v.filename)}`, { method: "DELETE" });
        toast(`Đã xóa ${v.filename}`);
        await Promise.all([loadOutputs(), loadStatus(), loadEpisodes()]);
      } catch (e) {
        toast(e.message);
      }
    };
    grid.appendChild(card);
  }
}

async function loadQueues() {
  const { kids_queue, tiktok_queue } = await api("/api/queues");
  document.getElementById("kids-queue-body").innerHTML = kids_queue.length
    ? kids_queue.map((q) => {
        const href = q.youtube_url ? safeHttpsUrl(q.youtube_url) : null;
        return `
          <tr>
            <td>#${Number(q.day)}</td>
            <td>${escapeHtml(q.episode)}</td>
            <td>${badgeHtml(q.status)}</td>
            <td>${href ? `<a href="${escapeHtml(href)}" target="_blank" rel="noopener">Mở Shorts ↗</a>` : "—"}</td>
          </tr>
        `;
      }).join("")
    : `<tr><td colspan="4" class="muted">Chưa có dữ liệu hàng đợi.</td></tr>`;

  document.getElementById("tiktok-queue-body").innerHTML = tiktok_queue.length
    ? tiktok_queue.map((q) => {
        const pub = q.tiktok_publish_id ? String(q.tiktok_publish_id) : "";
        const shortPub = pub.length > 22 ? `${pub.slice(0, 12)}…${pub.slice(-6)}` : pub;
        return `
          <tr>
            <td>#${Number(q.day)}</td>
            <td>${escapeHtml(q.episode)}</td>
            <td>${badgeHtml(q.status)}</td>
            <td><code title="${escapeHtml(pub)}">${escapeHtml(shortPub || "—")}</code></td>
          </tr>
        `;
      }).join("")
    : `<tr><td colspan="4" class="muted">Chưa có dữ liệu hàng đợi.</td></tr>`;
}

async function loadJobs() {
  const { jobs } = await api("/api/jobs");
  const container = document.getElementById("jobs-list");
  const badge = document.getElementById("job-live-badge");
  const running = jobs.some((j) => j.status === "running");
  badge.className = running ? "badge badge-warn" : "badge badge-ok";
  badge.textContent = running ? "Đang chạy…" : "Sẵn sàng";

  if (state.hadRunningJobs && !running) {
    state.hadRunningJobs = false;
    Promise.all([loadStatus(), loadOutputs(), loadQueues(), loadEpisodes()]).catch(() => {});
  } else {
    state.hadRunningJobs = running;
  }

  if (!jobs.length) {
    container.innerHTML = `<div class="empty-state">Chưa có tiến trình nào chạy trong phiên này.</div>`;
    return;
  }
  container.innerHTML = jobs.map((j) => `
    <div class="job-item">
      <div class="pane-header" style="margin-bottom:4px">
        <strong>${escapeHtml(j.label)}</strong>
        <span>${badgeHtml(j.status)} <small class="muted">#${escapeHtml(j.id)}</small></span>
      </div>
      <pre class="job-log">${escapeHtml((j.logs || []).join("\n") || "(chưa có log)")}</pre>
    </div>
  `).join("");
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((t) => {
    const active = t.dataset.tab === name;
    t.classList.toggle("active", active);
    t.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${name}`);
  });
}

async function refreshAll() {
  await Promise.all([loadStatus(), loadEpisodes(), loadOutputs(), loadQueues(), loadJobs()]);
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.onclick = () => switchTab(btn.dataset.tab);
});

document.querySelectorAll(".pill").forEach((btn) => {
  btn.onclick = () => {
    document.querySelectorAll(".pill").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.kind = btn.dataset.kind;
    renderEpisodeList();
  };
});

document.querySelectorAll("[data-queue-target]").forEach((btn) => {
  btn.onclick = async () => {
    try {
      const target = btn.dataset.queueTarget;
      const dry_run = btn.dataset.dry === "true";
      await api("/api/jobs/queue-next", {
        method: "POST",
        body: JSON.stringify({ target, dry_run }),
      });
      toast(`Đã khởi chạy hàng đợi (${target}${dry_run ? " dry-run" : ""})`);
      switchTab("queues");
      await loadJobs();
    } catch (e) {
      toast(e.message);
    }
  };
});

document.getElementById("btn-refresh").onclick = () => refreshAll().then(() => toast("Đã làm mới dữ liệu")).catch((e) => toast(e.message));
document.getElementById("btn-save-ep").onclick = () => saveCurrentEpisode().catch((e) => toast(e.message));
document.getElementById("btn-new-ep").onclick = () => createStarterEpisode().catch((e) => toast(e.message));
document.getElementById("btn-render-ep").onclick = () => renderCurrentEpisode().catch((e) => toast(e.message));
document.getElementById("btn-cleanup").onclick = async () => {
  try {
    const res = await api("/api/outputs/cleanup", {
      method: "POST",
      body: JSON.stringify({ delete_build_dirs: true, delete_uploaded_mp4s: false }),
    });
    toast(`Đã dọn ${res.count} thư mục tạm`);
    await refreshAll();
  } catch (e) {
    toast(e.message);
  }
};
document.getElementById("btn-clean-uploaded").onclick = async () => {
  try {
    if (!confirm("Xóa các file MP4 đã đăng trong output/ để giải phóng dung lượng?")) return;
    const res = await api("/api/outputs/cleanup", {
      method: "POST",
      body: JSON.stringify({ delete_build_dirs: true, delete_uploaded_mp4s: true }),
    });
    toast(`Đã dọn ${res.count} file/thư mục`);
    await refreshAll();
  } catch (e) {
    toast(e.message);
  }
};

refreshAll().catch((e) => toast(e.message));
state.pollTimer = setInterval(() => loadJobs().catch(() => {}), 3000);
