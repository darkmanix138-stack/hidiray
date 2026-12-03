/* SVG Icons, Toasts, Context Menu, and Modals (Import, Sub Editor, Config Editor, QR, JSON Preview) */

window.ICONS = {
  home: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 10v10a1 1 0 001 1h12a1 1 0 001-1V10"/></svg>`,
  subs: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M7 9h10M7 13h6M7 17h4"/></svg>`,
  configs: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="6" rx="2"/><rect x="2" y="15" width="20" height="6" rx="2"/><path d="M6 6h.01M6 18h.01M10 6h8M10 18h8"/></svg>`,
  shield: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><line x1="9" y1="9" x2="15" y2="15"/><line x1="15" y1="9" x2="9" y2="15"/></svg>`,
  routing: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="18" r="3"/><circle cx="18" cy="6" r="3"/><path d="M6 15V9a3 3 0 013-3h6"/><path d="M15 9l3-3-3-3"/></svg>`,
  cores: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 1v5M15 1v5M9 18v5M15 18v5M1 9h5M1 15h5M18 9h5M18 15h5"/></svg>`,
  logs: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>`,
  settings: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 11-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 11-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 11-2.83-2.83l.06-.06a1.65 1.65 0 00.33-1.82 1.65 1.65 0 00-1.51-1H3a2 2 0 110-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 112.83-2.83l.06.06a1.65 1.65 0 001.82.33H9a1.65 1.65 0 001-1.51V3a2 2 0 114 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 112.83 2.83l-.06.06a1.65 1.65 0 00-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 110 4h-.09a1.65 1.65 0 00-1.51 1z"/></svg>`,
  clipboard: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 4h2a2 2 0 012 2v14a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h2"/><rect x="8" y="2" width="8" height="4" rx="1"/></svg>`,
  plus: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>`,
  power: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M18.36 6.64a9 9 0 11-12.73 0"/><line x1="12" y1="2" x2="12" y2="12"/></svg>`,
  sun: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/></svg>`,
  moon: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z"/></svg>`,
  refresh: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/></svg>`,
  play: `<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><polygon points="6 4 20 12 6 20 6 4"/></svg>`,
  edit: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 113 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>`,
  qr: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><path d="M14 14h3v3h-3zM19 19h2v2h-2zM14 19h3v2h-3zM19 14h2v3h-2z"/></svg>`,
  copy: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg>`,
  trash: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6M10 11v6M14 11v6M9 6V4a1 1 0 011-1h4a1 1 0 011 1v2"/></svg>`,
  dots: `<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="5" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="12" cy="19" r="2"/></svg>`,
  zap: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`,
};

window.hydrateIcons = function (root = document) {
  root.querySelectorAll("[data-icon]").forEach((el) => {
    const key = el.getAttribute("data-icon");
    if (window.ICONS[key]) el.innerHTML = window.ICONS[key];
  });
};

window.toast = function (message, type = "info", duration = 3200) {
  const container = document.getElementById("toastContainer");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateY(8px)";
    el.style.transition = "all 0.2s";
    setTimeout(() => el.remove(), 220);
  }, duration);
};

window.copyText = async function (text) {
  try {
    await window.API.post("/api/system/clipboard-copy", { text });
    window.toast(window.t("copied"));
  } catch {
    try {
      await navigator.clipboard.writeText(text);
      window.toast(window.t("copied"));
    } catch {
      window.toast("Copy failed", "error");
    }
  }
};

/* Modal Helper */
window.Modal = {
  open(html, size = "") {
    const bd = document.getElementById("modalBackdrop");
    const dlg = document.getElementById("modalDialog");
    dlg.className = `modal-dialog ${size}`;
    dlg.innerHTML = html;
    bd.classList.remove("hidden");
    window.hydrateIcons(dlg);
    bd.onclick = (e) => {
      if (e.target === bd) window.Modal.close();
    };
  },
  close() {
    document.getElementById("modalBackdrop").classList.add("hidden");
    document.getElementById("modalDialog").innerHTML = "";
  },
};

/* Context Menu Helper */
window.ContextMenu = {
  show(x, y, items) {
    const el = document.getElementById("contextMenu");
    el.innerHTML = items
      .map((it) => {
        if (it.sep) return `<div class="ctx-sep"></div>`;
        return `<button class="ctx-item ${it.danger ? "danger" : ""}" data-idx="${it._idx}">
          ${it.icon ? `<span class="btn-ic">${it.icon}</span>` : ""}
          <span>${window.FMT.esc(it.label)}</span>
        </button>`;
      })
      .join("");
    el.classList.remove("hidden");
    const rect = el.getBoundingClientRect();
    const left = Math.min(x, window.innerWidth - rect.width - 10);
    const top = Math.min(y, window.innerHeight - rect.height - 10);
    el.style.left = `${Math.max(8, left)}px`;
    el.style.top = `${Math.max(8, top)}px`;

    el.querySelectorAll(".ctx-item").forEach((btn) => {
      btn.onclick = () => {
        const idx = Number(btn.getAttribute("data-idx"));
        const item = items.find((i) => i._idx === idx);
        window.ContextMenu.hide();
        if (item && item.action) item.action();
      };
    });
  },
  hide() {
    document.getElementById("contextMenu").classList.add("hidden");
  },
};

document.addEventListener("click", (e) => {
  const cm = document.getElementById("contextMenu");
  if (cm && !cm.contains(e.target)) window.ContextMenu.hide();
});

/* ==========================================================================
   Specific App Modals
   ========================================================================== */

window.Modals = {
  openGroupEditor(group, onDone) {
    const isEdit = Boolean(group && group.id);
    const icons = ["📁", "🎮", "⚡", "🌍", "🔒", "⭐", "🚀", "💎", "🕷️", "🔥"];
    const curIcon = (group && group.icon) || "📁";
    window.Modal.open(`
      <div class="modal-header">
        <div class="modal-title">${isEdit ? window.t("editGroupTitle") : window.t("newGroupTitle")}</div>
        <button class="icon-btn" onclick="Modal.close()">✕</button>
      </div>
      <div class="modal-body">
        <div class="form-field">
          <label class="form-label">${window.t("groupNameLabel")} *</label>
          <input id="grpEdName" class="input" value="${window.FMT.esc((group && group.name) || "")}" placeholder="${window.FMT.esc(window.t("groupNamePlaceholder"))}" />
        </div>
        <div class="form-field">
          <label class="form-label">${window.t("groupIconLabel")}</label>
          <div class="icon-picker-row" id="grpIconPicker">
            ${icons
              .map((ic) => `<button type="button" class="icon-pick-btn ${ic === curIcon ? "active" : ""}" data-gic="${ic}">${ic}</button>`)
              .join("")}
          </div>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" onclick="Modal.close()">${window.t("cancel")}</button>
        <button class="btn btn-primary" id="btnSaveGrp">${window.t("save")}</button>
      </div>
    `);
    let chosenIcon = curIcon;
    document.querySelectorAll("#grpIconPicker .icon-pick-btn").forEach((b) => {
      b.onclick = () => {
        chosenIcon = b.dataset.gic;
        document.querySelectorAll("#grpIconPicker .icon-pick-btn").forEach((x) => x.classList.toggle("active", x === b));
      };
    });
    const nameInp = document.getElementById("grpEdName");
    if (nameInp) nameInp.focus();
    const doSave = async () => {
      const name = (nameInp.value || "").trim();
      if (!name) return window.toast(window.t("errEmptyInput"), "warn");
      try {
        let res;
        if (isEdit) {
          res = await window.API.put(`/api/groups/${group.id}`, { name, icon: chosenIcon });
        } else {
          res = await window.API.post("/api/groups", { name, icon: chosenIcon });
        }
        window.Modal.close();
        window.toast(window.t("settingsSaved"));
        if (onDone) await onDone(res);
      } catch (e) {
        window.toast(window.FMT.translateError(e.message), "error");
      }
    };
    document.getElementById("btnSaveGrp").onclick = doSave;
    nameInp.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); doSave(); } };
  },

  openSmartImport(onDone, opts = {}) {
    const targetSubId = opts && opts.subId ? Number(opts.subId) : null;
    const targetSubName = (opts && opts.subName) || "";
    const targetGroupId = !targetSubId && opts && opts.groupId ? Number(opts.groupId) : null;
    const targetGroupName = (opts && opts.groupName) || "";
    const scoped = Boolean(targetSubId || targetGroupId);
    const title = targetSubId
      ? `${window.t("subAddConfigTitle")}: ${window.FMT.esc(targetSubName)}`
      : targetGroupId
      ? `${window.t("addConfigToGroup")}: ${window.FMT.esc(targetGroupName)}`
      : window.t("importModalTitle");
    const hint = targetSubId ? window.t("subAddConfigHint") : window.t("importModalHint");

    window.Modal.open(`
      <div class="modal-header">
        <div class="modal-title">${title}</div>
        <button class="icon-btn" onclick="Modal.close()">✕</button>
      </div>
      <div class="modal-body">
        <div style="font-size:13px;color:var(--text-secondary)">${hint}</div>
        <textarea id="smartImportText" class="textarea mono" rows="6" placeholder="${scoped ? "vless://uuid@host:443?security=reality...\nvmess://...\ntrojan://...\nanytls://..." : "https://example.com/sub/...\nhapp://add/...\nv2box://...\nssconf://...\nvless://uuid@host:443?security=reality..."}"></textarea>
        <div style="display:flex;gap:8px;align-items:center;justify-content:space-between;flex-wrap:wrap">
          ${scoped ? `
            <button class="btn btn-secondary btn-sm" id="btnSwitchManualForm">${window.ICONS.edit} ${window.t("subManualFormBtn")}</button>
          ` : `
            <label class="form-label" style="display:flex;align-items:center;gap:8px;cursor:pointer">
              <input type="checkbox" id="smartAutoSub" checked />
              <span>${window.currentLang === "fa" ? "تشخیص خودکار لینک اشتراک (URL)" : "Auto-detect Subscription URL"}</span>
            </label>
          `}
          <div style="display:flex;gap:6px">
            <button class="btn btn-secondary btn-sm" id="btnPasteSmart">${window.ICONS.clipboard} ${window.t("pasteBtn")}</button>
            <input type="file" id="importFileInput" accept=".txt,.json,.yaml,.yml,.conf" style="display:none" />
            <button class="btn btn-secondary btn-sm" id="btnPickImportFile">${window.currentLang === "fa" ? "انتخاب فایل..." : "Load from File..."}</button>
          </div>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" onclick="Modal.close()">${window.t("cancel")}</button>
        <button class="btn btn-primary" id="btnRunSmartImport">${window.t("importBtn")}</button>
      </div>
    `);

    const btnForm = document.getElementById("btnSwitchManualForm");
    if (btnForm) {
      btnForm.onclick = () => window.Modals.openConfigEditor(null, onDone, "form", targetSubId, targetGroupId);
    }

    document.getElementById("btnPasteSmart").onclick = async () => {
      try {
        const res = await window.API.get("/api/system/clipboard-read");
        if (res.text) document.getElementById("smartImportText").value = res.text;
        else window.toast(window.t("errEmptyInput"), "warn");
      } catch {}
    };

    const fileInput = document.getElementById("importFileInput");
    document.getElementById("btnPickImportFile").onclick = () => fileInput.click();
    fileInput.onchange = async () => {
      const f = fileInput.files[0];
      if (!f) return;
      document.getElementById("smartImportText").value = await f.text();
    };

    document.getElementById("btnRunSmartImport").onclick = async () => {
      const btn = document.getElementById("btnRunSmartImport");
      const text = document.getElementById("smartImportText").value.trim();
      const autoSubEl = document.getElementById("smartAutoSub");
      const autoSub = scoped ? false : (autoSubEl ? autoSubEl.checked : true);
      if (!text) return window.toast(window.t("errEmptyInput"), "warn");
      const origTxt = btn.textContent;
      btn.disabled = true;
      btn.textContent = window.t("fetching");
      try {
        const payload = { text, auto_detect_sub: autoSub };
        if (targetSubId) payload.sub_id = targetSubId;
        if (targetGroupId) payload.group_id = targetGroupId;
        const res = await window.API.post("/api/configs/import", payload);
        window.Modal.close();
        if (res.type === "subscription") {
          window.toast(`${window.t("toastImportedSubs")}: ${res.subscription.name} (${res.nodes_count})`);
        } else {
          window.toast(`${res.count} ${window.t("toastImportedCfgs")}`);
        }
        if (onDone) await onDone(res);
      } catch (e) {
        window.toast(window.FMT.translateError(e.message), "error", 5500);
      } finally {
        btn.disabled = false;
        btn.textContent = origTxt;
      }
    };
  },

  openSubscriptionEditor(sub, onDone) {
    const isEdit = Boolean(sub);
    const s = sub || {
      name: "",
      url: "",
      user_agent: "HiddifyNext/2.5.7",
      update_interval_hours: 6,
      auto_update: true,
    };
    window.Modal.open(`
      <div class="modal-header">
        <div class="modal-title">${isEdit ? window.t("subEdit") : window.t("addSub")}</div>
        <button class="icon-btn" onclick="Modal.close()">✕</button>
      </div>
      <div class="modal-body">
        <div class="form-grid">
          <div class="form-field full">
            <label class="form-label">${window.t("subUrl")} *</label>
            <div style="display:flex;gap:6px">
              <input id="subEdUrl" class="input ltr" value="${window.FMT.esc(s.url)}" placeholder="https://..." />
              <button class="btn btn-secondary btn-sm" type="button" id="btnPasteSubUrl">${window.ICONS.clipboard} ${window.t("pasteBtn")}</button>
            </div>
          </div>
          <div class="form-field full">
            <label class="form-label">${window.t("subName")}</label>
            <input id="subEdName" class="input" value="${window.FMT.esc(s.name)}" placeholder="${window.t("subNamePlaceholder")}" />
          </div>
          <div class="form-field">
            <label class="form-label">${window.t("subUserAgent")}</label>
            <select id="subEdUa" class="select ltr">
              <option value="HiddifyNext/2.5.7" ${s.user_agent === "HiddifyNext/2.5.7" ? "selected" : ""}>HiddifyNext/2.5.7</option>
              <option value="v2rayN/6.60" ${s.user_agent === "v2rayN/6.60" ? "selected" : ""}>v2rayN/6.60</option>
              <option value="clash-verge/v1.7.7" ${s.user_agent === "clash-verge/v1.7.7" ? "selected" : ""}>clash-verge/v1.7.7</option>
              <option value="HidiRay/1.0" ${s.user_agent === "HidiRay/1.0" ? "selected" : ""}>HidiRay/1.0</option>
            </select>
          </div>
          <div class="form-field">
            <label class="form-label">${window.t("subInterval")}</label>
            <input id="subEdInterval" type="number" min="1" max="168" class="input ltr" value="${s.update_interval_hours || 6}" />
          </div>
          <div class="form-field full" style="flex-direction:row;align-items:center;justify-content:space-between;padding-top:6px">
            <label class="form-label">${window.t("subAutoUpdate")}</label>
            <label class="switch"><input type="checkbox" id="subEdAuto" ${s.auto_update ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" onclick="Modal.close()">${window.t("cancel")}</button>
        <button class="btn btn-primary" id="btnSaveSub">${window.t("save")}</button>
      </div>
    `);

    document.getElementById("btnPasteSubUrl").onclick = async () => {
      try {
        const res = await window.API.get("/api/system/clipboard-read");
        if (res.text) document.getElementById("subEdUrl").value = res.text.trim();
        else window.toast(window.t("errEmptyInput"), "warn");
      } catch {}
    };

    document.getElementById("btnSaveSub").onclick = async () => {
      const btn = document.getElementById("btnSaveSub");
      const payload = {
        url: document.getElementById("subEdUrl").value.trim(),
        name: document.getElementById("subEdName").value.trim(),
        user_agent: document.getElementById("subEdUa").value,
        update_interval_hours: Number(document.getElementById("subEdInterval").value) || 6,
        auto_update: document.getElementById("subEdAuto").checked,
      };
      if (!payload.url) return window.toast(window.t("errEmptyInput"), "warn");
      const origTxt = btn.textContent;
      btn.disabled = true;
      btn.textContent = window.t("fetching");
      try {
        if (isEdit) {
          await window.API.put(`/api/subscriptions/${s.id}`, payload);
          window.toast(window.t("settingsSaved"));
        } else {
          const res = await window.API.post("/api/subscriptions", payload);
          window.toast(`${window.t("toastImportedSubs")}: ${res.subscription.name} (${res.nodes_count})`);
        }
        window.Modal.close();
        if (onDone) await onDone();
      } catch (e) {
        window.toast(window.FMT.translateError(e.message), "error", 6000);
      } finally {
        btn.disabled = false;
        btn.textContent = origTxt;
      }
    };
  },

  openConfigEditor(cfg, onDone, defaultTab = "form", targetSubId = null, targetGroupId = null) {
    const isEdit = Boolean(cfg && cfg.id);
    const c = cfg || {
      name: "",
      protocol: "vless",
      address: "",
      port: 443,
      uuid: "",
      password: "",
      method: "aes-256-gcm",
      encryption: "none",
      flow: "",
      alter_id: 0,
      network: "tcp",
      host: "",
      path: "",
      service_name: "",
      security: "reality",
      sni: "",
      fingerprint: "chrome",
      alpn: "",
      allow_insecure: false,
      pbk: "",
      sid: "",
      spx: "/",
      extra: {},
      raw_outbound: null,
    };
    const extra = c.extra || {};

    window.Modal.open(`
      <div class="modal-header">
        <div class="modal-title">${isEdit ? window.t("editConfigTitle") : window.t("newConfigTitle")}</div>
        <button class="icon-btn" onclick="Modal.close()">✕</button>
      </div>
      <div class="modal-body">
        <div class="segmented" style="align-self:flex-start">
          <button class="seg-btn ${defaultTab === "form" ? "active" : ""}" id="edTabForm">${window.t("tabForm")}</button>
          <button class="seg-btn ${defaultTab === "json" ? "active" : ""}" id="edTabJson">${window.t("tabRawJson")}</button>
        </div>

        <div id="edPaneForm" style="display:${defaultTab === "form" ? "block" : "none"}">
          <div class="form-grid">
            <div class="form-field">
              <label class="form-label">${window.t("fieldName")}</label>
              <input id="cfName" class="input" value="${window.FMT.esc(c.name)}" placeholder="My Fast Server" />
            </div>
            <div class="form-field">
              <label class="form-label">${window.t("fieldProto")}</label>
              <select id="cfProto" class="select ltr">
                ${["vless", "vmess", "trojan", "shadowsocks", "hysteria2", "tuic", "anytls", "wireguard", "socks"]
                  .map((p) => `<option value="${p}" ${c.protocol === p ? "selected" : ""}>${p.toUpperCase()}</option>`)
                  .join("")}
              </select>
            </div>
            <div class="form-field">
              <label class="form-label">${window.t("fieldAddress")} *</label>
              <input id="cfAddr" class="input ltr" value="${window.FMT.esc(c.address)}" placeholder="example.com" />
            </div>
            <div class="form-field">
              <label class="form-label">${window.t("fieldPort")} *</label>
              <input id="cfPort" type="number" class="input ltr" value="${c.port || 443}" />
            </div>

            <div class="form-field proto-f f-uuid">
              <label class="form-label">${window.t("fieldUuid")}</label>
              <input id="cfUuid" class="input mono" value="${window.FMT.esc(c.uuid)}" />
            </div>
            <div class="form-field proto-f f-pass">
              <label class="form-label">${window.t("fieldPassword")}</label>
              <input id="cfPass" class="input mono" value="${window.FMT.esc(c.password)}" />
            </div>
            <div class="form-field proto-f f-method">
              <label class="form-label">${window.t("fieldMethod")}</label>
              <input id="cfMethod" class="input ltr" value="${window.FMT.esc(c.method || "aes-256-gcm")}" placeholder="aes-256-gcm / chacha20-ietf-poly1305" />
            </div>
            <div class="form-field proto-f f-enc">
              <label class="form-label">${window.t("fieldEncryption")}</label>
              <input id="cfEnc" class="input ltr" value="${window.FMT.esc(c.encryption || "none")}" />
            </div>
            <div class="form-field proto-f f-flow">
              <label class="form-label">${window.t("fieldFlow")}</label>
              <input id="cfFlow" class="input ltr" value="${window.FMT.esc(c.flow)}" placeholder="xtls-rprx-vision" />
            </div>

            <div class="form-field proto-f f-stream">
              <label class="form-label">${window.t("fieldNetwork")}</label>
              <select id="cfNet" class="select ltr">
                ${["tcp", "ws", "grpc", "xhttp", "httpupgrade", "h2"].map((n) => `<option value="${n}" ${c.network === n ? "selected" : ""}>${n}</option>`).join("")}
              </select>
            </div>
            <div class="form-field proto-f f-stream">
              <label class="form-label">${window.t("fieldSecurity")}</label>
              <select id="cfSec" class="select ltr">
                ${["none", "tls", "reality"].map((sec) => `<option value="${sec}" ${c.security === sec ? "selected" : ""}>${sec}</option>`).join("")}
              </select>
            </div>

            <div class="form-field proto-f f-tls">
              <label class="form-label">${window.t("fieldSni")}</label>
              <input id="cfSni" class="input ltr" value="${window.FMT.esc(c.sni)}" />
            </div>
            <div class="form-field proto-f f-tls">
              <label class="form-label">${window.t("fieldFp")}</label>
              <input id="cfFp" class="input ltr" value="${window.FMT.esc(c.fingerprint)}" placeholder="chrome / firefox / safari" />
            </div>
            <div class="form-field proto-f f-tls">
              <label class="form-label">${window.t("fieldAlpn")}</label>
              <input id="cfAlpn" class="input ltr" value="${window.FMT.esc(c.alpn)}" placeholder="h2,http/1.1" />
            </div>
            <div class="form-field proto-f f-stream">
              <label class="form-label">${window.t("fieldHost")}</label>
              <input id="cfHost" class="input ltr" value="${window.FMT.esc(c.host)}" />
            </div>
            <div class="form-field proto-f f-stream">
              <label class="form-label">${window.t("fieldPath")}</label>
              <input id="cfPath" class="input ltr" value="${window.FMT.esc(c.path)}" placeholder="/" />
            </div>
            <div class="form-field proto-f f-stream">
              <label class="form-label">${window.t("fieldServiceName")}</label>
              <input id="cfSvc" class="input ltr" value="${window.FMT.esc(c.service_name)}" />
            </div>

            <div class="form-field proto-f f-reality">
              <label class="form-label">${window.t("fieldPbk")}</label>
              <input id="cfPbk" class="input mono" value="${window.FMT.esc(c.pbk)}" />
            </div>
            <div class="form-field proto-f f-reality">
              <label class="form-label">${window.t("fieldSid")}</label>
              <input id="cfSid" class="input mono" value="${window.FMT.esc(c.sid)}" />
            </div>
            <div class="form-field proto-f f-reality">
              <label class="form-label">${window.t("fieldSpx")}</label>
              <input id="cfSpx" class="input ltr" value="${window.FMT.esc(c.spx)}" />
            </div>

            <div class="form-field proto-f f-hy2">
              <label class="form-label">${window.t("fieldObfs")}</label>
              <input id="cfObfs" class="input ltr" value="${window.FMT.esc(extra.obfs || "")}" placeholder="salamander" />
            </div>
            <div class="form-field proto-f f-hy2">
              <label class="form-label">${window.t("fieldObfsPass")}</label>
              <input id="cfObfsPass" class="input mono" value="${window.FMT.esc(extra.obfs_password || "")}" />
            </div>

            <div class="form-field proto-f f-wg">
              <label class="form-label">${window.t("fieldWgPubKey")}</label>
              <input id="cfWgPub" class="input mono" value="${window.FMT.esc(extra.public_key || "")}" />
            </div>
            <div class="form-field proto-f f-wg">
              <label class="form-label">${window.t("fieldWgLocalAddr")}</label>
              <input id="cfWgAddr" class="input ltr" value="${window.FMT.esc(extra.local_address || "172.16.0.2/32")}" />
            </div>

            <div class="form-field full" style="flex-direction:row;align-items:center;justify-content:space-between;padding-top:4px">
              <label class="form-label">${window.t("fieldAllowInsecure")}</label>
              <label class="switch"><input type="checkbox" id="cfInsecure" ${c.allow_insecure ? "checked" : ""}><span class="switch-slider"></span></label>
            </div>
          </div>
        </div>

        <div id="edPaneJson" style="display:${defaultTab === "json" ? "block" : "none"}">
          <div style="font-size:12px;color:var(--text-secondary);margin-bottom:8px">
            ${window.currentLang === "fa" ? "می‌توانید Outbound خام Xray یا sing-box را مستقیماً به صورت JSON وارد یا ویرایش کنید (اختیاری):" : "Optionally provide a raw Xray or sing-box Outbound JSON object:"}
          </div>
          <textarea id="cfRawJson" class="textarea mono" rows="13" placeholder="{ ... }">${c.raw_outbound ? window.FMT.esc(JSON.stringify(c.raw_outbound, null, 2)) : ""}</textarea>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" onclick="Modal.close()">${window.t("cancel")}</button>
        <button class="btn btn-primary" id="btnSaveCfg">${window.t("save")}</button>
      </div>
    `, "modal-lg");

    const updateVisibility = () => {
      const p = document.getElementById("cfProto").value;
      const sec = document.getElementById("cfSec").value;
      const show = (sel, cond) => document.querySelectorAll(sel).forEach((el) => (el.style.display = cond ? "flex" : "none"));
      show(".f-uuid", ["vless", "vmess", "tuic", "socks"].includes(p));
      show(".f-pass", ["trojan", "shadowsocks", "hysteria2", "tuic", "anytls", "wireguard", "socks"].includes(p));
      show(".f-method", p === "shadowsocks");
      show(".f-enc", ["vless", "vmess"].includes(p));
      show(".f-flow", p === "vless");
      show(".f-stream", ["vless", "vmess", "trojan"].includes(p));
      show(".f-tls", ["vless", "vmess", "trojan", "hysteria2", "tuic", "anytls"].includes(p));
      show(".f-reality", ["vless", "trojan"].includes(p) && sec === "reality");
      show(".f-hy2", p === "hysteria2");
      show(".f-wg", p === "wireguard");
    };
    updateVisibility();
    document.getElementById("cfProto").onchange = updateVisibility;
    document.getElementById("cfSec").onchange = updateVisibility;

    document.getElementById("edTabForm").onclick = () => {
      document.getElementById("edTabForm").classList.add("active");
      document.getElementById("edTabJson").classList.remove("active");
      document.getElementById("edPaneForm").style.display = "block";
      document.getElementById("edPaneJson").style.display = "none";
    };
    document.getElementById("edTabJson").onclick = () => {
      document.getElementById("edTabJson").classList.add("active");
      document.getElementById("edTabForm").classList.remove("active");
      document.getElementById("edPaneForm").style.display = "none";
      document.getElementById("edPaneJson").style.display = "block";
    };

    document.getElementById("btnSaveCfg").onclick = async () => {
      const proto = document.getElementById("cfProto").value;
      const addr = document.getElementById("cfAddr").value.trim();
      const port = Number(document.getElementById("cfPort").value) || 443;
      if (!addr) return window.toast(window.t("errEmptyInput"), "warn");

      let rawOutbound = null;
      const rawTxt = document.getElementById("cfRawJson").value.trim();
      if (rawTxt) {
        try {
          rawOutbound = JSON.parse(rawTxt);
        } catch (err) {
          return window.toast(`Invalid JSON: ${err.message}`, "error");
        }
      }

      const newExtra = Object.assign({}, extra);
      if (proto === "hysteria2") {
        newExtra.obfs = document.getElementById("cfObfs").value.trim();
        newExtra.obfs_password = document.getElementById("cfObfsPass").value.trim();
      } else if (proto === "wireguard") {
        newExtra.private_key = document.getElementById("cfPass").value.trim();
        newExtra.public_key = document.getElementById("cfWgPub").value.trim();
        newExtra.local_address = document.getElementById("cfWgAddr").value.trim() || "172.16.0.2/32";
      }

      const payload = {
        name: document.getElementById("cfName").value.trim() || `${proto.toUpperCase()} ${addr}`,
        protocol: proto,
        address: addr,
        port,
        uuid: document.getElementById("cfUuid").value.trim(),
        password: document.getElementById("cfPass").value.trim(),
        method: document.getElementById("cfMethod").value.trim(),
        encryption: document.getElementById("cfEnc").value.trim(),
        flow: document.getElementById("cfFlow").value.trim(),
        network: document.getElementById("cfNet").value,
        security: document.getElementById("cfSec").value,
        sni: document.getElementById("cfSni").value.trim(),
        fingerprint: document.getElementById("cfFp").value.trim(),
        alpn: document.getElementById("cfAlpn").value.trim(),
        host: document.getElementById("cfHost").value.trim(),
        path: document.getElementById("cfPath").value.trim(),
        service_name: document.getElementById("cfSvc").value.trim(),
        pbk: document.getElementById("cfPbk").value.trim(),
        sid: document.getElementById("cfSid").value.trim(),
        spx: document.getElementById("cfSpx").value.trim(),
        allow_insecure: document.getElementById("cfInsecure").checked,
        extra: newExtra,
        raw_outbound: rawOutbound,
      };

      try {
        if (isEdit) {
          await window.API.put(`/api/configs/${c.id}`, payload);
        } else {
          payload.sub_id = targetSubId ? Number(targetSubId) : null;
          payload.group_id = (!targetSubId && targetGroupId) ? Number(targetGroupId) : null;
          payload.is_manual = true;
          await window.API.post("/api/configs", payload);
        }
        window.Modal.close();
        window.toast(window.t("settingsSaved"));
        if (onDone) await onDone();
      } catch (e) {
        window.toast(window.FMT.translateError(e.message), "error");
      }
    };
  },

  async openQrModal(endpoint, title) {
    try {
      const data = await window.API.get(endpoint);
      window.Modal.open(`
        <div class="modal-header">
          <div class="modal-title">${window.FMT.esc(title || window.t("qrTitle"))}</div>
          <button class="icon-btn" onclick="Modal.close()">✕</button>
        </div>
        <div class="modal-body" style="align-items:center">
          <div style="background:#fff;padding:12px;border-radius:14px">
            <img src="${data.qr}" alt="QR Code" style="width:230px;height:230px;display:block" />
          </div>
          <textarea class="textarea mono" rows="3" readonly>${window.FMT.esc(data.uri)}</textarea>
        </div>
        <div class="modal-footer">
          <button class="btn btn-primary" id="btnCopyQrUri">${window.t("copy")}</button>
          <button class="btn btn-secondary" onclick="Modal.close()">${window.t("close")}</button>
        </div>
      `);
      document.getElementById("btnCopyQrUri").onclick = () => window.copyText(data.uri);
    } catch (e) {
      window.toast(e.message, "error");
    }
  },

  async openCoreJsonPreview(configId) {
    const load = async (forcedCore = "") => {
      try {
        const res = await window.API.post(`/api/configs/${configId}/preview-json`, { core: forcedCore });
        const pretty = JSON.stringify(res.config, null, 2);
        window.Modal.open(`
          <div class="modal-header">
            <div class="modal-title">${window.t("ctxPreviewCore")} — <span class="badge proto-vless">${res.core}</span></div>
            <button class="icon-btn" onclick="Modal.close()">✕</button>
          </div>
          <div class="modal-body">
            <div style="display:flex;gap:8px;align-items:center">
              <button class="btn btn-sm ${res.core === "xray" ? "btn-primary" : "btn-secondary"}" id="pvXray">Xray-core JSON</button>
              <button class="btn btn-sm ${res.core === "sing-box" ? "btn-primary" : "btn-secondary"}" id="pvSb">sing-box JSON</button>
            </div>
            <pre class="code-block">${window.FMT.esc(pretty)}</pre>
          </div>
          <div class="modal-footer">
            <button class="btn btn-primary" id="btnCopyPv">${window.t("copy")}</button>
            <button class="btn btn-secondary" onclick="Modal.close()">${window.t("close")}</button>
          </div>
        `, "modal-lg");
        document.getElementById("pvXray").onclick = () => load("xray");
        document.getElementById("pvSb").onclick = () => load("sing-box");
        document.getElementById("btnCopyPv").onclick = () => window.copyText(pretty);
      } catch (e) {
        window.toast(e.message, "error");
      }
    };
    await load();
  },
};
