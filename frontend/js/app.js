/* HidiRay Main Frontend Controller — Hiddify Elegance × v2rayN Precision */

(function () {
  const THEME_LIST = [
    { id: "midnight", key: "themeMidnight", c1: "#0b1020", c2: "#60a5fa", c3: "#3b82f6", glow: "rgba(59,130,246,0.6)" },
    { id: "cyber_neon", key: "themeCyberNeon", c1: "#0d0f14", c2: "#19f5c2", c3: "#f43f8e", glow: "rgba(25,245,194,0.65)" },
    { id: "volcanic", key: "themeVolcanic", c1: "#0f0e11", c2: "#f59e0b", c3: "#ea580c", glow: "rgba(245,158,11,0.65)" },
    { id: "venom", key: "themeVenom", c1: "#090610", c2: "#f8fafc", c3: "#ff2e63", glow: "rgba(255,46,99,0.72)", isVenom: true },
    { id: "neon", key: "themeNeon", c1: "#0a0a0f", c2: "#06b6d4", c3: "#a855f7", glow: "rgba(168,85,247,0.65)" },
    { id: "emerald", key: "themeEmerald", c1: "#0c1512", c2: "#34d399", c3: "#10b981", glow: "rgba(16,185,129,0.6)" },
    { id: "galaxy", key: "themeGalaxy", c1: "#f472b6", c2: "#c7d2fe", c3: "#818cf8", glow: "rgba(129,140,248,0.6)" },
    { id: "amoled", key: "themeAmoled", c1: "#000000", c2: "#2dd4bf", c3: "#0f172a", glow: "rgba(45,212,191,0.62)", isAmoled: true },
    { id: "cloud", key: "themeCloud", c1: "#2563eb", c2: "#ffffff", c3: "#0ea5e9", glow: "rgba(37,99,235,0.48)", isLight: true },
  ];

  // Auto-migrate legacy duplicate theme IDs cleanly
  const THEME_ALIAS = {
    dark: "emerald",
    matrix: "emerald",
    cyber: "cyber_neon",
    ocean: "midnight",
    nord: "midnight",
    light: "cloud",
    sunset: "volcanic",
    sunset_vpn: "volcanic",
  };

  const S = {
    view: "home",
    version: "2.5.2",
    author: "DarkManix",
    github: "https://github.com/darkmanix138-stack/hidiray",
    updateInfo: { checked: false, has_update: false, latest_version: "2.5.2", download_url: "", release_url: "" },
    updateDl: { status: "idle", percent: 0, downloaded_bytes: 0, total_bytes: 0, speed_bps: 0, version: "", error: "" },
    healthBusy: false,
    healthInfo: null,
    builtinPings: {},
    psiphonRegions: [
      { code: "", flag: "⚡", name_fa: "خودکار • سریع‌ترین", name_en: "Auto • Fastest" },
      { code: "DE", flag: "🇩🇪", name_fa: "آلمان", name_en: "Germany" },
      { code: "NL", flag: "🇳🇱", name_fa: "هلند", name_en: "Netherlands" },
      { code: "US", flag: "🇺🇸", name_fa: "آمریکا", name_en: "United States" },
      { code: "GB", flag: "🇬🇧", name_fa: "انگلیس", name_en: "United Kingdom" },
      { code: "CA", flag: "🇨🇦", name_fa: "کانادا", name_en: "Canada" },
      { code: "FR", flag: "🇫🇷", name_fa: "فرانسه", name_en: "France" },
      { code: "SE", flag: "🇸🇪", name_fa: "سوئد", name_en: "Sweden" },
      { code: "CH", flag: "🇨🇭", name_fa: "سوئیس", name_en: "Switzerland" },
      { code: "ES", flag: "🇪🇸", name_fa: "اسپانیا", name_en: "Spain" },
      { code: "SG", flag: "🇸🇬", name_fa: "سنگاپور", name_en: "Singapore" },
      { code: "JP", flag: "🇯🇵", name_fa: "ژاپن", name_en: "Japan" },
      { code: "PL", flag: "🇵🇱", name_fa: "لهستان", name_en: "Poland" },
      { code: "IT", flag: "🇮🇹", name_fa: "ایتالیا", name_en: "Italy" },
      { code: "AT", flag: "🇦🇹", name_fa: "اتریش", name_en: "Austria" },
      { code: "FI", flag: "🇫🇮", name_fa: "فنلاند", name_en: "Finland" },
      { code: "NO", flag: "🇳🇴", name_fa: "نروژ", name_en: "Norway" },
      { code: "BE", flag: "🇧🇪", name_fa: "بلژیک", name_en: "Belgium" },
      { code: "DK", flag: "🇩🇰", name_fa: "دانمارک", name_en: "Denmark" },
      { code: "IE", flag: "🇮🇪", name_fa: "ایرلند", name_en: "Ireland" },
      { code: "CZ", flag: "🇨🇿", name_fa: "چک", name_en: "Czechia" },
      { code: "RO", flag: "🇷🇴", name_fa: "رومانی", name_en: "Romania" },
      { code: "RS", flag: "🇷🇸", name_fa: "صربستان", name_en: "Serbia" },
      { code: "LT", flag: "🇱🇹", name_fa: "لیتوانی", name_en: "Lithuania" },
      { code: "IN", flag: "🇮🇳", name_fa: "هند", name_en: "India" },
      { code: "AU", flag: "🇦🇺", name_fa: "استرالیا", name_en: "Australia" },
      { code: "BR", flag: "🇧🇷", name_fa: "برزیل", name_en: "Brazil" },
    ],
    updateDismissed: false,
    checkingUpdate: false,
    state: { status: "disconnected", proxy_mode: "system", active_builtin_mode: "", uptime: 0, up_speed: 0, down_speed: 0, total_up: 0, total_down: 0 },
    settings: {},
    subscriptions: [],
    groups: [],
    configs: [],
    routing_rules: [],
    cores: { xray: {}, "sing-box": {}, geo: {} },
    logs: [],
    activeConfigJson: null,

    // View-local state (Strictly separated: 'single' OR 'grp:<id>' OR 'sub:<id>' — never mixed!)
    cfgTab: "single",
    homeGroupId: null,
    homeSearch: "",
    cfgSearch: "",
    cfgProto: "all",
    cfgSort: "tcp",
    selectedIds: new Set(),
    expandedSubIds: new Set(),
    bypassFilter: "all", // "all" | "app" | "link"
    logFilter: "ALL",
    logSearch: "",
    logAutoScroll: true,
    ipInfo: null,
    ipLoading: false,
    activePingMs: null,
    testingBusy: false,
    pingProgress: { active: false, done: 0, total: 0, passed: 0, kind: "tcp" },
    findingBest: false,
    speedtest: {
      running: false, phase: "idle", progress: 0,
      ping_ms: 0, jitter_ms: 0, down_mbps: 0.0, up_mbps: 0.0,
      via_proxy: false, error: "",
    },
    corePollTimer: null,
    uptimeTimer: null,
    chart: new window.TrafficChart(48),
  };

  /* ------------------------------------------------------------------
     Boot & SSE
     ------------------------------------------------------------------ */

  async function init() {
    window.hydrateIcons(document);
    if (window.__INIT_LANG) window.applyLanguage(window.__INIT_LANG);
    if (window.__INIT_THEME) applyTheme(window.__INIT_THEME);
    const appEl = document.getElementById("app");
    if (appEl) appEl.style.opacity = "1";
    const bgCanvas = document.getElementById("bg3dCanvas");
    if (bgCanvas && window.BG3D) window.BG3D.mount(bgCanvas);
    bindGlobalChrome();
    await reloadBootstrap();
    connectSSE();
    startLocalTicker();
  }

  async function reloadBootstrap() {
    const data = await window.API.get("/api/bootstrap");
    S.version = data.version || S.version;
    S.author = data.author || S.author;
    S.github = data.github || S.github;
    S.updateInfo = data.update || S.updateInfo;
    S.updateDl = data.update_download || S.updateDl;
    S.state = data.state || S.state;
    S.settings = data.settings || {};
    S.subscriptions = data.subscriptions || [];
    S.groups = data.groups || [];
    S.configs = data.configs || [];
    S.routing_rules = data.routing_rules || [];
    S.cores = data.cores || S.cores;
    if (Array.isArray(data.psiphon_regions) && data.psiphon_regions.length) {
      S.psiphonRegions = data.psiphon_regions;
    }
    S.logs = data.logs || [];

    applyTheme(S.settings.theme || "dark");
    applyLiteMode(Boolean(S.settings.lite_mode));
    window.applyLanguage(S.settings.language || "fa");
    applyTheme(S.settings.theme || "dark");
    updateChromeStatus();
    renderUpdateBanner();
    renderCurrentView();
    ensureCorePollingIfDownloading();
  }

  function connectSSE() {
    const es = new EventSource("/api/events");

    es.addEventListener("state", (ev) => {
      try {
        const prev = S.state.status;
        S.state = JSON.parse(ev.data);
        if (S.state.status !== "connected") {
          S.chart.reset();
          S.activePingMs = null;
        } else if (prev !== "connected") {
          // Auto-check external IP + flag & active real tunnel ping after handshake warms up
          setTimeout(() => {
            if (S.state.status === "connected") {
              runIpCheck(true);
              window.API.post("/api/test/active", {}).then((res) => {
                S.activePingMs = res.delay;
                if (res.id > 0 && res.delay > 0) {
                  const c = S.configs.find((x) => x.id === res.id);
                  if (c) c.real_delay = res.delay;
                }
                const slot = document.getElementById("homeActivePing");
                if (slot) {
                  slot.innerHTML = res.delay > 0 ? `${res.delay} ms` : window.FMT.pingHtml(res.delay);
                }
              }).catch(() => {});
            }
          }, 1600);
        }
        updateChromeStatus();
        if (S.view === "home" || S.view === "configs" || S.view === "subscriptions" || S.view === "cores") {
          renderCurrentView();
        }
      } catch {}
    });

    es.addEventListener("traffic", (ev) => {
      try {
        const d = JSON.parse(ev.data);
        S.state.up_speed = d.up_speed || 0;
        S.state.down_speed = d.down_speed || 0;
        S.state.total_up = d.total_up || 0;
        S.state.total_down = d.total_down || 0;
        S.state.uptime = d.uptime || S.state.uptime;
        S.chart.push(S.state.down_speed, S.state.up_speed);
        updateLiveTelemetryDOM();
      } catch {}
    });

    es.addEventListener("log", (ev) => {
      try {
        const entry = JSON.parse(ev.data);
        S.logs.push(entry);
        if (S.logs.length > 500) S.logs.shift();
        if (S.view === "logs") appendLogLineDOM(entry);
      } catch {}
    });

    es.addEventListener("logs_cleared", () => {
      S.logs = [];
      if (S.view === "logs") renderLogs();
    });

    es.addEventListener("ping", (ev) => {
      try {
        const d = JSON.parse(ev.data);
        const cfg = S.configs.find((c) => c.id === d.id);
        if (cfg) {
          if (d.kind === "tcp") cfg.tcp_ping = d.value;
          else cfg.real_delay = d.value;
          const cell = document.querySelector(`[data-ping-${d.kind}="${d.id}"]`);
          if (cell) cell.innerHTML = window.FMT.pingHtml(d.value);
        }
        if (d.total) {
          S.pingProgress = {
            active: true,
            done: d.done || 0,
            total: d.total || 0,
            passed: d.passed || 0,
            kind: d.kind || "tcp",
          };
          updatePingProgressDOM();
        }
      } catch {}
    });

    es.addEventListener("ping_done", (ev) => {
      S.testingBusy = false;
      S.pingProgress.active = false;
      let extra = "";
      try {
        const d = JSON.parse(ev.data);
        S.cfgSort = d.kind === "real" ? "real" : "tcp";
        if (d.count) extra = ` — ${d.passed || 0}/${d.count} ${window.t("pingPassed")}`;
      } catch {
        S.cfgSort = "tcp";
      }
      window.toast(`${window.t("toastPingDone")}${extra}`);
      if (S.view === "configs" || S.view === "subscriptions" || S.view === "home") renderCurrentView();
    });

    es.addEventListener("geo", (ev) => {
      try {
        const d = JSON.parse(ev.data);
        const cfg = S.configs.find((c) => c.id === d.id);
        if (cfg) {
          cfg.country_code = d.country_code || cfg.country_code;
          cfg.resolved_ip = d.resolved_ip || cfg.resolved_ip;
          const cell = document.querySelector(`[data-geo-cell="${d.id}"]`);
          if (cell) cell.innerHTML = window.Flags.svg(cfg, "sm");
        }
      } catch {}
    });

    es.addEventListener("geo_done", () => {
      if (S.view === "home") renderHome();
    });

    es.addEventListener("speedtest", (ev) => {
      try {
        S.speedtest = JSON.parse(ev.data);
        updateSpeedTestDOM();
      } catch {}
    });

    es.addEventListener("cores", (ev) => {
      try {
        S.cores = JSON.parse(ev.data);
        updateChromeStatus();
        if (S.view === "cores" || S.view === "home") renderCurrentView();
      } catch {}
    });

    es.addEventListener("refresh", async () => {
      await refreshLists();
    });

    es.addEventListener("update", (ev) => {
      try {
        S.updateInfo = JSON.parse(ev.data);
        renderUpdateBanner();
        if (S.view === "settings") renderSettings();
      } catch {}
    });

    es.addEventListener("update_progress", (ev) => {
      try {
        S.updateDl = JSON.parse(ev.data);
        if (S.updateDl.status === "downloading" || S.updateDl.status === "installing" || S.updateDl.status === "ready") {
          S.updateDismissed = false;
        }
        renderUpdateBanner();
        if (S.view === "settings") renderSettings();
        if (S.updateDl.status === "error" && S.updateDl.error) {
          window.toast(S.updateDl.error, "error", 5000);
        }
      } catch {}
    });

    es.onerror = () => {
      // Browser EventSource reconnects automatically
    };
  }

  async function refreshLists() {
    const [subs, groups, cfgs, settings, rules] = await Promise.all([
      window.API.get("/api/subscriptions"),
      window.API.get("/api/groups"),
      window.API.get("/api/configs"),
      window.API.get("/api/settings"),
      window.API.get("/api/routing"),
    ]);
    S.subscriptions = subs;
    S.groups = groups;
    S.configs = cfgs;
    S.settings = settings;
    S.routing_rules = rules;
    updateChromeStatus();
    renderCurrentView();
  }

  function renderUpdateBanner() {
    const banner = document.getElementById("updateBanner");
    const msg = document.getElementById("updateBannerMsg");
    const btn = document.getElementById("btnBannerUpdateNow");
    const progWrap = document.getElementById("updateProgressWrap");
    const progFill = document.getElementById("updateProgressFill");
    const progMeta = document.getElementById("updateProgressMeta");
    if (!banner || !msg) return;
    const info = S.updateInfo || {};
    const dl = S.updateDl || { status: "idle", percent: 0 };
    const activeDl = dl.status === "downloading" || dl.status === "ready" || dl.status === "installing";
    if ((info.has_update || activeDl) && !S.updateDismissed) {
      if (dl.status === "downloading") {
        msg.textContent = `⬇️ ${window.t("updateDownloading")} v${dl.version || info.latest_version}...`;
        if (btn) { btn.disabled = true; btn.textContent = `${dl.percent || 0}%`; }
        if (progWrap) progWrap.classList.remove("hidden");
        if (progFill) progFill.style.width = `${Math.max(2, Math.min(100, dl.percent || 0))}%`;
        if (progMeta) {
          const doneStr = window.FMT.bytes(dl.downloaded_bytes || 0);
          const totStr = dl.total_bytes ? ` / ${window.FMT.bytes(dl.total_bytes)}` : "";
          progMeta.textContent = `${dl.percent || 0}% • ${doneStr}${totStr}`;
        }
      } else if (dl.status === "installing") {
        msg.textContent = `⚙️ ${window.t("updateInstalling")}`;
        if (btn) { btn.disabled = true; btn.textContent = "⏳"; }
        if (progWrap) progWrap.classList.remove("hidden");
        if (progFill) progFill.style.width = "100%";
        if (progMeta) progMeta.textContent = "100%";
      } else if (dl.status === "ready") {
        msg.textContent = `✅ v${dl.version || info.latest_version} — ${window.t("updateReadyBtn")}`;
        if (btn) { btn.disabled = false; btn.textContent = window.t("updateReadyBtn"); }
        if (progWrap) progWrap.classList.remove("hidden");
        if (progFill) progFill.style.width = "100%";
        if (progMeta) progMeta.textContent = "100%";
      } else {
        msg.textContent = `🚀 ${window.t("updateAvailable")}: v${info.latest_version}`;
        if (btn) { btn.disabled = false; btn.textContent = window.t("updateBtn"); }
        if (progWrap) progWrap.classList.add("hidden");
      }
      banner.classList.remove("hidden");
    } else {
      banner.classList.add("hidden");
    }
  }

  async function startInAppUpdate() {
    try {
      const dl = S.updateDl || {};
      if (dl.status === "downloading" || dl.status === "installing") return;
      if (dl.status === "ready" && dl.file_path) {
        await window.API.post("/api/update/install", {});
        return;
      }
      S.updateDismissed = false;
      const st = await window.API.post("/api/update/download", { auto_install: true });
      S.updateDl = st;
      renderUpdateBanner();
      if (S.view === "settings") renderSettings();
    } catch (e) {
      window.toast(e.message || window.t("updateCheckFailed"), "error", 5000);
    }
  }

  async function runHealthCheck() {
    if (S.healthBusy) return;
    S.healthBusy = true;
    if (S.view === "home") renderHome();
    try {
      const res = await window.API.post("/api/test/health", {});
      S.healthInfo = res;
      if (res.builtin_pings) S.builtinPings = res.builtin_pings;
      if (res.via_proxy) {
        S.activePingMs = res.ping_ms;
        if (res.ip) {
          S.ipInfo = {
            ok: true,
            ip: res.ip,
            country: res.country,
            country_code: res.country_code,
            city: res.city,
            isp: res.isp,
            via_proxy: true,
          };
        }
        if (res.healthy) {
          const loc = res.country_code ? ` • ${res.country_code}` : "";
          window.toast(`✅ ${window.t("healthOk")} • ${res.ping_ms} ms${loc}`);
        } else {
          window.toast(`❌ ${window.t("healthBad")}`, "error", 4000);
        }
      } else if (res.healthy) {
        window.toast(`✅ ${window.t("healthGatewaysOk")} • ${res.ping_ms} ms`);
      } else {
        window.toast(`❌ ${window.t("healthBad")}`, "warn", 4000);
      }
    } catch (e) {
      window.toast(e.message || window.t("healthBad"), "error", 4000);
    } finally {
      S.healthBusy = false;
      if (S.view === "home") renderHome();
    }
  }

  async function runUpdateCheck(manual = false) {
    if (S.checkingUpdate) return;
    S.checkingUpdate = true;
    if (S.view === "settings") renderSettings();
    try {
      const info = await window.API.post("/api/update/check", {});
      S.updateInfo = info;
      if (info.has_update) {
        S.updateDismissed = false;
        renderUpdateBanner();
        if (manual) window.toast(`🚀 ${window.t("updateAvailable")}: v${info.latest_version}`);
      } else if (info.error) {
        if (manual) window.toast(window.t("updateCheckFailed"), "warn", 4000);
      } else if (manual) {
        window.toast(`✓ ${window.t("upToDate")} • v${info.current_version || S.version}`);
      }
    } catch {
      if (manual) window.toast(window.t("updateCheckFailed"), "warn", 4000);
    } finally {
      S.checkingUpdate = false;
      if (S.view === "settings") renderSettings();
    }
  }

  function startLocalTicker() {
    if (S.uptimeTimer) clearInterval(S.uptimeTimer);
    S.uptimeTimer = setInterval(() => {
      if (S.state.status === "connected") {
        S.state.uptime = (S.state.uptime || 0) + 1;
        const el = document.getElementById("heroTimer");
        if (el) el.textContent = window.FMT.duration(S.state.uptime);
      }
    }, 1000);
  }

  function ensureCorePollingIfDownloading() {
    const busy =
      S.cores.xray?.download?.downloading ||
      S.cores["sing-box"]?.download?.downloading ||
      S.cores.geo?.download?.downloading;
    if (busy && !S.corePollTimer) {
      S.corePollTimer = setInterval(async () => {
        try {
          S.cores = await window.API.get("/api/cores");
          updateChromeStatus();
          if (S.view === "cores") renderCores();
          const still =
            S.cores.xray?.download?.downloading ||
            S.cores["sing-box"]?.download?.downloading ||
            S.cores.geo?.download?.downloading;
          if (!still) {
            clearInterval(S.corePollTimer);
            S.corePollTimer = null;
          }
        } catch {}
      }, 900);
    }
  }

  /* ------------------------------------------------------------------
     Global Chrome, Theme, Language & Shortcuts
     ------------------------------------------------------------------ */

  function applyTheme(theme) {
    const resolved = THEME_ALIAS[theme] || theme;
    const tm = THEME_LIST.find((t) => t.id === resolved) || THEME_LIST[0];
    const valid = tm.id;
    document.documentElement.setAttribute("data-theme", valid);
    if (window.BG3D) window.BG3D.setTheme(valid);
    document.querySelectorAll("#themeSwatches .orb-slot").forEach((slot) => {
      slot.classList.toggle("active", slot.getAttribute("data-theme-pick") === valid);
    });
    const orbInner = document.getElementById("activeOrbInner");
    if (orbInner) {
      orbInner.style.setProperty("--sw1", tm.c2);
      orbInner.style.setProperty("--sw3", tm.c3);
      orbInner.style.setProperty("--sw2", tm.c1);
      orbInner.style.setProperty("--swglow", tm.glow || "var(--accent-glow)");
    }
    const orbLabel = document.getElementById("activeThemeLabel");
    if (orbLabel) orbLabel.textContent = window.t(tm.key);
    S.chart.draw();
  }

  function applyLiteMode(enabled) {
    const on = Boolean(enabled);
    document.documentElement.classList.toggle("lite-mode", on);
    if (window.BG3D && typeof window.BG3D.setLiteMode === "function") {
      window.BG3D.setLiteMode(on);
    }
  }

  function openDrawer() {
    const sb = document.getElementById("appSidebar");
    const bd = document.getElementById("sidebarBackdrop");
    if (sb) sb.classList.add("open");
    if (bd) bd.classList.add("open");
  }

  function closeDrawer() {
    const sb = document.getElementById("appSidebar");
    const bd = document.getElementById("sidebarBackdrop");
    const menu = document.getElementById("themeOrbMenu");
    if (sb) sb.classList.remove("open");
    if (bd) bd.classList.remove("open");
    if (menu) menu.classList.add("hidden");
  }

  function toggleDrawer() {
    const sb = document.getElementById("appSidebar");
    if (sb && sb.classList.contains("open")) closeDrawer();
    else openDrawer();
  }

  async function selectTheme(themeId) {
    S.settings.theme = themeId;
    applyTheme(themeId);
    const menu = document.getElementById("themeOrbMenu");
    if (menu) menu.classList.add("hidden");
    if (S.view === "settings") renderSettings();
    await window.API.put("/api/settings", { theme: themeId }).catch(() => {});
  }

  function updateChromeStatus() {
    const subCnt = S.subscriptions.length;
    const cfgCnt = S.configs.length;
    document.getElementById("badgeSubs").textContent = subCnt;
    document.getElementById("badgeConfigs").textContent = cfgCnt;
    const qSubs = document.getElementById("qBadgeSubs");
    if (qSubs) qSubs.textContent = subCnt;
    const qCfgs = document.getElementById("qBadgeConfigs");
    if (qCfgs) qCfgs.textContent = cfgCnt;
    const bypassBadge = document.getElementById("badgeBypass");
    if (bypassBadge) {
      const bypassCount = S.routing_rules.filter((r) => r.enabled && (r.action === "direct" || r.action === "block")).length;
      bypassBadge.textContent = bypassCount;
    }

    const anyCore = Boolean(S.cores.xray?.installed || S.cores["sing-box"]?.installed);
    const dotWarn = document.getElementById("coreWarnDot");
    if (dotWarn) dotWarn.classList.toggle("visible", !anyCore);

    const st = S.state.status || "disconnected";
    const sDot = document.getElementById("sidebarDot");
    const sTxt = document.getElementById("sidebarStatusText");
    sDot.className = `status-dot ${st}`;
    sTxt.textContent =
      st === "connected"
        ? window.t("connected")
        : st === "connecting"
        ? window.t("connecting")
        : st === "error"
        ? window.t("errorState")
        : window.t("disconnected");

    const coreChip = document.getElementById("topbarCoreChip");
    if (st === "connected" && S.state.active_core) {
      coreChip.style.display = "inline-flex";
      const modeTag = S.state.proxy_mode === "pac" ? "PAC • " : S.state.proxy_mode === "tun" ? "TUN • " : "";
      coreChip.textContent = `${S.state.active_core} • ${modeTag}:${S.state.http_port}`;
    } else {
      coreChip.style.display = "none";
    }

    let mode = S.settings.proxy_mode || S.state.proxy_mode || "system";
    if (mode === "manual") mode = "system";
    document.querySelectorAll("#modeSegment .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-mode") === mode);
    });
  }

  function bindGlobalChrome() {
    const drawerToggle = document.getElementById("btnDrawerToggle");
    if (drawerToggle) drawerToggle.onclick = () => toggleDrawer();
    const drawerClose = document.getElementById("btnDrawerClose");
    if (drawerClose) drawerClose.onclick = () => closeDrawer();
    const drawerBackdrop = document.getElementById("sidebarBackdrop");
    if (drawerBackdrop) drawerBackdrop.onclick = () => closeDrawer();
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeDrawer();
    });

    document.querySelectorAll("#navList .nav-item").forEach((btn) => {
      btn.onclick = () => {
        switchView(btn.getAttribute("data-view"));
        closeDrawer();
      };
    });
    document.querySelectorAll("#topbarQuickNav .qnav-btn").forEach((btn) => {
      btn.onclick = () => {
        switchView(btn.getAttribute("data-qview"));
        closeDrawer();
      };
    });

    document.getElementById("btnLangToggle").onclick = async () => {
      const next = window.currentLang === "fa" ? "en" : "fa";
      window.applyLanguage(next);
      S.settings.language = next;
      applyTheme(S.settings.theme || "dark");
      updateChromeStatus();
      renderUpdateBanner();
      updatePageTitle();
      renderCurrentView();
      await window.API.put("/api/settings", { language: next }).catch(() => {});
    };

    const orbBtn = document.getElementById("btnThemeOrb");
    const orbMenu = document.getElementById("themeOrbMenu");
    const orbWrap = document.getElementById("themeOrbWrap");
    if (orbBtn && orbMenu) {
      orbBtn.onclick = (e) => {
        e.stopPropagation();
        orbMenu.classList.toggle("hidden");
      };
      document.addEventListener("click", (e) => {
        if (orbWrap && !orbWrap.contains(e.target)) orbMenu.classList.add("hidden");
      });
    }

    document.querySelectorAll("#themeSwatches .orb-slot").forEach((slot) => {
      slot.onclick = (e) => {
        e.stopPropagation();
        selectTheme(slot.getAttribute("data-theme-pick"));
      };
    });

    document.querySelectorAll("#modeSegment .seg-btn").forEach((btn) => {
      btn.onclick = async () => {
        const mode = btn.getAttribute("data-mode");
        try {
          const res = await window.API.post("/api/mode", { proxy_mode: mode });
          S.settings.proxy_mode = mode;
          S.state = res.state || S.state;
          updateChromeStatus();
          if (S.view === "home") renderHome();
        } catch (e) {
          window.toast(window.FMT.translateError(e.message), "error", 4500);
        }
      };
    });

    document.getElementById("btnQuickClip").onclick = () => doClipboardImport();
    document.getElementById("btnQuickAdd").onclick = () =>
      window.Modals.openSmartImport(async () => {
        await refreshLists();
      });
    const creditBtn = document.getElementById("btnCreatorCredit");
    if (creditBtn) {
      creditBtn.onclick = () => window.API.post("/api/system/open-url", { url: S.github }).catch(() => {});
    }
    const updNowBtn = document.getElementById("btnBannerUpdateNow");
    if (updNowBtn) {
      updNowBtn.onclick = () => startInAppUpdate();
    }
    const updDisBtn = document.getElementById("btnBannerDismiss");
    if (updDisBtn) {
      updDisBtn.onclick = () => {
        S.updateDismissed = true;
        renderUpdateBanner();
      };
    }

    document.querySelectorAll("#popBottomDock .pop-dock-btn").forEach((btn) => {
      btn.onclick = () => {
        const v = btn.getAttribute("data-dock");
        if (v) switchView(v);
      };
    });

    // Global Keyboard Shortcuts (v2rayN power-user feel!)
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        window.Modal.close();
        window.ContextMenu.hide();
        const om = document.getElementById("themeOrbMenu");
        if (om) om.classList.add("hidden");
        return;
      }
      const tag = (e.target.tagName || "").toLowerCase();
      const typing = tag === "input" || tag === "textarea" || tag === "select" || e.target.isContentEditable;
      if (typing) return;

      if (e.ctrlKey && e.key.toLowerCase() === "v") {
        e.preventDefault();
        doClipboardImport();
      } else if (e.ctrlKey && e.key.toLowerCase() === "p" && S.view === "configs") {
        e.preventDefault();
        runPingVisible("tcp");
      } else if (e.ctrlKey && e.key.toLowerCase() === "r" && S.view === "configs") {
        e.preventDefault();
        runPingVisible("tcp");
      }
    });
  }

  function updatePageTitle() {
    const map = {
      home: "navHome",
      subscriptions: "navSubs",
      configs: "navConfigs",
      speedtest: "navSpeedShort",
      bypass: "navBypass",
      routing: "navRouting",
      cores: "navCores",
      logs: "navLogs",
      settings: "navSettings",
    };
    document.getElementById("pageTitle").textContent = window.t(map[S.view] || "navHome");
  }

  function switchView(view) {
    S.view = view;
    document.querySelectorAll("#navList .nav-item").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-view") === view);
    });
    document.querySelectorAll("#topbarQuickNav .qnav-btn").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-qview") === view);
    });
    document.querySelectorAll("#popBottomDock .pop-dock-btn").forEach((b) => {
      const dv = b.getAttribute("data-dock");
      const match = dv === view || (dv === "configs" && view === "subscriptions");
      b.classList.toggle("active", match);
    });
    updatePageTitle();
    renderCurrentView();
  }

  function renderCurrentView() {
    switch (S.view) {
      case "home": renderHome(); break;
      case "subscriptions": renderSubscriptions(); break;
      case "configs": renderConfigs(); break;
      case "speedtest": renderSpeedTestView(); break;
      case "bypass": renderBypass(); break;
      case "routing": renderRouting(); break;
      case "cores": renderCores(); break;
      case "logs": renderLogs(); break;
      case "settings": renderSettings(); break;
    }
    window.hydrateIcons(document.getElementById("viewContainer"));
  }

  function renderSpeedTestView() {
    const el = document.getElementById("viewContainer");
    const isConn = S.state.status === "connected";
    el.innerHTML = `
      <div style="max-width:720px;margin:0 auto;display:flex;flex-direction:column;gap:14px">
        <div class="pop-alert-strip">
          <div class="pop-alert-head">
            <span class="pop-alert-title"><span class="pop-rose-icon">🩺</span><span>${window.t("healthCheckBtn")}</span></span>
            <button type="button" class="pop-rose-btn" id="btnStHealth" ${S.healthBusy ? "disabled" : ""}>${S.healthBusy ? window.t("healthTesting") : window.t("healthCheckBtn")}</button>
          </div>
          ${S.healthInfo && S.healthInfo.via_proxy ? `
            <div class="health-result-strip ${S.healthInfo.healthy ? "" : "bad"}">
              <span>${S.healthInfo.healthy ? "✅ " + window.t("healthOk") : "❌ " + window.t("healthBad")}</span>
              <span class="ltr">${S.healthInfo.ping_ms > 0 ? S.healthInfo.ping_ms + " ms" : "—"}${S.healthInfo.country_code ? " • " + S.healthInfo.country_code : ""}${S.healthInfo.ip ? " • " + window.FMT.esc(S.healthInfo.ip) : ""}</span>
            </div>` : ""}
        </div>
        ${renderSpeedTestCardHtml()}
        <div class="pop-throughput-card">
          <div class="pop-tp-head">
            <span>${window.t("liveThroughputTitle")}</span>
            <div class="pop-tp-legend">
              <span style="color:var(--pop-down)">● ↓ ${window.t("downLabel")}</span>
              <span style="color:var(--pop-up)">● ↑ ${window.t("upLabel")}</span>
            </div>
          </div>
          <canvas id="trafficCanvas"></canvas>
        </div>
      </div>
    `;
    S.chart.attach(document.getElementById("trafficCanvas"));
    bindSpeedTestButton();
    const bH = document.getElementById("btnStHealth");
    if (bH) bH.onclick = () => runHealthCheck();
  }

  /* ------------------------------------------------------------------
     Shared Actions
     ------------------------------------------------------------------ */

  async function doClipboardImport() {
    try {
      const payload = {};
      if (S.view === "configs") {
        const subId = getActiveConfigSubId();
        const grpId = getActiveConfigGroupId();
        if (subId) {
          payload.sub_id = subId;
          payload.auto_detect_sub = false;
        } else if (grpId) {
          payload.group_id = grpId;
          payload.auto_detect_sub = false;
        }
      }
      const res = await window.API.post("/api/configs/import-clipboard", payload);
      if (res.type === "subscription") {
        window.toast(`${window.t("toastImportedSubs")}: ${res.subscription.name} (${res.nodes_count})`);
      } else {
        window.toast(`${res.count} ${window.t("toastImportedCfgs")}`);
      }
      await refreshLists();
    } catch (e) {
      window.toast(window.FMT.translateError(e.message), "warn", 4000);
    }
  }

  async function connectTo(opts = {}) {
    try {
      S.state = await window.API.post("/api/connect", opts);
      S.settings = await window.API.get("/api/settings");
      updateChromeStatus();
      renderCurrentView();
      window.toast(window.t("toastConnected"));
    } catch (e) {
      window.toast(window.FMT.translateError(e.message), "error", 5000);
      S.state = await window.API.get("/api/state").catch(() => S.state);
      updateChromeStatus();
      renderCurrentView();
    }
  }

  async function disconnectNow() {
    try {
      S.state = await window.API.post("/api/disconnect", {});
      S.chart.reset();
      updateChromeStatus();
      renderCurrentView();
      window.toast(window.t("toastDisconnected"));
    } catch (e) {
      window.toast(e.message, "error");
    }
  }

  function getSelectedConfig() {
    const id = S.state.active_config_id || S.settings.selected_config_id;
    return S.configs.find((c) => c.id === id) || S.configs[0] || null;
  }

  function renderAddressWithFlag(cfg) {
    const flagHtml = window.Flags.svg(cfg, "sm");
    const addr = `${window.FMT.esc(cfg.address)}:${cfg.port}`;
    const resolved = cfg.resolved_ip && cfg.resolved_ip !== cfg.address
      ? `<span style="color:var(--text-muted);font-size:10.5px"> (${window.FMT.esc(cfg.resolved_ip)})</span>`
      : "";
    return `<span class="ip-with-flag" title="${window.FMT.esc(cfg.resolved_ip || cfg.address)}">${flagHtml}<span>${addr}${resolved}</span></span>`;
  }

  async function runIpCheck(silent = false) {
    if (S.ipLoading) return;
    S.ipLoading = true;
    if (!silent && S.view === "home") renderHome();
    try {
      S.ipInfo = await window.API.get("/api/test/ip");
    } catch {
      S.ipInfo = { ok: false };
    } finally {
      S.ipLoading = false;
      if (S.view === "home") renderHome();
    }
  }

  async function runFindAndConnectBest(specificIds = null, autoConnect = true) {
    if (S.findingBest) return;
    S.findingBest = true;
    window.toast(window.t("findingBest"));
    if (S.view === "home" || S.view === "configs") renderCurrentView();
    try {
      const res = await window.API.post("/api/test/find-best", { ids: specificIds || [], connect: autoConnect });
      S.cfgSort = "tcp";
      if (res.found && res.best) {
        if (res.state) S.state = res.state;
        await refreshLists();
        window.toast(`🏆 ${window.Flags.stripFlagEmoji(res.best.name)} • ${res.delay} ms`);
      } else {
        await refreshLists();
        window.toast(window.t("noReachableServer"), "warn", 4000);
      }
    } catch (e) {
      window.toast(window.FMT.translateError(e.message), "error", 4500);
    } finally {
      S.findingBest = false;
      renderCurrentView();
    }
  }

  function renderBestServersCardHtml(activeSubId, activeGroupId = null) {
    // Strictly separate: Manual Configs (!sub_id && !group_id), Custom Group (group_id === gid),
    // or Subscription (sub_id === sid) — never mixed!
    const pool = (activeSubId
      ? S.configs.filter((c) => c.sub_id === activeSubId)
      : activeGroupId
      ? S.configs.filter((c) => !c.sub_id && c.group_id === activeGroupId)
      : S.configs.filter((c) => !c.sub_id && !c.group_id)
    ).slice();
    const q = (S.homeSearch || "").trim().toLowerCase();
    const score = (c) => {
      const p = Number(c.tcp_ping) || 0;
      return p > 0 ? p : p === 0 ? 500000 : 999999;
    };
    const ranked = pool
      .slice()
      .filter((c) => !q || (c.name || "").toLowerCase().includes(q) || (c.address || "").toLowerCase().includes(q) || (c.protocol || "").toLowerCase().includes(q))
      .sort((a, b) => Number(b.is_pinned) - Number(a.is_pinned) || score(a) - score(b));
    const activeId = S.state.status === "connected" && !S.state.active_builtin_mode ? S.state.active_config_id : null;

    const listHtml = ranked.length
      ? `<div class="best-list">
          ${ranked
            .map((c, i) => {
              const rCls = i === 0 ? "rank-1" : i === 1 ? "rank-2" : i === 2 ? "rank-3" : "rank-n";
              const isAct = activeId === c.id;
              return `
                <div class="best-item ${isAct ? "is-active" : ""}">
                  <div style="display:flex;align-items:center;gap:8px;min-width:0;flex:1">
                    <span class="rank-circle ${rCls}">${i + 1}</span>
                    ${window.Flags.svg(c, "sm")}
                    <span class="badge proto-${c.protocol}" style="font-size:9.5px">${c.protocol}</span>
                    <span class="node-name-txt" style="font-size:12.5px" title="${window.FMT.esc(c.name)}">${window.FMT.esc(window.Flags.stripFlagEmoji(c.name))}</span>
                  </div>
                  <div style="display:flex;align-items:center;gap:7px;flex-shrink:0">
                    ${window.FMT.pingHtml(c.tcp_ping)}
                    <button class="btn ${isAct ? "btn-secondary" : "btn-primary"} btn-xs" data-best-conn="${c.id}">
                      ${isAct ? window.t("connected") : window.t("connectShort")}
                    </button>
                  </div>
                </div>
              `;
            })
            .join("")}
        </div>`
      : `<div style="font-size:12.5px;color:var(--text-secondary);text-align:center;padding:12px 6px">${window.t("bestEmptyHint")}</div>`;

    return `
      <div class="card best-servers-card" id="bestServersCard">
        <div class="best-head">
          <div style="font-size:13.5px;font-weight:700">🏆 ${window.t("bestServersTitle")}</div>
          <div style="display:flex;gap:5px;flex-wrap:wrap">
            <button class="btn btn-secondary btn-xs" id="btnScanBestOnly" ${S.findingBest || !pool.length ? "disabled" : ""}>
              ${S.findingBest ? "..." : "⚡ " + window.t("scanBestBtn")}
            </button>
            <button class="btn btn-primary btn-xs" id="btnScanConnectBest" ${S.findingBest || !pool.length ? "disabled" : ""}>
              ${window.t("connectBestBtn")}
            </button>
            <button class="btn btn-secondary btn-xs" id="btnBestOpenAll">${window.t("allConfigsBtn")}</button>
          </div>
        </div>
        ${pool.length > 4 ? `<input class="input" id="homeQuickSearch" style="padding:7px 10px;font-size:12px" value="${window.FMT.esc(S.homeSearch)}" placeholder="${window.FMT.esc(window.t("quickSearchPlaceholder"))}" />` : ""}
        ${listHtml}
      </div>
    `;
  }

  function renderSpeedTestCardHtml() {
    const st = S.speedtest;
    const isRun = Boolean(st.running);
    const phaseMap = {
      ping: window.t("phasePing"),
      download: window.t("phaseDownload"),
      upload: window.t("phaseUpload"),
      done: window.t("phaseDone"),
      error: st.error || "Error",
    };
    const subLabel = phaseMap[st.phase] || (S.state.status === "connected" ? window.t("speedtestViaProxy") : window.t("speedtestDirect"));
    return `
      <div class="card speedtest-card" id="speedtestCard">
        <div class="speedtest-head">
          <div>
            <div class="speedtest-title">
              <span>🚀 ${window.t("speedtestTitle")}</span>
              <span class="badge ${S.state.status === "connected" ? "proto-vless" : "proto-socks"}" style="font-size:10px">
                ${S.state.status === "connected" ? window.t("speedtestViaProxy") : window.t("speedtestDirect")}
              </span>
            </div>
            <div style="font-size:12px;color:${st.phase === "error" ? "var(--danger)" : "var(--text-secondary)"};margin-top:2px" id="stPhaseTxt">${window.FMT.esc(subLabel)}</div>
          </div>
          <button class="btn ${isRun ? "btn-danger" : "btn-indigo"} btn-sm" id="btnSpeedTestToggle">
            ${isRun ? "⏹ " + window.t("speedtestStop") : "⚡ " + window.t("speedtestRun")}
          </button>
        </div>

        ${isRun || st.progress > 0 ? `
          <div class="progress-track" style="height:6px">
            <div class="progress-fill" id="stProgFill" style="width:${st.progress || 0}%"></div>
          </div>` : ""}

        <div class="speedtest-metrics">
          <div class="st-metric ${st.phase === "download" ? "active-phase" : ""}">
            <div class="st-metric-label"><span class="legend-dot" style="background:var(--accent)"></span>${window.t("speedtestDown")}</div>
            <div class="st-metric-val" id="stDownVal">${st.down_mbps > 0 ? st.down_mbps.toFixed(1) : "—"}<span class="st-metric-unit">Mbps</span></div>
          </div>
          <div class="st-metric ${st.phase === "upload" ? "active-phase" : ""}">
            <div class="st-metric-label"><span class="legend-dot" style="background:var(--indigo)"></span>${window.t("speedtestUp")}</div>
            <div class="st-metric-val" id="stUpVal">${st.up_mbps > 0 ? st.up_mbps.toFixed(1) : "—"}<span class="st-metric-unit">Mbps</span></div>
          </div>
          <div class="st-metric ${st.phase === "ping" ? "active-phase" : ""}">
            <div class="st-metric-label">${window.t("speedtestPing")}</div>
            <div class="st-metric-val" id="stPingVal">${st.ping_ms > 0 ? st.ping_ms : "—"}<span class="st-metric-unit">ms</span></div>
          </div>
          <div class="st-metric">
            <div class="st-metric-label">${window.t("speedtestJitter")}</div>
            <div class="st-metric-val" id="stJitterVal">${st.jitter_ms > 0 ? st.jitter_ms : "—"}<span class="st-metric-unit">ms</span></div>
          </div>
        </div>
      </div>
    `;
  }

  function updateSpeedTestDOM() {
    if (S.view !== "home" && S.view !== "speedtest") return;
    const card = document.getElementById("speedtestCard");
    if (!card) return;
    card.outerHTML = renderSpeedTestCardHtml();
    bindSpeedTestButton();
  }

  function bindSpeedTestButton() {
    const btn = document.getElementById("btnSpeedTestToggle");
    if (!btn) return;
    btn.onclick = async () => {
      if (S.speedtest.running) {
        await window.API.post("/api/speedtest/stop", {}).catch(() => {});
      } else {
        try {
          S.speedtest = { ...S.speedtest, running: true, phase: "ping", progress: 5, error: "" };
          updateSpeedTestDOM();
          await window.API.post("/api/speedtest/start", {});
        } catch (e) {
          window.toast(e.message, "error");
        }
      }
    };
  }

  function updatePingProgressDOM() {
    const slot = document.getElementById("pingProgressSlot");
    if (!slot) return;
    const p = S.pingProgress;
    if (!p.active || !p.total) {
      slot.innerHTML = "";
      return;
    }
    const pct = Math.min(100, Math.round((p.done / p.total) * 100));
    slot.innerHTML = `
      <div class="ping-progress-bar">
        <div class="ping-progress-meta">⚡ ${window.t("pingProgress")}: <span class="mono">${p.done}/${p.total}</span> • ${window.t("pingPassed")}: <strong class="mono" style="color:var(--accent)">${p.passed}</strong></div>
        <div class="progress-track" style="flex:1;height:7px">
          <div class="progress-fill" style="width:${pct}%"></div>
        </div>
      </div>
    `;
  }

  /* ==================================================================
     1. HOME VIEW (Hiddify Dashboard Experience)
     ================================================================== */

  function renderHome() {
    const el = document.getElementById("viewContainer");
    const st = S.state.status || "disconnected";
    const isConn = st === "connected";
    const isBusy = st === "connecting";
    const anyCore = Boolean(S.cores.xray?.installed || S.cores["sing-box"]?.installed);
    const needAdmin = (S.settings.proxy_mode === "tun") && !S.state.is_admin;
    const selectedCfg = getSelectedConfig();
    const autoMode = Boolean(S.settings.auto_select_mode);
    const activeSubId = S.settings.selected_sub_id;
    const activeBuiltin = (isConn || isBusy)
      ? (S.state.active_builtin_mode || "")
      : (S.settings.selected_builtin_mode || "");
    const curPsReg = String(S.settings.psiphon_region || "").toUpperCase();
    const curPsObj = S.psiphonRegions.find((r) => r.code === curPsReg) || S.psiphonRegions[0];
    const psRegName = curPsObj ? (window.currentLang === "fa" ? curPsObj.name_fa : curPsObj.name_en) : "Auto";
    const psRegShort = curPsReg ? `${curPsReg} • Auto` : (window.currentLang === "fa" ? "⚡ خودکار" : "⚡ Auto");
    const builtinNames = { masque1: "MASQUE 1", masque2: "MASQUE 2", gool: "Gool", psiphon: curPsReg ? `Psiphon • ${curPsReg}` : "Psiphon" };
    const builtinSubs = {
      masque1: "DE • HTTP/3 + HTTP/2 • FREE",
      masque2: "DE • HTTP/2 Anti-DPI • FREE",
      gool: "WARP + MASQUE • FREE",
      psiphon: `${psRegName} • Psiphon • FREE`,
    };
    const renderBp = (k) => {
      const v = S.builtinPings ? S.builtinPings[k] : undefined;
      if (v === undefined) return "";
      return v > 0 ? `<span class="free-mode-ping ltr">${v} ms</span>` : `<span class="free-mode-ping bad">✕</span>`;
    };
    // If selected config belongs to a custom group, keep homeGroupId synced unless user chose a sub
    if (activeSubId) {
      S.homeGroupId = null;
    } else if (S.homeGroupId && !S.groups.some((g) => g.id === S.homeGroupId)) {
      S.homeGroupId = null;
    } else if (!S.homeGroupId && selectedCfg && !selectedCfg.sub_id && selectedCfg.group_id && S.groups.some((g) => g.id === selectedCfg.group_id)) {
      S.homeGroupId = selectedCfg.group_id;
    }
    const activeGroupId = activeSubId ? null : S.homeGroupId;

    const powerLabel = isConn
      ? window.t("tapToDisconnect")
      : isBusy
      ? window.t("connecting")
      : window.t("tapToConnect");

    const singleManualCount = S.configs.filter((c) => !c.sub_id && !c.group_id).length;
    const sourceChips = [
      `<button class="source-chip ${!activeSubId && !activeGroupId ? "active" : ""}" data-src="single">${window.t("sourceAll")}<span class="chip-count">${singleManualCount}</span></button>`,
      ...S.groups.map((grp) => {
        const cnt = S.configs.filter((c) => !c.sub_id && c.group_id === grp.id).length;
        return `<button class="source-chip ${activeGroupId === grp.id ? "active" : ""}" data-src="grp:${grp.id}">${window.FMT.esc(grp.icon || "📁")} ${window.FMT.esc(grp.name)}<span class="chip-count">${cnt}</span></button>`;
      }),
      ...S.subscriptions.map(
        (sub) =>
          `<button class="source-chip ${activeSubId === sub.id ? "active" : ""}" data-src="sub:${sub.id}">${window.FMT.esc(sub.name)}<span class="chip-count">${sub.node_count}</span></button>`
      ),
    ].join("");

    const ipText = S.ipLoading
      ? window.t("checking")
      : S.ipInfo && S.ipInfo.ok
      ? `${S.ipInfo.ip}`
      : window.t("checkIp");

    // Resolve active country code + human country name for tactical map & Selected Location card
    const activeCc = (
      (isConn && S.ipInfo && S.ipInfo.ok && S.ipInfo.country_code) ||
      (activeBuiltin === "masque1" || activeBuiltin === "masque2" ? "DE" : "") ||
      (activeBuiltin === "gool" ? "NL" : "") ||
      (activeBuiltin === "psiphon" ? (curPsReg || "DE") : "") ||
      (selectedCfg && selectedCfg.country_code) ||
      "DE"
    ).toUpperCase();

    const ccRegionObj = S.psiphonRegions.find((r) => r.code === activeCc);
    const activeCountryName = (isConn && S.ipInfo && S.ipInfo.ok && S.ipInfo.country)
      ? S.ipInfo.country
      : ccRegionObj
      ? (window.currentLang === "fa" ? ccRegionObj.name_fa : ccRegionObj.name_en)
      : activeCc;

    const statusPillCls = isConn ? "connected" : isBusy ? "connecting" : st === "error" ? "error" : "";
    const statusPillTxt = isConn
      ? window.t("vpnActiveBadge")
      : isBusy
      ? window.t("vpnConnectingBadge")
      : window.t("vpnOfflineBadge");
    const heroHeading = isConn
      ? window.t("protectedTitle")
      : isBusy
      ? window.t("connecting")
      : window.t("notProtectedTitle");
    const orbActionLbl = isConn
      ? window.t("btnDisconnectCap")
      : isBusy
      ? window.t("connecting")
      : window.t("btnConnectCap");

    const locTitle = activeBuiltin
      ? `${activeCountryName} • ${builtinNames[activeBuiltin] || activeBuiltin}`
      : autoMode && activeSubId
      ? `${window.t("autoFastestShort")} • ${selectedCfg ? window.Flags.stripFlagEmoji(selectedCfg.name) : ""}`
      : selectedCfg
      ? window.Flags.stripFlagEmoji(selectedCfg.name)
      : window.t("noServerSelected");
    const locSub = activeBuiltin
      ? (builtinSubs[activeBuiltin] || "FREE")
      : selectedCfg
      ? `${selectedCfg.protocol.toUpperCase()} • ${selectedCfg.address}:${selectedCfg.port}`
      : "—";

    const locRightMetric = S.activePingMs !== null && S.activePingMs > 0
      ? `${S.activePingMs} ms`
      : (!activeBuiltin && selectedCfg && selectedCfg.real_delay > 0)
      ? `${selectedCfg.real_delay} ms`
      : (!activeBuiltin && selectedCfg && selectedCfg.tcp_ping > 0)
      ? `${selectedCfg.tcp_ping} ms`
      : (activeBuiltin && S.builtinPings && S.builtinPings[activeBuiltin] > 0)
      ? `${S.builtinPings[activeBuiltin]} ms`
      : window.t("statusReady");

    // Stylized tactical vector map (Europe/Scandinavia/Middle East) with glowing active region & live arc
    const mapPins = {
      FI: [286, 62], SE: [248, 76], NO: [218, 72], DE: [206, 152], NL: [176, 144],
      GB: [132, 136], FR: [158, 184], ES: [118, 224], IT: [218, 208], CH: [194, 184],
      AT: [232, 178], PL: [256, 146], CZ: [234, 160], DK: [204, 114], BE: [172, 158],
      IE: [106, 134], RO: [288, 194], RS: [262, 198], LT: [274, 120],
      US: [72, 162], CA: [78, 110], JP: [368, 164], SG: [358, 232], IN: [340, 210],
      AU: [366, 244], BR: [96, 236],
    };
    const [destX, destY] = mapPins[activeCc] || [206, 152];
    const origX = 336, origY = 216;
    const midX = Math.round((origX + destX) / 2);
    const midY = Math.max(24, Math.min(origY, destY) - 46);
    const arcColor = isConn ? "#2dd4a8" : "#64748b";
    const mapSvg = `
      <svg viewBox="0 0 420 270" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <defs>
          <radialGradient id="popMapGlow" cx="50%" cy="46%" r="58%">
            <stop offset="0%" stop-color="${isConn ? "rgba(45,212,168,0.22)" : "rgba(59,130,246,0.10)"}"/>
            <stop offset="100%" stop-color="rgba(0,0,0,0)"/>
          </radialGradient>
        </defs>
        <rect width="420" height="270" fill="url(#popMapGlow)"/>
        <!-- Stylized Europe, UK, Scandinavia & Middle East tactical landmasses -->
        <g fill="rgba(255,255,255,0.035)" stroke="rgba(148,163,184,0.16)" stroke-width="0.9">
          <!-- UK & Ireland -->
          <path d="M116 118 L138 112 L146 138 L136 154 L118 152 L114 134 Z"/>
          <path d="M98 128 L112 126 L112 144 L98 146 Z"/>
          <!-- Iberia & France -->
          <path d="M92 204 L138 202 L144 236 L104 242 L88 224 Z"/>
          <path d="M132 162 L176 156 L186 196 L144 204 L126 184 Z"/>
          <!-- Central Europe (Germany, NL, CH, PL, AT, IT) -->
          <path d="M174 132 L226 128 L236 168 L184 174 L168 152 Z"/>
          <path d="M228 126 L282 124 L288 164 L236 168 Z"/>
          <path d="M188 176 L236 172 L254 226 L224 236 L204 200 Z"/>
          <path d="M238 170 L306 168 L314 212 L256 216 Z"/>
          <!-- Scandinavia (Norway, Sweden, Finland highlighted like PopVPN!) -->
          <path d="M196 96 L228 42 L256 46 L246 108 L212 114 Z"/>
          <path d="M254 44 L296 36 L316 86 L286 106 L256 96 Z" fill="${isConn ? "rgba(45,212,168,0.12)" : "rgba(255,255,255,0.045)"}" stroke="${isConn ? "rgba(45,212,168,0.45)" : "rgba(148,163,184,0.22)"}" stroke-width="1.1"/>
          <!-- Eastern Europe & Iran / Middle East -->
          <path d="M292 108 L382 104 L394 184 L310 184 Z"/>
          <path d="M306 192 L378 190 L388 248 L316 248 Z"/>
        </g>
        <!-- Subtle Tactical Grid & City Nodes -->
        <g fill="rgba(148,163,184,0.34)">
          <circle cx="132" cy="136" r="1.6"/><circle cx="158" cy="184" r="1.6"/><circle cx="176" cy="144" r="1.6"/>
          <circle cx="206" cy="152" r="1.8"/><circle cx="256" cy="146" r="1.6"/><circle cx="218" cy="208" r="1.6"/>
          <circle cx="248" cy="76" r="1.6"/><circle cx="286" cy="62" r="1.8"/><circle cx="288" cy="194" r="1.5"/>
        </g>
        <!-- Glowing Trajectory Arc from Origin to Destination -->
        <path d="M ${origX} ${origY} Q ${midX} ${midY} ${destX} ${destY}" fill="none" stroke="${arcColor}" stroke-width="${isConn ? "2" : "1.2"}" opacity="${isConn ? "0.85" : "0.35"}" class="${isConn ? "pop-map-arc" : ""}"/>
        <!-- Origin & Destination Beacons -->
        <circle cx="${origX}" cy="${origY}" r="3.2" fill="#38bdf8" opacity="0.75"/>
        <circle cx="${destX}" cy="${destY}" r="9" fill="none" stroke="${arcColor}" stroke-width="1.4" class="${isConn ? "pop-map-pulse" : ""}" opacity="${isConn ? "0.85" : "0.25"}"/>
        <circle cx="${destX}" cy="${destY}" r="4" fill="${arcColor}"/>
      </svg>`;

    el.innerHTML = `
      <div class="pop-home-layout">
        ${!anyCore ? `
          <div class="banner-warn" style="grid-column:1 / -1">
            <span>⚠️ ${window.t("coreMissingBanner")}</span>
            <button class="btn btn-primary btn-sm" id="btnBannerCores">${window.t("goToCores")}</button>
          </div>` : ""}

        ${needAdmin ? `
          <div class="banner-warn" style="grid-column:1 / -1">
            <span>🛡️ ${window.t("tunAdminWarn")}</span>
            <button class="btn btn-secondary btn-sm" id="btnRelaunchAdmin">${window.t("relaunchAdmin")}</button>
          </div>` : ""}

        ${S.settings.proxy_mode === "pac" ? `
          <div class="pac-info-banner" style="grid-column:1 / -1">
            <span>🇮🇷 ${window.t("pacActiveBanner")}</span>
          </div>` : ""}

        <!-- PRIMARY COLUMN: PopVPN Tactical Shield Hero + Free Modes + Selected Location + Live Throughput -->
        <div class="pop-main-col">
          <section class="pop-hero-card ${isConn ? "is-connected" : ""}">
            <div class="pop-map-bg">${mapSvg}</div>
            <div class="pop-hero-inner">
              <div class="pop-status-pill ${statusPillCls}">
                <span class="pop-status-dot"></span>
                <span>${statusPillTxt}</span>
              </div>
              <div class="pop-title">${heroHeading}</div>
              <div class="pop-meta-row">
                <span class="pop-timer" id="heroTimer">${isConn ? window.FMT.duration(S.state.uptime) : "00:00:00"}</span>
                <span style="opacity:.45">•</span>
                <button type="button" class="pop-ip-pill" id="btnCheckIp" ${S.ipLoading ? "disabled" : ""} title="${window.t("checkIp")}">
                  <span>${window.FMT.esc(ipText)}</span>
                </button>
              </div>
              <div class="pop-via">
                ${isConn ? `${window.t("protectedVia")} ${window.FMT.esc(activeCountryName)}` : window.FMT.esc(locTitle)}
              </div>

              <div class="pop-orb-wrap">
                <div class="pop-orb-halo"></div>
                <div class="pop-orb-ring"></div>
                <button class="pop-orb-btn ${st}" id="btnPower" aria-label="${powerLabel}">
                  ${window.ICONS.power}
                  <span class="pop-orb-lbl">${orbActionLbl}</span>
                </button>
              </div>
              ${S.state.last_error && st === "error" ? `<div style="margin-top:4px;font-size:11.5px;color:var(--danger);text-align:center;max-width:300px;background:rgba(244,63,94,.12);padding:6px 10px;border-radius:10px">${window.FMT.esc(window.FMT.translateError(S.state.last_error))}</div>` : ""}
            </div>
          </section>

          <!-- Compact Free No-Config Strip (MASQUE 1, MASQUE 2, Gool, Psiphon + 26 Locations + Crimson Health Pill) -->
          <div class="pop-alert-strip">
            <div class="pop-alert-head">
              <span class="pop-alert-title">
                <span class="pop-rose-icon">⚡</span>
                <span>${window.t("freeConnectTitle")}</span>
              </span>
              <button type="button" class="pop-rose-btn" id="btnFreeHealth" ${S.healthBusy ? "disabled" : ""}>
                ${S.healthBusy ? window.t("healthTesting") : window.t("healthCheckBtn")}
              </button>
            </div>
            <div class="free-modes-grid">
              <button type="button" class="free-mode-btn ${activeBuiltin === "masque1" ? "active" : ""}" data-builtin-mode="masque1">
                <span class="free-mode-name">MASQUE 1</span>
                <span class="free-mode-sub">DE • QUIC</span>
                ${renderBp("masque1")}
              </button>
              <button type="button" class="free-mode-btn ${activeBuiltin === "masque2" ? "active" : ""}" data-builtin-mode="masque2">
                <span class="free-mode-name">MASQUE 2</span>
                <span class="free-mode-sub">DE • TCP</span>
                ${renderBp("masque2")}
              </button>
              <button type="button" class="free-mode-btn ${activeBuiltin === "gool" ? "active" : ""}" data-builtin-mode="gool">
                <span class="free-mode-name">Gool</span>
                <span class="free-mode-sub">WARP + H2</span>
                ${renderBp("gool")}
              </button>
              <button type="button" class="free-mode-btn ${activeBuiltin === "psiphon" ? "active" : ""}" data-builtin-mode="psiphon">
                <span class="free-mode-name">Psiphon</span>
                <span class="free-mode-sub">${psRegShort}</span>
                ${renderBp("psiphon")}
              </button>
            </div>
            <div class="psiphon-loc-row">
              <span class="psiphon-loc-label">🌍 ${window.t("psiphonLocationLabel")}</span>
              <select id="selPsiphonRegion" class="psiphon-loc-select">
                ${S.psiphonRegions.map((r) => `<option value="${r.code}" ${r.code === curPsReg ? "selected" : ""}>${r.code ? r.code + " • " : "⚡ "}${window.FMT.esc(window.currentLang === "fa" ? r.name_fa : r.name_en)}</option>`).join("")}
              </select>
            </div>
            ${S.healthInfo && S.healthInfo.via_proxy ? `
              <div class="health-result-strip ${S.healthInfo.healthy ? "" : "bad"}">
                <span>${S.healthInfo.healthy ? "✅ " + window.t("healthOk") : "❌ " + window.t("healthBad")}</span>
                <span class="ltr">${S.healthInfo.ping_ms > 0 ? S.healthInfo.ping_ms + " ms" : "—"}${S.healthInfo.country_code ? " • " + S.healthInfo.country_code : ""}${S.healthInfo.ip ? " • " + window.FMT.esc(S.healthInfo.ip) : ""}</span>
              </div>
            ` : ""}
          </div>

          <!-- SELECTED LOCATION CARD (Exact PopVPN Card) -->
          <button type="button" class="pop-location-card" id="btnHomeSwitch">
            <div class="pop-loc-left">
              ${window.Flags.svg(activeCc, "lg")}
              <div style="min-width:0;flex:1">
                <div class="pop-loc-kicker">${window.t("selectedLocationLabel")}</div>
                <div class="pop-loc-name">${window.FMT.esc(locTitle)}</div>
                <div class="pop-loc-sub mono">${window.FMT.esc(locSub)}</div>
              </div>
            </div>
            <div class="pop-loc-right">
              <span id="homeActivePing" class="ltr">${window.FMT.esc(locRightMetric)}</span>
              <span class="pop-loc-chev">›</span>
            </div>
          </button>

          <!-- UNIFIED DOWNLOAD/UPLOAD + LIVE THROUGHPUT DUAL-WAVE CARD (Exact PopVPN Card) -->
          <section class="pop-throughput-card">
            <div class="pop-speed-grid">
              <div class="pop-speed-col">
                <div class="pop-speed-head">
                  <span class="pop-spd-ic down">↓</span>
                  <span>${window.t("downloadSpeed")}</span>
                </div>
                <div class="pop-speed-val" id="valDownSpeed">${window.FMT.speed(S.state.down_speed)}</div>
                <div class="pop-speed-tot">${window.t("sessionTotal")} <span class="mono" id="valTotalDown">${window.FMT.bytes(S.state.total_down)}</span></div>
              </div>
              <div class="pop-speed-col">
                <div class="pop-speed-head">
                  <span class="pop-spd-ic up">↑</span>
                  <span>${window.t("uploadSpeed")}</span>
                </div>
                <div class="pop-speed-val" id="valUpSpeed">${window.FMT.speed(S.state.up_speed)}</div>
                <div class="pop-speed-tot">${window.t("sessionTotal")} <span class="mono" id="valTotalUp">${window.FMT.bytes(S.state.total_up)}</span></div>
              </div>
            </div>
            <div class="pop-tp-divider"></div>
            <div class="pop-tp-head">
              <span>${window.t("liveThroughputTitle")}</span>
              <div class="pop-tp-legend">
                <span style="color:var(--pop-down)">● ↓ ${window.t("downLabel")}</span>
                <span style="color:var(--pop-up)">● ↑ ${window.t("upLabel")}</span>
              </div>
            </div>
            <canvas id="trafficCanvas"></canvas>
          </section>
        </div>

        <!-- SECONDARY COLUMN: Source Switcher, Quick Best Servers, Speed Test & Quick Paste -->
        <div class="pop-side-col">
          <div class="card" style="padding:12px 14px">
            <div class="source-selector-row" style="margin:0">
              <div class="source-tabs">${sourceChips}</div>
              ${activeSubId ? `
                <label style="display:flex;align-items:center;gap:8px;font-size:12px;font-weight:600;color:var(--text-secondary);cursor:pointer">
                  <span>${window.t("autoFastestShort")}</span>
                  <label class="switch">
                    <input type="checkbox" id="chkHomeAuto" ${autoMode ? "checked" : ""} />
                    <span class="switch-slider"></span>
                  </label>
                </label>` : ""}
            </div>
          </div>

          ${renderBestServersCardHtml(activeSubId, activeGroupId)}

          ${renderSpeedTestCardHtml()}

          <div class="card quick-paste-card">
            <textarea id="homeQuickPaste" class="input" dir="auto" rows="1" style="min-height:38px;max-height:90px;resize:none;line-height:1.45" placeholder="${window.FMT.esc(window.t("quickPastePlaceholder"))}"></textarea>
            <button class="btn btn-primary" id="btnHomeQuickPaste">${window.t("importBtn")}</button>
          </div>
        </div>
      </div>
    `;

    S.chart.attach(document.getElementById("trafficCanvas"));
    bindSpeedTestButton();

    const bCores = document.getElementById("btnBannerCores");
    if (bCores) bCores.onclick = () => switchView("cores");
    const bAdmin = document.getElementById("btnRelaunchAdmin");
    if (bAdmin) bAdmin.onclick = async () => {
      await window.API.post("/api/system/relaunch-admin", {});
    };

    document.getElementById("btnPower").onclick = async () => {
      if (S.state.status === "connected" || S.state.status === "connecting") {
        await disconnectNow();
      } else if (activeBuiltin) {
        await connectTo({ builtin_mode: activeBuiltin });
      } else if (!selectedCfg && !S.configs.length) {
        await connectTo({ builtin_mode: "masque1" });
      } else {
        await connectTo({
          sub_id: S.settings.selected_sub_id || null,
          auto_mode: Boolean(S.settings.auto_select_mode && S.settings.selected_sub_id),
        });
      }
    };

    el.querySelectorAll("[data-builtin-mode]").forEach((btn) => {
      btn.onclick = async () => {
        const mode = btn.getAttribute("data-builtin-mode");
        if (!mode) return;
        S.healthInfo = null;
        await connectTo({ builtin_mode: mode });
      };
    });
    const btnFreeHealth = document.getElementById("btnFreeHealth");
    if (btnFreeHealth) btnFreeHealth.onclick = () => runHealthCheck();
    const selPsReg = document.getElementById("selPsiphonRegion");
    if (selPsReg) {
      selPsReg.onchange = async () => {
        const reg = selPsReg.value || "";
        S.settings = await window.API.put("/api/settings", { psiphon_region: reg });
        if (S.state.status === "connected" && S.state.active_builtin_mode === "psiphon") {
          S.healthInfo = null;
          await connectTo({ builtin_mode: "psiphon", psiphon_region: reg });
        } else {
          renderCurrentView();
        }
      };
    }

    document.querySelectorAll(".source-chip").forEach((chip) => {
      chip.onclick = async () => {
        const src = chip.getAttribute("data-src");
        const wasConnected = S.state.status === "connected";
        if (src === "single") {
          S.homeGroupId = null;
          const firstSingle = S.configs.find((c) => !c.sub_id && !c.group_id);
          await window.API.put("/api/settings", {
            selected_sub_id: null,
            selected_builtin_mode: "",
            auto_select_mode: false,
            selected_config_id: firstSingle ? firstSingle.id : S.settings.selected_config_id,
          });
          await refreshLists();
          if (wasConnected && firstSingle) {
            await connectTo({ config_id: firstSingle.id, auto_mode: false, builtin_mode: "" });
          }
        } else if (src.startsWith("grp:")) {
          const gid = Number(src.split(":")[1]);
          S.homeGroupId = gid;
          const firstGrp = S.configs.find((c) => !c.sub_id && c.group_id === gid);
          await window.API.put("/api/settings", {
            selected_sub_id: null,
            selected_builtin_mode: "",
            auto_select_mode: false,
            selected_config_id: firstGrp ? firstGrp.id : S.settings.selected_config_id,
          });
          await refreshLists();
          if (wasConnected && firstGrp) {
            await connectTo({ config_id: firstGrp.id, auto_mode: false, builtin_mode: "" });
          }
        } else {
          S.homeGroupId = null;
          const sid = Number(src.split(":")[1]);
          const firstNode = S.configs.find((c) => c.sub_id === sid);
          await window.API.put("/api/settings", {
            selected_sub_id: sid,
            selected_builtin_mode: "",
            auto_select_mode: true,
            selected_config_id: firstNode ? firstNode.id : S.settings.selected_config_id,
          });
          await refreshLists();
          if (wasConnected) {
            await connectTo({ sub_id: sid, auto_mode: true, builtin_mode: "" });
          }
        }
      };
    });

    const chkAuto = document.getElementById("chkHomeAuto");
    if (chkAuto) {
      chkAuto.onchange = async () => {
        S.settings.auto_select_mode = chkAuto.checked;
        await window.API.put("/api/settings", { auto_select_mode: chkAuto.checked });
        renderHome();
      };
    }

    document.getElementById("btnHomeSwitch").onclick = () => {
      S.cfgTab = activeSubId ? `sub:${activeSubId}` : activeGroupId ? `grp:${activeGroupId}` : "single";
      switchView("configs");
    };

    const bestIds = activeSubId
      ? S.configs.filter((c) => c.sub_id === activeSubId).map((c) => c.id)
      : activeGroupId
      ? S.configs.filter((c) => !c.sub_id && c.group_id === activeGroupId).map((c) => c.id)
      : S.configs.filter((c) => !c.sub_id && !c.group_id).map((c) => c.id);
    const btnScanOnly = document.getElementById("btnScanBestOnly");
    if (btnScanOnly) btnScanOnly.onclick = () => runFindAndConnectBest(bestIds, false);
    const btnScanConn = document.getElementById("btnScanConnectBest");
    if (btnScanConn) btnScanConn.onclick = () => runFindAndConnectBest(bestIds, true);
    const btnBestOpenAll = document.getElementById("btnBestOpenAll");
    if (btnBestOpenAll) {
      btnBestOpenAll.onclick = () => {
        S.cfgTab = activeSubId ? `sub:${activeSubId}` : activeGroupId ? `grp:${activeGroupId}` : "single";
        switchView("configs");
      };
    }
    const homeQSearch = document.getElementById("homeQuickSearch");
    if (homeQSearch) {
      homeQSearch.oninput = (e) => {
        S.homeSearch = e.target.value;
        const card = document.getElementById("bestServersCard");
        if (card) {
          renderHome();
          const el2 = document.getElementById("homeQuickSearch");
          if (el2) {
            el2.focus();
            el2.setSelectionRange(el2.value.length, el2.value.length);
          }
        }
      };
    }
    el.querySelectorAll("[data-best-conn]").forEach((b) => {
      b.onclick = () => connectTo({ config_id: Number(b.dataset.bestConn), auto_mode: false, builtin_mode: "" });
    });

    const btnDelay = document.getElementById("btnHomeTestDelay");
    if (btnDelay) {
      btnDelay.onclick = async () => {
        if (S.state.status === "connected") {
          await runHealthCheck();
          return;
        }
        btnDelay.disabled = true;
        try {
          const res = await window.API.post("/api/test/active", {});
          S.activePingMs = res.delay;
          if (res.id) {
            const c = S.configs.find((x) => x.id === res.id);
            if (c) c.tcp_ping = res.delay;
          }
          const slot = document.getElementById("homeActivePing");
          if (slot) slot.innerHTML = window.FMT.pingHtml(res.delay);
        } finally {
          btnDelay.disabled = false;
        }
      };
    }

    document.getElementById("btnCheckIp").onclick = () => runIpCheck(false);

    const doQuickPaste = async () => {
      const inp = document.getElementById("homeQuickPaste");
      const btn = document.getElementById("btnHomeQuickPaste");
      const val = inp.value.trim();
      if (!val) return;
      const orig = btn.textContent;
      btn.disabled = true;
      btn.textContent = window.t("fetching");
      try {
        const res = await window.API.post("/api/configs/import", { text: val, auto_detect_sub: true });
        inp.value = "";
        if (res.type === "subscription") {
          window.toast(`${window.t("toastImportedSubs")}: ${res.subscription.name} — ${res.nodes_count}`);
        } else {
          window.toast(`${res.count} ${window.t("toastImportedCfgs")}`);
        }
        await refreshLists();
      } catch (e) {
        window.toast(window.FMT.translateError(e.message), "error", 5500);
      } finally {
        btn.disabled = false;
        btn.textContent = orig;
      }
    };
    document.getElementById("btnHomeQuickPaste").onclick = doQuickPaste;
    document.getElementById("homeQuickPaste").onkeydown = (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        doQuickPaste();
      }
    };
  }

  function updateLiveTelemetryDOM() {
    if (S.view !== "home") return;
    const dEl = document.getElementById("valDownSpeed");
    const uEl = document.getElementById("valUpSpeed");
    const tdEl = document.getElementById("valTotalDown");
    const tuEl = document.getElementById("valTotalUp");
    if (dEl) dEl.textContent = window.FMT.speed(S.state.down_speed);
    if (uEl) uEl.textContent = window.FMT.speed(S.state.up_speed);
    if (tdEl) tdEl.textContent = window.FMT.bytes(S.state.total_down);
    if (tuEl) tuEl.textContent = window.FMT.bytes(S.state.total_up);
  }

  /* ==================================================================
     2. SUBSCRIPTIONS VIEW (Isolated Per-Sub Cards + Inline Nodes + Add Config to Sub)
     ================================================================== */

  function renderSubscriptions() {
    const el = document.getElementById("viewContainer");
    const activeId = S.state.status === "connected" ? S.state.active_config_id : null;

    const cardsHtml = S.subscriptions.length
      ? `<div class="subs-grid">${S.subscriptions.map((sub) => {
          const used = (sub.upload || 0) + (sub.download || 0);
          const total = sub.total || 0;
          const pct = total > 0 ? Math.min(100, Math.round((used / total) * 100)) : 0;
          const barClass = pct >= 90 ? "danger" : pct >= 75 ? "warn" : "";
          const exp = window.FMT.daysLeft(sub.expire);
          const isActive = S.state.status === "connected" && S.state.active_auto_sub_id === sub.id;
          const subNodes = S.configs.filter((c) => c.sub_id === sub.id);
          const manualCount = subNodes.filter((c) => c.is_manual).length;
          const isExpanded = S.expandedSubIds.has(sub.id);

          const inlineNodesHtml = isExpanded
            ? `
              <div class="sub-inline-nodes">
                <div class="sub-inline-bar">
                  <span style="font-size:12px;font-weight:700;color:var(--text-secondary)">
                    ${window.FMT.esc(sub.name)} — ${subNodes.length} ${window.t("subNodesCount")}
                    ${manualCount ? ` <span class="badge proto-vmess" style="font-size:10px">+${manualCount} ${window.t("subManualTag")}</span>` : ""}
                  </span>
                  <div style="display:flex;gap:6px;flex-wrap:wrap">
                    <button class="btn btn-indigo btn-xs" data-sub-ping="${sub.id}">⚡ ${window.t("tcpPingBtn")}</button>
                    <button class="btn btn-secondary btn-xs" data-sub-best="${sub.id}">🏆 ${window.t("connectBestBtn")}</button>
                    <button class="btn btn-secondary btn-xs" data-sub-open-tbl="${sub.id}">${window.t("subOpenInConfigs")}</button>
                  </div>
                </div>
                ${subNodes.length
                  ? `<div class="sub-node-list">
                      ${subNodes
                        .map((c) => {
                          const isAct = activeId === c.id;
                          return `
                            <div class="sub-node-row ${isAct ? "is-active" : ""}" data-sub-node-id="${c.id}">
                              <div class="sub-node-info">
                                ${isAct ? `<span class="status-dot connected"></span>` : ""}
                                ${window.Flags.svg(c, "sm")}
                                <span class="badge proto-${c.protocol}" style="font-size:9.5px">${c.protocol}</span>
                                ${c.is_manual ? `<span class="badge manual-badge">${window.t("subManualTag")}</span>` : ""}
                                <div class="sub-node-texts">
                                  <div class="sub-node-name" title="${window.FMT.esc(c.name)}">${window.FMT.esc(window.Flags.stripFlagEmoji(c.name))}</div>
                                  <div class="sub-node-addr mono">${window.FMT.esc(c.address)}:${c.port}</div>
                                </div>
                              </div>
                              <div class="sub-node-right">
                                <span data-ping-tcp="${c.id}">${window.FMT.pingHtml(c.tcp_ping)}</span>
                                <button class="icon-btn" title="${window.t("ctxConnect")}" data-sn-conn="${c.id}">${window.ICONS.play}</button>
                                <button class="icon-btn" title="${window.t("ctxEdit")}" data-sn-edit="${c.id}">${window.ICONS.edit}</button>
                                <button class="icon-btn" title="${window.t("ctxCopyUri")}" data-sn-copy="${c.id}">${window.ICONS.copy}</button>
                                <button class="icon-btn danger" title="${window.t("ctxDelete")}" data-sn-del="${c.id}">${window.ICONS.trash}</button>
                              </div>
                            </div>
                          `;
                        })
                        .join("")}
                    </div>`
                  : `<div style="font-size:12px;color:var(--text-muted);text-align:center;padding:10px">${window.t("noConfigsTitle")}</div>`}
              </div>
            `
            : "";

          return `
            <div class="card sub-card ${isActive ? "active-sub" : ""} ${isExpanded ? "sub-expanded" : ""}">
              <div class="sub-card-head">
                <div style="min-width:0;flex:1">
                  <div class="sub-title">${window.FMT.esc(sub.name)}</div>
                  <div class="sub-url ltr" title="${window.FMT.esc(sub.url)}">${window.FMT.esc(sub.url)}</div>
                </div>
                <div style="display:flex;gap:5px;align-items:center;flex-shrink:0">
                  ${manualCount ? `<span class="badge manual-badge">+${manualCount} ${window.t("subManualTag")}</span>` : ""}
                  <span class="badge proto-vless">${subNodes.length} ${window.t("subNodesCount")}</span>
                </div>
              </div>

              <div class="usage-box">
                <div class="usage-labels">
                  <span>${window.t("subUsed")}: <strong class="mono">${window.FMT.bytes(used)}</strong></span>
                  <span class="mono">${total > 0 ? `${window.FMT.bytes(total)} (${pct}%)` : window.t("subUnlimited")}</span>
                </div>
                <div class="progress-track">
                  <div class="progress-fill ${barClass}" style="width:${total > 0 ? pct : 100}%"></div>
                </div>
              </div>

              <div class="sub-meta-row">
                <span style="color:${exp.expired ? "var(--danger)" : "var(--text-secondary)"}">⏱ ${exp.label}</span>
                <span>🔄 ${window.t("subLastUpdate")}: ${window.FMT.relativeTime(sub.last_updated)}</span>
              </div>

              <div class="sub-actions">
                <button class="btn btn-primary btn-xs" data-sub-connect="${sub.id}">⚡ ${window.t("subConnectAuto")}</button>
                <button class="btn btn-secondary btn-xs" data-sub-toggle="${sub.id}">${isExpanded ? "▴ " + window.t("subHideNodes") : "▾ " + window.t("subViewNodes")} (${subNodes.length})</button>
                <button class="btn btn-indigo btn-xs" data-sub-addcfg="${sub.id}">${window.t("subAddConfig")}</button>
                <button class="btn btn-secondary btn-xs" data-sub-update="${sub.id}">${window.ICONS.refresh} ${window.t("subUpdateNow")}</button>
                <button class="icon-btn" title="${window.t("ctxQr")}" data-sub-qr="${sub.id}">${window.ICONS.qr}</button>
                <button class="icon-btn" title="${window.t("subCopyLink")}" data-sub-copy="${sub.id}">${window.ICONS.copy}</button>
                <button class="icon-btn" title="${window.t("subEdit")}" data-sub-edit="${sub.id}">${window.ICONS.edit}</button>
                <button class="icon-btn danger" title="${window.t("subDelete")}" data-sub-del="${sub.id}">${window.ICONS.trash}</button>
              </div>
              ${inlineNodesHtml}
            </div>
          `;
        }).join("")}</div>`
      : `<div class="card empty-state">
          <div class="empty-icon">📦</div>
          <div class="empty-title">${window.t("noSubsTitle")}</div>
          <div class="empty-desc">${window.t("noSubsDesc")}</div>
          <button class="btn btn-primary" id="btnEmptyAddSub">${window.t("addSub")}</button>
        </div>`;

    el.innerHTML = `
      <div class="view-toolbar">
        <div class="toolbar-group">
          <button class="btn btn-primary btn-sm" id="btnAddSub">${window.ICONS.plus} ${window.t("addSub")}</button>
          <button class="btn btn-secondary btn-sm" id="btnUpdateAllSubs" ${!S.subscriptions.length ? "disabled" : ""}>${window.ICONS.refresh} ${window.t("updateAllSubs")}</button>
        </div>
      </div>
      <div id="pingProgressSlot"></div>
      ${cardsHtml}
    `;
    updatePingProgressDOM();

    document.getElementById("btnAddSub").onclick = () =>
      window.Modals.openSubscriptionEditor(null, refreshLists);
    const emptyAdd = document.getElementById("btnEmptyAddSub");
    if (emptyAdd) emptyAdd.onclick = () => window.Modals.openSubscriptionEditor(null, refreshLists);

    document.getElementById("btnUpdateAllSubs").onclick = async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      try {
        await window.API.post("/api/subscriptions/update-all", {});
        window.toast(window.t("settingsSaved"));
        await refreshLists();
      } catch (err) {
        window.toast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    };

    el.querySelectorAll("[data-sub-connect]").forEach((b) => {
      b.onclick = async () => {
        await connectTo({ sub_id: Number(b.dataset.subConnect), auto_mode: true });
        if (S.state.status === "connected") switchView("home");
      };
    });
    el.querySelectorAll("[data-sub-toggle]").forEach((b) => {
      b.onclick = () => {
        const sid = Number(b.dataset.subToggle);
        if (S.expandedSubIds.has(sid)) S.expandedSubIds.delete(sid);
        else S.expandedSubIds.add(sid);
        renderSubscriptions();
      };
    });
    el.querySelectorAll("[data-sub-addcfg]").forEach((b) => {
      b.onclick = () => {
        const sid = Number(b.dataset.subAddcfg);
        const sub = S.subscriptions.find((s) => s.id === sid);
        window.Modals.openSmartImport(
          async () => {
            S.expandedSubIds.add(sid);
            await refreshLists();
          },
          { subId: sid, subName: sub ? sub.name : "" }
        );
      };
    });
    el.querySelectorAll("[data-sub-open-tbl]").forEach((b) => {
      b.onclick = () => {
        S.cfgTab = `sub:${b.dataset.subOpenTbl}`;
        switchView("configs");
      };
    });
    el.querySelectorAll("[data-sub-ping]").forEach((b) => {
      b.onclick = () => {
        const sid = Number(b.dataset.subPing);
        const ids = S.configs.filter((c) => c.sub_id === sid).map((c) => c.id);
        runPingVisible("tcp", ids);
      };
    });
    el.querySelectorAll("[data-sub-best]").forEach((b) => {
      b.onclick = () => {
        const sid = Number(b.dataset.subBest);
        const ids = S.configs.filter((c) => c.sub_id === sid).map((c) => c.id);
        runFindAndConnectBest(ids, true);
      };
    });
    el.querySelectorAll("[data-sn-conn]").forEach((b) => {
      b.onclick = () => connectTo({ config_id: Number(b.dataset.snConn), auto_mode: false });
    });
    el.querySelectorAll("[data-sn-edit]").forEach((b) => {
      b.onclick = () => {
        const cfg = S.configs.find((c) => c.id === Number(b.dataset.snEdit));
        if (cfg) window.Modals.openConfigEditor(cfg, refreshLists, "form");
      };
    });
    el.querySelectorAll("[data-sn-copy]").forEach((b) => {
      b.onclick = () => {
        const cfg = S.configs.find((c) => c.id === Number(b.dataset.snCopy));
        if (cfg) window.copyText(cfg.raw_uri);
      };
    });
    el.querySelectorAll("[data-sn-del]").forEach((b) => {
      b.onclick = async () => {
        await window.API.del(`/api/configs/${b.dataset.snDel}`);
        await refreshLists();
      };
    });
    el.querySelectorAll("[data-sub-update]").forEach((b) => {
      b.onclick = async () => {
        b.disabled = true;
        try {
          const res = await window.API.post(`/api/subscriptions/${b.dataset.subUpdate}/update`, {});
          window.toast(`${res.subscription.name}: ${res.nodes_count} ${window.t("subNodesCount")}`);
          await refreshLists();
        } catch (err) {
          window.toast(err.message, "error", 4500);
        } finally {
          b.disabled = false;
        }
      };
    });
    el.querySelectorAll("[data-sub-qr]").forEach((b) => {
      b.onclick = () => {
        const sub = S.subscriptions.find((s) => s.id === Number(b.dataset.subQr));
        window.Modals.openQrModal(`/api/subscriptions/${b.dataset.subQr}/qr`, sub ? sub.name : "");
      };
    });
    el.querySelectorAll("[data-sub-copy]").forEach((b) => {
      b.onclick = () => {
        const sub = S.subscriptions.find((s) => s.id === Number(b.dataset.subCopy));
        if (sub) window.copyText(sub.url);
      };
    });
    el.querySelectorAll("[data-sub-edit]").forEach((b) => {
      b.onclick = () => {
        const sub = S.subscriptions.find((s) => s.id === Number(b.dataset.subEdit));
        if (sub) window.Modals.openSubscriptionEditor(sub, refreshLists);
      };
    });
    el.querySelectorAll("[data-sub-del]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm(window.t("confirmDelete"))) return;
        const sid = Number(b.dataset.subDel);
        S.expandedSubIds.delete(sid);
        if (S.cfgTab === `sub:${sid}`) S.cfgTab = "single";
        await window.API.del(`/api/subscriptions/${sid}`);
        await refreshLists();
      };
    });
  }

  /* ==================================================================
     3. CONFIGS VIEW (Strictly Separated Standalone, Custom Groups & Per-Sub Power Table)
     ================================================================== */

  function getActiveConfigSubId() {
    if (S.cfgTab && S.cfgTab.startsWith("sub:")) {
      const sid = Number(S.cfgTab.split(":")[1]);
      if (S.subscriptions.some((s) => s.id === sid)) return sid;
    }
    return null;
  }

  function getActiveConfigGroupId() {
    if (S.cfgTab && S.cfgTab.startsWith("grp:")) {
      const gid = Number(S.cfgTab.split(":")[1]);
      if (S.groups.some((g) => g.id === gid)) return gid;
    }
    return null;
  }

  function getFilteredConfigs() {
    const activeSubId = getActiveConfigSubId();
    const activeGroupId = getActiveConfigGroupId();
    // Strictly isolate standalone configs vs each custom group vs each subscription!
    let list;
    if (activeSubId) {
      list = S.configs.filter((c) => c.sub_id === activeSubId);
    } else if (activeGroupId) {
      list = S.configs.filter((c) => !c.sub_id && c.group_id === activeGroupId);
    } else {
      list = S.configs.filter((c) => !c.sub_id && !c.group_id);
    }

    if (S.cfgProto !== "all") {
      list = list.filter((c) => c.protocol === S.cfgProto);
    }
    if (S.cfgSearch.trim()) {
      const q = S.cfgSearch.trim().toLowerCase();
      list = list.filter(
        (c) =>
          (c.name || "").toLowerCase().includes(q) ||
          (c.address || "").toLowerCase().includes(q) ||
          (c.protocol || "").toLowerCase().includes(q)
      );
    }

    const pingVal = (v) => (v > 0 ? v : v === -1 ? 999999 : 500000);
    if (S.cfgSort === "tcp") {
      list.sort((a, b) => Number(b.is_pinned) - Number(a.is_pinned) || pingVal(a.tcp_ping) - pingVal(b.tcp_ping));
    } else if (S.cfgSort === "real") {
      list.sort((a, b) => Number(b.is_pinned) - Number(a.is_pinned) || pingVal(a.real_delay) - pingVal(b.real_delay));
    } else if (S.cfgSort === "name") {
      list.sort((a, b) => (a.name || "").localeCompare(b.name || ""));
    } else if (S.cfgSort === "proto") {
      list.sort((a, b) => (a.protocol || "").localeCompare(b.protocol || ""));
    }
    return list;
  }

  async function runPingVisible(kind, specificIds = null) {
    const ids = specificIds || getFilteredConfigs().map((c) => c.id);
    if (!ids.length) return;
    S.testingBusy = true;
    S.pingProgress = { active: true, done: 0, total: ids.length, passed: 0, kind };
    updatePingProgressDOM();
    window.toast(window.t("toastPingStarted"));
    try {
      await window.API.post(kind === "tcp" ? "/api/test/tcp" : "/api/test/real", { ids });
    } catch (e) {
      S.testingBusy = false;
      S.pingProgress.active = false;
      updatePingProgressDOM();
      window.toast(window.FMT.translateError(e.message), "error", 4500);
    }
  }

  function renderConfigs() {
    const el = document.getElementById("viewContainer");
    const activeSubId = getActiveConfigSubId();
    const activeGroupId = getActiveConfigGroupId();
    if (!activeSubId && !activeGroupId && S.cfgTab !== "single") S.cfgTab = "single";
    const activeSubObj = activeSubId ? S.subscriptions.find((s) => s.id === activeSubId) : null;
    const activeGroupObj = activeGroupId ? S.groups.find((g) => g.id === activeGroupId) : null;

    const singleCount = S.configs.filter((c) => !c.sub_id && !c.group_id).length;
    const filtered = getFilteredConfigs();
    const activeId = S.state.status === "connected" ? S.state.active_config_id : null;
    const allChecked = filtered.length > 0 && filtered.every((c) => S.selectedIds.has(c.id));

    // Strictly separate tabs: Manual Configs + User-Created Custom Groups + Subscriptions + New Group button
    const tabsHtml = `
      <button class="group-tab single-tab ${!activeSubId && !activeGroupId ? "active" : ""}" data-gtab="single">⚡ ${window.t("tabSingle")}<span class="chip-count">${singleCount}</span></button>
      ${S.groups
        .map((g) => {
          const cnt = S.configs.filter((c) => !c.sub_id && c.group_id === g.id).length;
          return `<button class="group-tab custom-grp-tab ${activeGroupId === g.id ? "active" : ""}" data-gtab="grp:${g.id}">${window.FMT.esc(g.icon || "📁")} ${window.FMT.esc(g.name)}<span class="chip-count">${cnt}</span></button>`;
        })
        .join("")}
      ${S.subscriptions
        .map((s) => {
          const cnt = S.configs.filter((c) => c.sub_id === s.id).length;
          return `<button class="group-tab ${activeSubId === s.id ? "active" : ""}" data-gtab="sub:${s.id}">📦 ${window.FMT.esc(s.name)}<span class="chip-count">${cnt}</span></button>`;
        })
        .join("")}
      <button class="group-tab group-tab-add" id="btnNewConfigGroup">${window.t("addGroupBtn")}</button>
    `;

    const activeGroupBarHtml = activeGroupObj
      ? `<div class="group-active-bar">
          <span style="font-size:12.5px;font-weight:700">${window.FMT.esc(activeGroupObj.icon || "📁")} ${window.FMT.esc(activeGroupObj.name)}</span>
          <div style="display:flex;gap:6px">
            <button class="btn btn-secondary btn-xs" id="btnEditCurGroup">${window.ICONS.edit} ${window.t("subEdit")}</button>
            <button class="btn btn-danger btn-xs" id="btnDelCurGroup">${window.ICONS.trash} ${window.t("subDelete")}</button>
          </div>
        </div>`
      : "";

    const bulkHtml = S.selectedIds.size
      ? `<div class="bulk-bar">
          <span>${S.selectedIds.size} ${window.t("selectedCount")}</span>
          <div class="toolbar-group">
            <button class="btn btn-indigo btn-xs" id="btnBulkTcp">${window.t("testSelectedTcp")}</button>
            <button class="btn btn-secondary btn-xs" id="btnBulkCopy">${window.t("copySelected")}</button>
            <button class="btn btn-danger btn-xs" id="btnBulkDel">${window.t("deleteSelected")}</button>
            <button class="btn btn-ghost btn-xs" id="btnBulkClear">${window.t("clearSelection")}</button>
          </div>
        </div>`
      : "";

    const addBtnLabel = activeSubId
      ? window.t("addConfigToThisSub")
      : activeGroupId
      ? window.t("addConfigToGroup")
      : window.t("addSingleConfig");

    const rowsHtml = filtered.length
      ? `<div class="table-wrap">
          <table class="data-table compact-table">
            <thead>
              <tr>
                <th class="col-chk"><input type="checkbox" id="chkAllRows" ${allChecked ? "checked" : ""} /></th>
                <th class="col-pin">★</th>
                <th class="col-proto">${window.t("colProto")}</th>
                <th class="col-main">${window.t("colName")} / ${window.t("colAddress")}</th>
                <th class="col-ping">${window.t("colTcp")}</th>
                <th class="col-acts" style="text-align:end">${window.t("colActions")}</th>
              </tr>
            </thead>
            <tbody>
              ${filtered
                .map((c) => {
                  const isAct = activeId === c.id;
                  const isSel = S.selectedIds.has(c.id);
                  const transport = `${(c.network || "tcp").toUpperCase()}${c.security && c.security !== "none" ? "+" + c.security.toUpperCase() : ""}`;
                  const shortProto = c.protocol === "shadowsocks" ? "SS" : c.protocol === "hysteria2" ? "HY2" : c.protocol === "wireguard" ? "WG" : c.protocol;
                  return `
                    <tr data-cid="${c.id}" class="${isAct ? "row-active" : ""} ${isSel ? "row-selected" : ""}">
                      <td class="col-chk" onclick="event.stopPropagation()"><input type="checkbox" class="row-chk" data-id="${c.id}" ${isSel ? "checked" : ""} /></td>
                      <td class="col-pin" onclick="event.stopPropagation()"><button class="pin-star ${c.is_pinned ? "pinned" : ""}" data-pin="${c.id}">★</button></td>
                      <td class="col-proto"><span class="badge proto-${c.protocol}" title="${window.FMT.esc(c.protocol)}">${shortProto}</span></td>
                      <td class="col-main">
                        <div class="cfg-main-cell">
                          <div class="cfg-main-top">
                            ${isAct ? `<span class="status-dot connected"></span>` : ""}
                            <span data-geo-cell="${c.id}" class="cfg-flag-slot">${window.Flags.svg(c, "sm")}</span>
                            <span class="node-name-txt" title="${window.FMT.esc(c.name)}">${window.FMT.esc(window.Flags.stripFlagEmoji(c.name))}</span>
                            ${activeSubId && c.is_manual ? `<span class="badge manual-badge">${window.t("subManualTag")}</span>` : ""}
                          </div>
                          <div class="cfg-sub-meta mono" title="${window.FMT.esc(c.address)}:${c.port} • ${window.FMT.esc(transport)}">
                            ${window.FMT.esc(c.address)}:${c.port} • ${window.FMT.esc(transport)}
                          </div>
                        </div>
                      </td>
                      <td class="col-ping" data-ping-tcp="${c.id}">${window.FMT.pingHtml(c.tcp_ping)}</td>
                      <td class="col-acts" onclick="event.stopPropagation()">
                        <div class="row-actions">
                          <button class="icon-btn" title="${window.t("ctxConnect")}" data-act-conn="${c.id}">${window.ICONS.play}</button>
                          <button class="icon-btn" title="${window.t("ctxEdit")}" data-act-edit="${c.id}">${window.ICONS.edit}</button>
                          <button class="icon-btn" title="${window.t("ctxCopyUri")}" data-act-copy="${c.id}">${window.ICONS.copy}</button>
                          <button class="icon-btn" title="${window.t("moreActions")}" data-act-more="${c.id}">${window.ICONS.dots}</button>
                        </div>
                      </td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
        <div style="margin-top:8px;font-size:11.5px;color:var(--text-muted)">${window.t("doubleClickHint")}</div>`
      : `<div class="card empty-state">
          <div class="empty-icon">🛰️</div>
          <div class="empty-title">${window.t("noConfigsTitle")}</div>
          <div class="empty-desc">${window.t("noConfigsDesc")}</div>
          <div class="toolbar-group">
            <button class="btn btn-primary btn-sm" id="btnEmptyAddCfg">${addBtnLabel}</button>
            <button class="btn btn-secondary btn-sm" id="btnEmptyImport">${window.t("importTextBtn")}</button>
          </div>
        </div>`;

    el.innerHTML = `
      <div class="group-tabs">${tabsHtml}</div>
      ${activeGroupBarHtml}

      <div class="view-toolbar compact-toolbar">
        <div class="toolbar-group">
          <button class="btn btn-primary btn-sm" id="btnNewSingleCfg">${window.ICONS.plus} ${addBtnLabel}</button>
          <button class="btn btn-secondary btn-sm" id="btnImportText">${window.t("importTextBtn")}</button>
          <button class="btn btn-indigo btn-sm" id="btnTcpPingAll">⚡ ${window.t("tcpPingBtn")}</button>
          <button class="btn btn-secondary btn-sm" id="btnFindBestCfg" ${S.findingBest ? "disabled" : ""}>🏆 ${window.t("findBestBtn")}</button>
          <button class="btn btn-secondary btn-sm" id="btnDetectFlags">🌐 ${window.t("detectFlagsBtn")}</button>
          <button class="btn btn-ghost btn-sm" id="btnDedup">${window.t("dedupBtn")}</button>
          <button class="btn btn-ghost btn-sm" id="btnRemoveDead">${window.t("removeDeadBtn")}</button>
        </div>

        <div class="toolbar-group">
          <input id="cfgSearchInput" class="input" style="width:155px" value="${window.FMT.esc(S.cfgSearch)}" placeholder="${window.FMT.esc(window.t("searchPlaceholder"))}" />
          <select id="cfgProtoSelect" class="select" style="width:115px">
            <option value="all">${window.t("filterAllProtos")}</option>
            ${["vless", "vmess", "trojan", "shadowsocks", "hysteria2", "tuic", "anytls", "wireguard", "socks"]
              .map((p) => `<option value="${p}" ${S.cfgProto === p ? "selected" : ""}>${p.toUpperCase()}</option>`)
              .join("")}
          </select>
          <select id="cfgSortSelect" class="select" style="width:135px">
            <option value="default" ${S.cfgSort === "default" ? "selected" : ""}>${window.t("sortDefault")}</option>
            <option value="tcp" ${S.cfgSort === "tcp" ? "selected" : ""}>${window.t("sortTcp")}</option>
            <option value="name" ${S.cfgSort === "name" ? "selected" : ""}>${window.t("sortName")}</option>
            <option value="proto" ${S.cfgSort === "proto" ? "selected" : ""}>${window.t("sortProto")}</option>
          </select>
        </div>
      </div>

      <div id="pingProgressSlot"></div>
      ${bulkHtml}
      ${rowsHtml}
    `;
    updatePingProgressDOM();

    // Bind Group Tabs + New Group button
    el.querySelectorAll("[data-gtab]").forEach((b) => {
      b.onclick = () => {
        S.cfgTab = b.dataset.gtab;
        S.selectedIds.clear();
        renderConfigs();
      };
    });
    const btnNewGrp = document.getElementById("btnNewConfigGroup");
    if (btnNewGrp) {
      btnNewGrp.onclick = () =>
        window.Modals.openGroupEditor(null, async (created) => {
          await refreshLists();
          if (created && created.id) {
            S.cfgTab = `grp:${created.id}`;
            renderConfigs();
          }
        });
    }
    const btnEditGrp = document.getElementById("btnEditCurGroup");
    if (btnEditGrp && activeGroupObj) {
      btnEditGrp.onclick = () => window.Modals.openGroupEditor(activeGroupObj, refreshLists);
    }
    const btnDelGrp = document.getElementById("btnDelCurGroup");
    if (btnDelGrp && activeGroupObj) {
      btnDelGrp.onclick = async () => {
        if (!confirm(window.t("deleteGroupConfirm"))) return;
        await window.API.del(`/api/groups/${activeGroupObj.id}`);
        S.cfgTab = "single";
        await refreshLists();
      };
    }

    const openAddFormHere = () =>
      window.Modals.openConfigEditor(null, refreshLists, "form", activeSubId, activeGroupId);
    const openImportHere = () =>
      window.Modals.openSmartImport(
        refreshLists,
        activeSubId
          ? { subId: activeSubId, subName: activeSubObj ? activeSubObj.name : "" }
          : activeGroupId
          ? { groupId: activeGroupId, groupName: activeGroupObj ? activeGroupObj.name : "" }
          : {}
      );

    // Toolbar actions
    document.getElementById("btnNewSingleCfg").onclick = openAddFormHere;
    document.getElementById("btnImportText").onclick = openImportHere;
    document.getElementById("btnTcpPingAll").onclick = () => runPingVisible("tcp");
    document.getElementById("btnFindBestCfg").onclick = () =>
      runFindAndConnectBest(filtered.map((c) => c.id), true);
    document.getElementById("btnDetectFlags").onclick = async () => {
      const ids = filtered.map((c) => c.id);
      if (!ids.length) return;
      window.toast(window.t("detectingFlags"));
      await window.API.post("/api/configs/resolve-geo", { ids });
    };

    const scopeBody = () =>
      activeSubId
        ? { sub_id: activeSubId }
        : activeGroupId
        ? { group_id: activeGroupId }
        : { only_single: true };

    document.getElementById("btnDedup").onclick = async () => {
      const res = await window.API.post("/api/configs/dedup", scopeBody());
      window.toast(`${res.deleted} ${window.t("toastRemoved")}`);
      await refreshLists();
    };
    document.getElementById("btnRemoveDead").onclick = async () => {
      const res = await window.API.post("/api/configs/remove-dead", scopeBody());
      window.toast(`${res.deleted} ${window.t("toastRemoved")}`);
      await refreshLists();
    };

    const searchInp = document.getElementById("cfgSearchInput");
    searchInp.oninput = () => {
      S.cfgSearch = searchInp.value;
      renderConfigs();
      const ref = document.getElementById("cfgSearchInput");
      if (ref) {
        ref.focus();
        ref.setSelectionRange(ref.value.length, ref.value.length);
      }
    };
    document.getElementById("cfgProtoSelect").onchange = (e) => {
      S.cfgProto = e.target.value;
      renderConfigs();
    };
    document.getElementById("cfgSortSelect").onchange = (e) => {
      S.cfgSort = e.target.value;
      renderConfigs();
    };

    const empAdd = document.getElementById("btnEmptyAddCfg");
    if (empAdd) empAdd.onclick = openAddFormHere;
    const empImp = document.getElementById("btnEmptyImport");
    if (empImp) empImp.onclick = openImportHere;

    // Checkboxes & Bulk bar
    const chkAll = document.getElementById("chkAllRows");
    if (chkAll) {
      chkAll.onchange = () => {
        if (chkAll.checked) filtered.forEach((c) => S.selectedIds.add(c.id));
        else filtered.forEach((c) => S.selectedIds.delete(c.id));
        renderConfigs();
      };
    }
    el.querySelectorAll(".row-chk").forEach((chk) => {
      chk.onchange = () => {
        const id = Number(chk.dataset.id);
        if (chk.checked) S.selectedIds.add(id);
        else S.selectedIds.delete(id);
        renderConfigs();
      };
    });
    if (S.selectedIds.size) {
      const selArr = Array.from(S.selectedIds);
      document.getElementById("btnBulkTcp").onclick = () => runPingVisible("tcp", selArr);
      document.getElementById("btnBulkCopy").onclick = async () => {
        const res = await window.API.post("/api/configs/export", { ids: selArr, copy: true });
        window.toast(`${window.t("copied")} (${res.count})`);
      };
      document.getElementById("btnBulkDel").onclick = async () => {
        if (!confirm(window.t("confirmDelete"))) return;
        await window.API.post("/api/configs/batch-delete", { ids: selArr });
        S.selectedIds.clear();
        await refreshLists();
      };
      document.getElementById("btnBulkClear").onclick = () => {
        S.selectedIds.clear();
        renderConfigs();
      };
    }

    // Row actions, Double-click connect, Right-click context menu
    const showRowMenu = (cfg, x, y) => {
      let i = 0;
      window.ContextMenu.show(x, y, [
        { _idx: ++i, label: window.t("ctxConnect"), icon: window.ICONS.play, action: () => connectTo({ config_id: cfg.id, auto_mode: false }) },
        { sep: true },
        { _idx: ++i, label: window.t("ctxEdit"), icon: window.ICONS.edit, action: () => window.Modals.openConfigEditor(cfg, refreshLists, "form") },
        { _idx: ++i, label: window.t("ctxEditJson"), icon: window.ICONS.logs, action: () => window.Modals.openConfigEditor(cfg, refreshLists, "json") },
        { _idx: ++i, label: window.t("ctxPreviewCore"), icon: window.ICONS.cores, action: () => window.Modals.openCoreJsonPreview(cfg.id) },
        { sep: true },
        { _idx: ++i, label: window.t("ctxTcpPing"), icon: window.ICONS.zap, action: () => runPingVisible("tcp", [cfg.id]) },
        { _idx: ++i, label: window.t("ctxRealDelay"), icon: window.ICONS.zap, action: () => runPingVisible("real", [cfg.id]) },
        { sep: true },
        { _idx: ++i, label: window.t("ctxCopyUri"), icon: window.ICONS.copy, action: () => window.copyText(cfg.raw_uri) },
        { _idx: ++i, label: window.t("ctxQr"), icon: window.ICONS.qr, action: () => window.Modals.openQrModal(`/api/configs/${cfg.id}/qr`, cfg.name) },
        {
          _idx: ++i,
          label: window.t("ctxDuplicate"),
          action: async () => {
            await window.API.post(`/api/configs/${cfg.id}/duplicate`, {});
            await refreshLists();
          },
        },
        {
          _idx: ++i,
          label: cfg.is_pinned ? window.t("ctxUnpin") : window.t("ctxPin"),
          action: async () => {
            await window.API.post(`/api/configs/${cfg.id}/pin`, {});
            await refreshLists();
          },
        },
        { sep: true },
        {
          _idx: ++i,
          label: window.t("ctxDelete"),
          icon: window.ICONS.trash,
          danger: true,
          action: async () => {
            await window.API.del(`/api/configs/${cfg.id}`);
            S.selectedIds.delete(cfg.id);
            await refreshLists();
          },
        },
      ]);
    };

    el.querySelectorAll("tbody tr[data-cid]").forEach((tr) => {
      const id = Number(tr.dataset.cid);
      const cfg = S.configs.find((c) => c.id === id);
      if (!cfg) return;
      tr.ondblclick = () => connectTo({ config_id: cfg.id, auto_mode: false });
      tr.oncontextmenu = (e) => {
        e.preventDefault();
        showRowMenu(cfg, e.clientX, e.clientY);
      };
    });

    el.querySelectorAll("[data-pin]").forEach((b) => {
      b.onclick = async () => {
        await window.API.post(`/api/configs/${b.dataset.pin}/pin`, {});
        await refreshLists();
      };
    });
    el.querySelectorAll("[data-act-conn]").forEach((b) => {
      b.onclick = () => connectTo({ config_id: Number(b.dataset.actConn), auto_mode: false });
    });
    el.querySelectorAll("[data-act-edit]").forEach((b) => {
      b.onclick = () => {
        const cfg = S.configs.find((c) => c.id === Number(b.dataset.actEdit));
        if (cfg) window.Modals.openConfigEditor(cfg, refreshLists, "form");
      };
    });
    el.querySelectorAll("[data-act-qr]").forEach((b) => {
      b.onclick = () => {
        const cfg = S.configs.find((c) => c.id === Number(b.dataset.actQr));
        window.Modals.openQrModal(`/api/configs/${b.dataset.actQr}/qr`, cfg ? cfg.name : "");
      };
    });
    el.querySelectorAll("[data-act-copy]").forEach((b) => {
      b.onclick = () => {
        const cfg = S.configs.find((c) => c.id === Number(b.dataset.actCopy));
        if (cfg) window.copyText(cfg.raw_uri);
      };
    });
    el.querySelectorAll("[data-act-more]").forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        const cfg = S.configs.find((c) => c.id === Number(b.dataset.actMore));
        const r = b.getBoundingClientRect();
        if (cfg) showRowMenu(cfg, r.left, r.bottom + 4);
      };
    });
  }

  /* ==================================================================
     3.5. BYPASS & BLOCK VIEW (Links/Sites/IPs + Windows Apps .exe)
     ================================================================== */

  function renderBypass() {
    const el = document.getElementById("viewContainer");
    const allBypassRules = S.routing_rules.filter((r) => r.action === "direct" || r.action === "block");
    const filtered = allBypassRules.filter((r) => {
      if (S.bypassFilter === "app") return r.rule_type === "app";
      if (S.bypassFilter === "link") return r.rule_type !== "app";
      return true;
    });
    const appCnt = allBypassRules.filter((r) => r.rule_type === "app").length;
    const linkCnt = allBypassRules.filter((r) => r.rule_type !== "app").length;

    const listHtml = filtered.length
      ? `<div class="bypass-rule-list">
          ${filtered
            .map((r) => {
              const isApp = r.rule_type === "app";
              const isBlock = r.action === "block";
              const displayVal = String(r.value || "").replace(/domain:/g, "");
              return `
                <div class="bypass-rule-row ${r.enabled ? "" : "is-off"}">
                  <div class="bypass-rule-left">
                    <label class="switch">
                      <input type="checkbox" data-bp-toggle="${r.id}" ${r.enabled ? "checked" : ""} />
                      <span class="switch-slider"></span>
                    </label>
                    <span class="badge ${isApp ? "proto-hysteria2" : "proto-vmess"}">${isApp ? "APP" : r.rule_type.toUpperCase()}</span>
                    <div class="bypass-rule-texts">
                      <div class="bypass-rule-name">${window.FMT.esc(r.name || displayVal)}</div>
                      <div class="bypass-rule-val mono" title="${window.FMT.esc(displayVal)}">${window.FMT.esc(displayVal)}</div>
                    </div>
                  </div>
                  <div class="bypass-rule-right">
                    <button class="btn btn-xs ${isBlock ? "btn-danger" : "btn-secondary"}" data-bp-flip="${r.id}" data-cur-act="${r.action}">
                      ${isBlock ? "🚫 " + window.t("bypassModeBlock") : "↪ " + window.t("bypassModeDirect")}
                    </button>
                    <button class="icon-btn danger" data-bp-del="${r.id}">${window.ICONS.trash}</button>
                  </div>
                </div>
              `;
            })
            .join("")}
        </div>`
      : `<div class="empty-state" style="padding:26px 12px">
          <div class="empty-icon">🛡️</div>
          <div class="empty-desc">${window.t("bypassEmpty")}</div>
        </div>`;

    el.innerHTML = `
      <div class="bypass-wrap">
        <div class="bypass-hero-note">
          <span>🛡️ ${window.t("bypassHeroDesc")}</span>
        </div>

        <div class="bypass-add-grid">
          <!-- Add Link / Site / IP Card -->
          <div class="card bypass-add-card">
            <div class="bypass-card-title">🌐 ${window.t("bypassLinkCardTitle")}</div>
            <input id="bpLinkInput" class="input ltr" placeholder="${window.FMT.esc(window.t("bypassLinkPlaceholder"))}" />
            <div class="bypass-card-controls">
              <div class="segmented" id="bpLinkModeSeg">
                <button type="button" class="seg-btn active" data-bmode="direct">${window.t("bypassModeDirect")}</button>
                <button type="button" class="seg-btn" data-bmode="block">${window.t("bypassModeBlock")}</button>
              </div>
              <button class="btn btn-primary btn-sm" id="btnAddBypassLink">${window.ICONS.plus} ${window.t("bypassAddBtn")}</button>
            </div>
          </div>

          <!-- Add Windows App (.exe) Card -->
          <div class="card bypass-add-card">
            <div class="bypass-card-title">💻 ${window.t("bypassAppCardTitle")}</div>
            <div style="display:flex;gap:6px">
              <input id="bpAppInput" class="input ltr" style="flex:1;min-width:0" placeholder="${window.FMT.esc(window.t("bypassAppPlaceholder"))}" />
              <button class="btn btn-secondary btn-sm" type="button" id="btnBrowseAppExe" title="${window.t("bypassBrowseExe")}">📂 .exe</button>
              <button class="btn btn-indigo btn-sm" type="button" id="btnPickRunningApps">⚡ ${window.t("bypassRunningApps")}</button>
            </div>
            <div class="bypass-card-controls">
              <div class="segmented" id="bpAppModeSeg">
                <button type="button" class="seg-btn active" data-bmode="direct">${window.t("bypassModeDirect")}</button>
                <button type="button" class="seg-btn" data-bmode="block">${window.t("bypassModeBlock")}</button>
              </div>
              <button class="btn btn-primary btn-sm" id="btnAddBypassApp">${window.ICONS.plus} ${window.t("bypassAddBtn")}</button>
            </div>
            <div class="bypass-core-hint">ℹ️ ${window.t("bypassAppCoreNote")}</div>
          </div>
        </div>

        <!-- Registered Rules List -->
        <div class="card">
          <div class="view-toolbar" style="margin-bottom:12px">
            <h3 style="font-size:14px">${window.t("bypassRulesListTitle")} (${allBypassRules.length})</h3>
            <div class="segmented">
              <button class="seg-btn ${S.bypassFilter === "all" ? "active" : ""}" data-bp-filt="all">${window.t("bypassFilterAll")} (${allBypassRules.length})</button>
              <button class="seg-btn ${S.bypassFilter === "app" ? "active" : ""}" data-bp-filt="app">${window.t("bypassFilterApps")} (${appCnt})</button>
              <button class="seg-btn ${S.bypassFilter === "link" ? "active" : ""}" data-bp-filt="link">${window.t("bypassFilterLinks")} (${linkCnt})</button>
            </div>
          </div>
          ${listHtml}
        </div>
      </div>
    `;

    // Segmented mode helpers
    let linkMode = "direct";
    let appMode = "direct";
    el.querySelectorAll("#bpLinkModeSeg .seg-btn").forEach((b) => {
      b.onclick = () => {
        linkMode = b.dataset.bmode;
        el.querySelectorAll("#bpLinkModeSeg .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      };
    });
    el.querySelectorAll("#bpAppModeSeg .seg-btn").forEach((b) => {
      b.onclick = () => {
        appMode = b.dataset.bmode;
        el.querySelectorAll("#bpAppModeSeg .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      };
    });

    const addRuleNow = async (ruleType, rawVal, action) => {
      const val = (rawVal || "").trim();
      if (!val) return window.toast(window.t("errEmptyInput"), "warn");
      try {
        await window.API.post("/api/routing", {
          name: "",
          rule_type: ruleType,
          value: val,
          action,
          enabled: true,
        });
        window.toast(window.t("bypassAddedToast"));
        S.routing_rules = await window.API.get("/api/routing");
        updateChromeStatus();
        renderBypass();
      } catch (err) {
        window.toast(window.FMT.translateError(err.message), "error");
      }
    };

    const linkInp = document.getElementById("bpLinkInput");
    document.getElementById("btnAddBypassLink").onclick = () => addRuleNow("domain", linkInp.value, linkMode);
    linkInp.onkeydown = (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        addRuleNow("domain", linkInp.value, linkMode);
      }
    };

    const appInp = document.getElementById("bpAppInput");
    document.getElementById("btnAddBypassApp").onclick = () => addRuleNow("app", appInp.value, appMode);
    appInp.onkeydown = (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        addRuleNow("app", appInp.value, appMode);
      }
    };

    document.getElementById("btnBrowseAppExe").onclick = async () => {
      try {
        const res = await window.API.post("/api/system/browse-app", {});
        if (res.name) {
          appInp.value = res.name;
          appInp.focus();
        }
      } catch {}
    };

    document.getElementById("btnPickRunningApps").onclick = async () => {
      try {
        const data = await window.API.get("/api/system/apps");
        const apps = data.apps || [];
        const renderAppItems = (q = "") => {
          const ql = q.trim().toLowerCase();
          const list = ql ? apps.filter((a) => a.name.toLowerCase().includes(ql)) : apps;
          if (!list.length) {
            return `<div style="text-align:center;color:var(--text-muted);padding:18px">${window.t("bypassNoRunningApps")}</div>`;
          }
          return list
            .map(
              (a) => `
              <div class="running-app-item">
                <span class="mono" style="font-size:12.5px;font-weight:600">${window.FMT.esc(a.name)}</span>
                <div style="display:flex;gap:6px">
                  <button class="btn btn-primary btn-xs" data-pick-app="${window.FMT.esc(a.name)}" data-pick-act="direct">${window.t("bypassModeDirect")}</button>
                  <button class="btn btn-danger btn-xs" data-pick-app="${window.FMT.esc(a.name)}" data-pick-act="block">${window.t("bypassModeBlock")}</button>
                </div>
              </div>`
            )
            .join("");
        };

        window.Modal.open(`
          <div class="modal-header">
            <div class="modal-title">💻 ${window.t("bypassRunningModalTitle")}</div>
            <button class="icon-btn" onclick="Modal.close()">✕</button>
          </div>
          <div class="modal-body">
            <input id="runAppSearch" class="input" placeholder="${window.FMT.esc(window.t("bypassRunningSearch"))}" />
            <div class="running-app-list" id="runAppList">${renderAppItems()}</div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-secondary" onclick="Modal.close()">${window.t("close")}</button>
          </div>
        `);

        const bindPickBtns = () => {
          document.querySelectorAll("[data-pick-app]").forEach((btn) => {
            btn.onclick = async () => {
              const name = btn.dataset.pickApp;
              const act = btn.dataset.pickAct;
              window.Modal.close();
              await addRuleNow("app", name, act);
            };
          });
        };
        bindPickBtns();
        document.getElementById("runAppSearch").oninput = (e) => {
          document.getElementById("runAppList").innerHTML = renderAppItems(e.target.value);
          bindPickBtns();
        };
      } catch (err) {
        window.toast(err.message, "error");
      }
    };

    el.querySelectorAll("[data-bp-filt]").forEach((b) => {
      b.onclick = () => {
        S.bypassFilter = b.dataset.bpFilt;
        renderBypass();
      };
    });

    el.querySelectorAll("[data-bp-toggle]").forEach((chk) => {
      chk.onchange = async () => {
        await window.API.put(`/api/routing/${chk.dataset.bpToggle}`, { enabled: chk.checked });
        S.routing_rules = await window.API.get("/api/routing");
        updateChromeStatus();
        renderBypass();
      };
    });

    el.querySelectorAll("[data-bp-flip]").forEach((btn) => {
      btn.onclick = async () => {
        const nextAct = btn.dataset.curAct === "block" ? "direct" : "block";
        await window.API.put(`/api/routing/${btn.dataset.bpFlip}`, { action: nextAct });
        S.routing_rules = await window.API.get("/api/routing");
        updateChromeStatus();
        renderBypass();
      };
    });

    el.querySelectorAll("[data-bp-del]").forEach((btn) => {
      btn.onclick = async () => {
        await window.API.del(`/api/routing/${btn.dataset.bpDel}`);
        S.routing_rules = await window.API.get("/api/routing");
        updateChromeStatus();
        renderBypass();
      };
    });
  }

  /* ==================================================================
     4. ROUTING VIEW (Iran Bypass + Custom Rules)
     ================================================================== */

  function renderRouting() {
    const el = document.getElementById("viewContainer");
    const preset = S.settings.routing_preset || "bypass_iran";
    const presets = [
      { id: "bypass_iran", title: window.t("presetBypassIran"), desc: window.t("presetBypassIranDesc") },
      { id: "global", title: window.t("presetGlobal"), desc: window.t("presetGlobalDesc") },
      { id: "bypass_lan", title: window.t("presetBypassLan"), desc: window.t("presetBypassLanDesc") },
      { id: "direct", title: window.t("presetDirect"), desc: window.t("presetDirectDesc") },
    ];

    el.innerHTML = `
      <div style="max-width:1080px">
        <h3 style="margin-bottom:10px;font-size:14.5px">${window.t("routingPresetsTitle")}</h3>
        <div class="preset-grid">
          ${presets
            .map(
              (p) => `
              <button class="preset-card ${preset === p.id ? "active" : ""}" data-preset="${p.id}">
                <div class="preset-title">${p.title}</div>
                <div class="preset-desc">${p.desc}</div>
              </button>`
            )
            .join("")}
        </div>

        <div class="card" style="margin-bottom:18px;display:flex;align-items:center;justify-content:space-between;gap:12px">
          <div style="font-weight:600;font-size:13.5px">🛡️ ${window.t("adblockToggle")}</div>
          <label class="switch">
            <input type="checkbox" id="chkAdblock" ${S.settings.adblock_enabled ? "checked" : ""} />
            <span class="switch-slider"></span>
          </label>
        </div>

        <div class="card">
          <div class="view-toolbar" style="margin-bottom:12px">
            <h3 style="font-size:14.5px">${window.t("customRulesTitle")}</h3>
            <button class="btn btn-primary btn-sm" id="btnAddRule">${window.ICONS.plus} ${window.t("addRule")}</button>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th style="width:52px">On</th>
                  <th>${window.t("ruleName")}</th>
                  <th>${window.t("ruleType")}</th>
                  <th>${window.t("ruleValue")}</th>
                  <th>${window.t("ruleAction")}</th>
                  <th style="width:56px"></th>
                </tr>
              </thead>
              <tbody>
                ${S.routing_rules
                  .map(
                    (r) => `
                    <tr>
                      <td>
                        <label class="switch">
                          <input type="checkbox" data-rule-toggle="${r.id}" ${r.enabled ? "checked" : ""} />
                          <span class="switch-slider"></span>
                        </label>
                      </td>
                      <td style="font-weight:600">${window.FMT.esc(r.name)}</td>
                      <td><span class="badge proto-vmess">${r.rule_type}</span></td>
                      <td class="mono" style="font-size:12px;color:var(--text-secondary);word-break:break-word;overflow-wrap:anywhere">${window.FMT.esc(r.value)}</td>
                      <td>
                        <span class="badge ${r.action === "proxy" ? "proto-vless" : r.action === "block" ? "proto-trojan" : "proto-shadowsocks"}">
                          ${r.action === "proxy" ? window.t("actionProxy") : r.action === "block" ? window.t("actionBlock") : window.t("actionDirect")}
                        </span>
                      </td>
                      <td><button class="icon-btn danger" data-rule-del="${r.id}">${window.ICONS.trash}</button></td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    el.querySelectorAll("[data-preset]").forEach((btn) => {
      btn.onclick = async () => {
        S.settings = await window.API.put("/api/settings", { routing_preset: btn.dataset.preset });
        window.toast(window.t("settingsSaved"));
        renderRouting();
      };
    });

    document.getElementById("chkAdblock").onchange = async (e) => {
      S.settings = await window.API.put("/api/settings", { adblock_enabled: e.target.checked });
      window.toast(window.t("settingsSaved"));
    };

    el.querySelectorAll("[data-rule-toggle]").forEach((chk) => {
      chk.onchange = async () => {
        await window.API.put(`/api/routing/${chk.dataset.ruleToggle}`, { enabled: chk.checked });
        S.routing_rules = await window.API.get("/api/routing");
      };
    });

    el.querySelectorAll("[data-rule-del]").forEach((btn) => {
      btn.onclick = async () => {
        await window.API.del(`/api/routing/${btn.dataset.ruleDel}`);
        S.routing_rules = await window.API.get("/api/routing");
        renderRouting();
      };
    });

    document.getElementById("btnAddRule").onclick = () => {
      window.Modal.open(`
        <div class="modal-header">
          <div class="modal-title">${window.t("addRule")}</div>
          <button class="icon-btn" onclick="Modal.close()">✕</button>
        </div>
        <div class="modal-body">
          <div class="form-grid">
            <div class="form-field full">
              <label class="form-label">${window.t("ruleName")}</label>
              <input id="rlName" class="input" placeholder="e.g. Work Domains" />
            </div>
            <div class="form-field">
              <label class="form-label">${window.t("ruleType")}</label>
              <select id="rlType" class="select">
                <option value="domain">${window.t("typeDomain")}</option>
                <option value="app">${window.t("typeApp")}</option>
                <option value="ip">${window.t("typeIp")}</option>
                <option value="port">${window.t("typePort")}</option>
              </select>
            </div>
            <div class="form-field">
              <label class="form-label">${window.t("ruleAction")}</label>
              <select id="rlAct" class="select">
                <option value="direct">${window.t("actionDirect")}</option>
                <option value="proxy">${window.t("actionProxy")}</option>
                <option value="block">${window.t("actionBlock")}</option>
              </select>
            </div>
            <div class="form-field full">
              <label class="form-label">${window.t("ruleValue")} *</label>
              <input id="rlVal" class="input ltr" placeholder="domain:example.com, keyword:bank, geosite:ir" />
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" onclick="Modal.close()">${window.t("cancel")}</button>
          <button class="btn btn-primary" id="btnSaveRule">${window.t("save")}</button>
        </div>
      `);
      document.getElementById("btnSaveRule").onclick = async () => {
        const val = document.getElementById("rlVal").value.trim();
        if (!val) return window.toast(window.t("errEmptyInput"), "warn");
        await window.API.post("/api/routing", {
          name: document.getElementById("rlName").value.trim() || val.slice(0, 24),
          rule_type: document.getElementById("rlType").value,
          value: val,
          action: document.getElementById("rlAct").value,
          enabled: true,
        });
        window.Modal.close();
        S.routing_rules = await window.API.get("/api/routing");
        renderRouting();
      };
    };
  }

  /* ==================================================================
     5. CORES & DIAGNOSTICS VIEW (Xray-core + sing-box + Geo + JSON)
     ================================================================== */

  async function renderCores() {
    const el = document.getElementById("viewContainer");
    const xr = S.cores.xray || {};
    const sb = S.cores["sing-box"] || {};
    const geo = S.cores.geo || {};

    const renderCoreCard = (key, title, desc, info, allowBrowse = true) => {
      const dl = info.download || {};
      const installed = key === "geo" ? (info.geoip && info.geosite) : Boolean(info.installed);
      const badge = installed
        ? `<span class="badge proto-vless">✓ ${window.t("installed")} ${info.version ? "v" + window.FMT.esc(info.version) : ""}</span>`
        : `<span class="badge proto-trojan">${window.t("notInstalled")}</span>`;
      return `
        <div class="card" style="display:flex;flex-direction:column;gap:12px;justify-content:space-between">
          <div>
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px">
              <div style="font-size:15.5px;font-weight:700">${title}</div>
              ${badge}
            </div>
            <div style="font-size:12.5px;color:var(--text-secondary);margin-bottom:8px">${desc}</div>
            ${info.path ? `<div class="mono" style="font-size:11px;color:var(--text-muted);word-break:break-all">${window.FMT.esc(info.path)}</div>` : ""}
            ${key === "geo" ? `<div class="mono" style="font-size:11.5px;color:var(--text-muted)">geoip.dat: ${info.geoip ? window.FMT.bytes(info.geoip_size) : "—"} | geosite.dat: ${info.geosite ? window.FMT.bytes(info.geosite_size) : "—"}</div>` : ""}
            ${dl.downloading ? `
              <div style="margin-top:8px">
                <div style="font-size:11.5px;color:var(--accent);margin-bottom:4px">${window.FMT.esc(dl.message || window.t("downloading"))}</div>
                <div class="progress-track"><div class="progress-fill" style="width:${dl.progress || 10}%"></div></div>
              </div>` : ""}
            ${dl.error ? `<div style="margin-top:6px;font-size:11.5px;color:var(--danger)">${window.FMT.esc(dl.error)}</div>` : ""}
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-primary btn-sm" data-dl-core="${key}" ${dl.downloading ? "disabled" : ""}>
              ⬇ ${dl.downloading ? window.t("downloading") : window.t("downloadInstall")}
            </button>
            ${allowBrowse ? `<button class="btn btn-secondary btn-sm" data-browse-core="${key}">${window.t("selectLocalExe")}</button>` : ""}
          </div>
        </div>
      `;
    };

    el.innerHTML = `
      <div style="max-width:1120px">
        <h3 style="margin-bottom:12px;font-size:15px">${window.t("coresTitle")}</h3>
        <div class="cores-grid">
          ${renderCoreCard("xray", "Xray-core", window.t("xrayDesc"), xr, true)}
          ${renderCoreCard("sing-box", "sing-box", window.t("singboxDesc"), sb, true)}
          ${renderCoreCard("geo", "GeoIP & GeoSite (Iran + Global)", window.t("geoDesc"), geo, false)}
        </div>

        <div class="card">
          <div class="view-toolbar" style="margin-bottom:10px">
            <h3 style="font-size:14.5px">${window.t("activeConfigJsonTitle")}</h3>
            <button class="btn btn-secondary btn-sm" id="btnCopyActiveJson">${window.t("copy")}</button>
          </div>
          <pre class="code-block" id="activeJsonBlock">${window.t("noActiveJson")}</pre>
        </div>
      </div>
    `;

    el.querySelectorAll("[data-dl-core]").forEach((btn) => {
      btn.onclick = async () => {
        const target = btn.dataset.dlCore;
        const res = await window.API.post("/api/cores/download", { target });
        S.cores = res.cores || S.cores;
        renderCores();
        ensureCorePollingIfDownloading();
      };
    });

    el.querySelectorAll("[data-browse-core]").forEach((btn) => {
      btn.onclick = async () => {
        const res = await window.API.post("/api/system/browse-core", { core: btn.dataset.browseCore });
        if (res.path) {
          S.cores = res.cores;
          updateChromeStatus();
          renderCores();
          window.toast(window.t("settingsSaved"));
        }
      };
    });

    try {
      const act = await window.API.get("/api/active-config");
      const blk = document.getElementById("activeJsonBlock");
      if (blk && act.config && Object.keys(act.config).length > 0) {
        const txt = JSON.stringify(act.config, null, 2);
        blk.textContent = txt;
        document.getElementById("btnCopyActiveJson").onclick = () => window.copyText(txt);
      }
    } catch {}
  }

  /* ==================================================================
     6. LOGS VIEW (Live Streaming Console)
     ================================================================== */

  function renderLogs() {
    const el = document.getElementById("viewContainer");
    const q = S.logSearch.toLowerCase();
    const filtered = S.logs.filter((l) => {
      if (S.logFilter !== "ALL" && l.level !== S.logFilter) return false;
      if (q && !`${l.source} ${l.message}`.toLowerCase().includes(q)) return false;
      return true;
    });

    el.innerHTML = `
      <div class="view-toolbar">
        <div class="toolbar-group">
          <input id="logSearchInp" class="input" style="width:240px" value="${window.FMT.esc(S.logSearch)}" placeholder="${window.FMT.esc(window.t("logSearch"))}" />
          <div class="segmented">
            ${["ALL", "INFO", "WARNING", "ERROR"]
              .map((lvl) => `<button class="seg-btn ${S.logFilter === lvl ? "active" : ""}" data-llvl="${lvl}">${lvl === "ALL" ? window.t("logAll") : lvl}</button>`)
              .join("")}
          </div>
        </div>
        <div class="toolbar-group">
          <label style="display:flex;align-items:center;gap:6px;font-size:12px;color:var(--text-secondary);cursor:pointer">
            <input type="checkbox" id="chkLogScroll" ${S.logAutoScroll ? "checked" : ""} />
            <span>${window.t("logAutoScroll")}</span>
          </label>
          <button class="btn btn-secondary btn-sm" id="btnCopyLogs">${window.t("logCopy")}</button>
          <button class="btn btn-danger btn-sm" id="btnClearLogs">${window.t("logClear")}</button>
        </div>
      </div>
      <div class="log-console" id="logConsole">
        ${filtered.map(formatLogLine).join("")}
      </div>
    `;

    const consoleEl = document.getElementById("logConsole");
    if (S.logAutoScroll && consoleEl) consoleEl.scrollTop = consoleEl.scrollHeight;

    document.getElementById("logSearchInp").oninput = (e) => {
      S.logSearch = e.target.value;
      renderLogs();
      const inp = document.getElementById("logSearchInp");
      if (inp) {
        inp.focus();
        inp.setSelectionRange(inp.value.length, inp.value.length);
      }
    };
    el.querySelectorAll("[data-llvl]").forEach((b) => {
      b.onclick = () => {
        S.logFilter = b.dataset.llvl;
        renderLogs();
      };
    });
    document.getElementById("chkLogScroll").onchange = (e) => (S.logAutoScroll = e.target.checked);
    document.getElementById("btnCopyLogs").onclick = () => {
      const txt = filtered.map((l) => `[${l.time}] [${l.level}] [${l.source}] ${l.message}`).join("\n");
      window.copyText(txt);
    };
    document.getElementById("btnClearLogs").onclick = async () => {
      await window.API.del("/api/logs");
    };
  }

  function formatLogLine(l) {
    return `<div class="log-line">
      <span class="log-time">${window.FMT.esc(l.time)}</span>
      <span class="log-lvl-${window.FMT.esc(l.level)}">${window.FMT.esc(l.level)}</span>
      <span class="log-src">[${window.FMT.esc(l.source)}]</span>
      <span class="log-msg">${window.FMT.esc(l.message)}</span>
    </div>`;
  }

  function appendLogLineDOM(l) {
    const consoleEl = document.getElementById("logConsole");
    if (!consoleEl) return;
    if (S.logFilter !== "ALL" && l.level !== S.logFilter) return;
    if (S.logSearch && !`${l.source} ${l.message}`.toLowerCase().includes(S.logSearch.toLowerCase())) return;
    consoleEl.insertAdjacentHTML("beforeend", formatLogLine(l));
    if (S.logAutoScroll) consoleEl.scrollTop = consoleEl.scrollHeight;
  }

  /* ==================================================================
     7. SETTINGS VIEW (General, Proxy, Anti-DPI Fragment/Mux, DNS/TUN, Backup)
     ================================================================== */

  function renderSettings() {
    const el = document.getElementById("viewContainer");
    const st = S.settings;

    const saveSetting = async (patch) => {
      S.settings = await window.API.put("/api/settings", patch);
      if (patch.language) {
        window.applyLanguage(patch.language);
        updatePageTitle();
        renderSettings();
      }
      if (patch.theme) applyTheme(patch.theme);
      if ("lite_mode" in patch) applyLiteMode(patch.lite_mode);
      updateChromeStatus();
      window.toast(window.t("settingsSaved"));
    };

    el.innerHTML = `
      <div class="settings-grid">
        <!-- General -->
        <div class="card">
          <div class="setting-section-title">🎨 ${window.t("secGeneral")}</div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setLanguage")}</div></div>
            <select id="stLang" class="select setting-control">
              <option value="fa" ${st.language === "fa" ? "selected" : ""}>فارسی</option>
              <option value="en" ${st.language === "en" ? "selected" : ""}>English</option>
            </select>
          </div>
          <div class="setting-row" style="flex-direction:column;align-items:stretch;gap:8px">
            <div class="setting-label">${window.t("setTheme")}</div>
            <div class="theme-orb-settings">
              ${THEME_LIST.map(
                (tm) => `
                  <button type="button" class="theme-orb-item ${(st.theme || "dark") === tm.id ? "active" : ""}" data-st-theme="${tm.id}">
                    <span class="theme-orb-sphere ${tm.isVenom ? "orb-venom" : ""} ${tm.isAmoled ? "orb-amoled" : ""} ${tm.isLight ? "orb-light" : ""}" style="--sw1:${tm.c2};--sw3:${tm.c3};--sw2:${tm.c1};--swglow:${tm.glow || "var(--accent-glow)"}">
                      ${(st.theme || "dark") === tm.id ? '<span style="color:#fff;font-size:17px;font-weight:900;text-shadow:0 1px 6px rgba(0,0,0,.85);position:relative;z-index:2">✓</span>' : ""}
                    </span>
                    <span>${window.t(tm.key)}</span>
                  </button>`
              ).join("")}
            </div>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setCloseToTray")}</div></div>
            <label class="switch"><input type="checkbox" id="stTray" ${st.close_to_tray ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
          <div class="setting-row">
            <div>
              <div class="setting-label">${window.t("setStartWithWin")}</div>
              <div class="setting-hint">${window.t("setStartWithWinHint")}</div>
            </div>
            <label class="switch"><input type="checkbox" id="stStartWin" ${st.start_with_windows ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setAutoConnect")}</div></div>
            <label class="switch"><input type="checkbox" id="stAutoConn" ${st.auto_connect ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
          <div class="setting-row">
            <div>
              <div class="setting-label">${window.t("setAutoReconnect")}</div>
              <div class="setting-hint">${window.t("setAutoReconnectHint")}</div>
            </div>
            <label class="switch"><input type="checkbox" id="stAutoReconn" ${st.auto_reconnect !== false ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
          <div class="setting-row">
            <div>
              <div class="setting-label">⚡ ${window.t("setLiteMode")}</div>
              <div class="setting-hint">${window.t("setLiteModeDesc")}</div>
            </div>
            <label class="switch"><input type="checkbox" id="stLiteMode" ${st.lite_mode ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
        </div>

        <!-- Proxy & Network -->
        <div class="card">
          <div class="setting-section-title">🌐 ${window.t("secProxy")}</div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setSocksPort")}</div></div>
            <input id="stSocks" type="number" class="input ltr setting-control" value="${st.socks_port || 10808}" />
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setHttpPort")}</div></div>
            <input id="stHttp" type="number" class="input ltr setting-control" value="${st.http_port || 10809}" />
          </div>
          <div class="setting-row">
            <div>
              <div class="setting-label">${window.t("setAllowLan")}</div>
              <div class="setting-hint">${window.t("setAllowLanHint")}</div>
            </div>
            <label class="switch"><input type="checkbox" id="stLan" ${st.allow_lan ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setTestUrl")}</div></div>
            <input id="stTestUrl" class="input ltr setting-control" value="${window.FMT.esc(st.test_url || "")}" />
          </div>
          <div class="setting-row" style="flex-direction:column;align-items:stretch;gap:6px">
            <div class="setting-label">${window.t("setBypassList")}</div>
            <input id="stBypass" class="input ltr mono" style="font-size:11.5px" value="${window.FMT.esc(st.system_proxy_bypass || "")}" />
          </div>
        </div>

        <!-- Core & Anti-DPI -->
        <div class="card">
          <div class="setting-section-title">🛡️ ${window.t("secAntiDpi")}</div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setCoreEngine")}</div></div>
            <select id="stCore" class="select setting-control">
              <option value="auto" ${st.core_engine === "auto" ? "selected" : ""}>${window.t("coreAuto")}</option>
              <option value="xray" ${st.core_engine === "xray" ? "selected" : ""}>Xray-core</option>
              <option value="sing-box" ${st.core_engine === "sing-box" ? "selected" : ""}>sing-box</option>
            </select>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setFragment")}</div></div>
            <label class="switch"><input type="checkbox" id="stFrag" ${st.fragment_enabled ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setFragPackets")}</div></div>
            <select id="stFragPkt" class="select ltr setting-control">
              <option value="tlshello" ${st.fragment_packets === "tlshello" ? "selected" : ""}>tlshello</option>
              <option value="1-3" ${st.fragment_packets === "1-3" ? "selected" : ""}>1-3</option>
              <option value="1-1" ${st.fragment_packets === "1-1" ? "selected" : ""}>1-1</option>
            </select>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setFragLength")} / ${window.t("setFragInterval")}</div></div>
            <div style="display:flex;gap:6px" class="setting-control">
              <input id="stFragLen" class="input ltr" value="${window.FMT.esc(st.fragment_length || "10-30")}" placeholder="10-30" />
              <input id="stFragInt" class="input ltr" value="${window.FMT.esc(st.fragment_interval || "10-20")}" placeholder="10-20" />
            </div>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setMux")}</div></div>
            <label class="switch"><input type="checkbox" id="stMux" ${st.mux_enabled ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setSniffing")}</div></div>
            <label class="switch"><input type="checkbox" id="stSniff" ${st.sniffing_enabled ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setAllowInsecureGlobal")}</div></div>
            <label class="switch"><input type="checkbox" id="stInsecure" ${st.allow_insecure ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
        </div>

        <!-- DNS & TUN -->
        <div class="card">
          <div class="setting-section-title">⚡ ${window.t("secDnsTun")}</div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setRemoteDns")}</div></div>
            <input id="stRemDns" class="input ltr setting-control" value="${window.FMT.esc(st.remote_dns || "1.1.1.1")}" />
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setDirectDns")}</div></div>
            <input id="stDirDns" class="input ltr setting-control" value="${window.FMT.esc(st.direct_dns || "8.8.8.8")}" />
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setTunStack")}</div></div>
            <select id="stTunStack" class="select ltr setting-control">
              <option value="mixed" ${st.tun_stack === "mixed" ? "selected" : ""}>mixed</option>
              <option value="system" ${st.tun_stack === "system" ? "selected" : ""}>system</option>
              <option value="gvisor" ${st.tun_stack === "gvisor" ? "selected" : ""}>gvisor</option>
            </select>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setTunMtu")}</div></div>
            <input id="stTunMtu" type="number" class="input ltr setting-control" value="${st.tun_mtu || 1400}" />
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setTunStrict")}</div></div>
            <label class="switch"><input type="checkbox" id="stTunStrict" ${st.tun_strict_route ? "checked" : ""}><span class="switch-slider"></span></label>
          </div>
          <div class="setting-row">
            <div><div class="setting-label">${window.t("setLogLevel")}</div></div>
            <select id="stLogLvl" class="select ltr setting-control">
              ${["debug", "info", "warning", "error", "none"].map((l) => `<option value="${l}" ${st.log_level === l ? "selected" : ""}>${l}</option>`).join("")}
            </select>
          </div>
        </div>

        <!-- Backup -->
        <div class="card" style="grid-column:1/-1;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
          <div style="font-weight:700">💾 ${window.t("secBackup")}</div>
          <div class="toolbar-group">
            <button class="btn btn-secondary btn-sm" id="btnExportBackup">${window.t("exportBackup")}</button>
            <input type="file" id="backupFileInp" accept=".json" style="display:none" />
            <button class="btn btn-primary btn-sm" id="btnImportBackup">${window.t("importBackup")}</button>
          </div>
        </div>

        <!-- About, Creator & Check for Updates -->
        <div class="card about-card" style="grid-column:1/-1">
          <div class="about-left">
            <div class="about-title">✨ ${window.t("secAbout")}</div>
            <div class="about-meta">
              <span>${window.t("aboutCreatorLabel")}: <strong class="about-author ltr">${window.FMT.esc(S.author)}</strong></span>
              <span class="badge proto-vless ltr">v${window.FMT.esc(S.version)}</span>
              ${S.updateInfo && S.updateInfo.has_update
                ? `<span class="badge proto-trojan ltr">🚀 v${window.FMT.esc(S.updateInfo.latest_version)}</span>`
                : S.updateInfo && S.updateInfo.checked && !S.updateInfo.error
                ? `<span class="badge proto-socks">✓ ${window.t("upToDate")}</span>`
                : ""}
            </div>
            <div class="about-desc">${window.t("aboutDesc")}</div>
          </div>
          <div class="toolbar-group">
            ${S.updateInfo && S.updateInfo.has_update
              ? `<button class="btn btn-primary btn-sm" id="btnSettingsUpdateNow" ${(S.updateDl && (S.updateDl.status === "downloading" || S.updateDl.status === "installing")) ? "disabled" : ""}>🚀 ${S.updateDl && S.updateDl.status === "downloading" ? `${S.updateDl.percent || 0}%` : S.updateDl && S.updateDl.status === "installing" ? window.t("updateInstalling") : window.t("updateBtn")}</button>`
              : ""}
            <button class="btn btn-indigo btn-sm" id="btnCheckUpdates" ${S.checkingUpdate ? "disabled" : ""}>
              🔄 ${S.checkingUpdate ? window.t("checkingUpdates") : window.t("checkUpdatesBtn")}
            </button>
            <button class="btn btn-secondary btn-sm" id="btnOpenGithub">🌐 ${window.t("aboutGithubBtn")}</button>
          </div>
        </div>
      </div>
    `;

    // Bind change handlers
    document.getElementById("stLang").onchange = (e) => saveSetting({ language: e.target.value });
    el.querySelectorAll("[data-st-theme]").forEach((btn) => {
      btn.onclick = () => selectTheme(btn.dataset.stTheme);
    });
    document.getElementById("stTray").onchange = (e) => saveSetting({ close_to_tray: e.target.checked });
    document.getElementById("stStartWin").onchange = (e) => saveSetting({ start_with_windows: e.target.checked });
    document.getElementById("stAutoConn").onchange = (e) => saveSetting({ auto_connect: e.target.checked });
    document.getElementById("stAutoReconn").onchange = (e) => saveSetting({ auto_reconnect: e.target.checked });
    document.getElementById("stLiteMode").onchange = (e) => saveSetting({ lite_mode: e.target.checked });
    const chkUpdBtn = document.getElementById("btnCheckUpdates");
    if (chkUpdBtn) chkUpdBtn.onclick = () => runUpdateCheck(true);
    const setUpdNow = document.getElementById("btnSettingsUpdateNow");
    if (setUpdNow) {
      setUpdNow.onclick = () => startInAppUpdate();
    }
    const ghBtn = document.getElementById("btnOpenGithub");
    if (ghBtn) ghBtn.onclick = () => window.API.post("/api/system/open-url", { url: S.github }).catch(() => {});
    document.getElementById("stSocks").onchange = (e) => saveSetting({ socks_port: Number(e.target.value) || 10808 });
    document.getElementById("stHttp").onchange = (e) => saveSetting({ http_port: Number(e.target.value) || 10809 });
    document.getElementById("stLan").onchange = (e) => saveSetting({ allow_lan: e.target.checked });
    document.getElementById("stTestUrl").onchange = (e) => saveSetting({ test_url: e.target.value.trim() });
    document.getElementById("stBypass").onchange = (e) => saveSetting({ system_proxy_bypass: e.target.value.trim() });
    document.getElementById("stCore").onchange = (e) => saveSetting({ core_engine: e.target.value });
    document.getElementById("stFrag").onchange = (e) => saveSetting({ fragment_enabled: e.target.checked });
    document.getElementById("stFragPkt").onchange = (e) => saveSetting({ fragment_packets: e.target.value });
    document.getElementById("stFragLen").onchange = (e) => saveSetting({ fragment_length: e.target.value.trim() });
    document.getElementById("stFragInt").onchange = (e) => saveSetting({ fragment_interval: e.target.value.trim() });
    document.getElementById("stMux").onchange = (e) => saveSetting({ mux_enabled: e.target.checked });
    document.getElementById("stSniff").onchange = (e) => saveSetting({ sniffing_enabled: e.target.checked });
    document.getElementById("stInsecure").onchange = (e) => saveSetting({ allow_insecure: e.target.checked });
    document.getElementById("stRemDns").onchange = (e) => saveSetting({ remote_dns: e.target.value.trim() });
    document.getElementById("stDirDns").onchange = (e) => saveSetting({ direct_dns: e.target.value.trim() });
    document.getElementById("stTunStack").onchange = (e) => saveSetting({ tun_stack: e.target.value });
    document.getElementById("stTunMtu").onchange = (e) => saveSetting({ tun_mtu: Number(e.target.value) || 1400 });
    document.getElementById("stTunStrict").onchange = (e) => saveSetting({ tun_strict_route: e.target.checked });
    document.getElementById("stLogLvl").onchange = (e) => saveSetting({ log_level: e.target.value });

    document.getElementById("btnExportBackup").onclick = async () => {
      const data = await window.API.get("/api/backup/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `hidiray-backup-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
    };
    const bInp = document.getElementById("backupFileInp");
    document.getElementById("btnImportBackup").onclick = () => bInp.click();
    bInp.onchange = async () => {
      const f = bInp.files[0];
      if (!f) return;
      try {
        const json = JSON.parse(await f.text());
        const res = await window.API.post("/api/backup/import", json);
        window.toast(`+${res.subscriptions} subs, +${res.configs} configs, +${res.rules} rules`);
        await reloadBootstrap();
      } catch (err) {
        window.toast(err.message, "error");
      }
    };
  }

  document.addEventListener("DOMContentLoaded", init);
})();
