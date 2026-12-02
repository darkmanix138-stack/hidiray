/* API Client, SSE Event Stream, and Formatters */
window.API = {
  async req(method, url, body) {
    const opts = {
      method,
      headers: { "Content-Type": "application/json" },
    };
    if (body !== undefined) opts.body = JSON.stringify(body);
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `HTTP ${res.status}`);
    }
    return data;
  },
  get: (url) => window.API.req("GET", url),
  post: (url, body) => window.API.req("POST", url, body || {}),
  put: (url, body) => window.API.req("PUT", url, body || {}),
  del: (url) => window.API.req("DELETE", url),
};

window.FMT = {
  bytes(b) {
    const n = Number(b) || 0;
    if (n <= 0) return "0 B";
    const units = ["B", "KB", "MB", "GB", "TB"];
    const i = Math.min(units.length - 1, Math.floor(Math.log(n) / Math.log(1024)));
    const val = n / Math.pow(1024, i);
    return `${val >= 100 ? val.toFixed(0) : val >= 10 ? val.toFixed(1) : val.toFixed(2)} ${units[i]}`;
  },
  speed(bps) {
    return `${window.FMT.bytes(bps)}/s`;
  },
  duration(sec) {
    const s = Math.max(0, Math.floor(Number(sec) || 0));
    const h = String(Math.floor(s / 3600)).padStart(2, "0");
    const m = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
    const r = String(s % 60).padStart(2, "0");
    return `${h}:${m}:${r}`;
  },
  relativeTime(ts) {
    if (!ts) return window.t("subNever");
    const diff = Math.max(0, Math.floor(Date.now() / 1000) - Number(ts));
    if (window.currentLang === "fa") {
      if (diff < 60) return "لحظاتی پیش";
      if (diff < 3600) return `${Math.floor(diff / 60)} دقیقه پیش`;
      if (diff < 86400) return `${Math.floor(diff / 3600)} ساعت پیش`;
      return `${Math.floor(diff / 86400)} روز پیش`;
    }
    if (diff < 60) return "just now";
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return `${Math.floor(diff / 86400)}d ago`;
  },
  daysLeft(expireTs) {
    if (!expireTs || expireTs <= 0) return { label: window.t("subUnlimited"), expired: false };
    const now = Math.floor(Date.now() / 1000);
    const diff = expireTs - now;
    if (diff <= 0) return { label: window.t("subExpired"), expired: true };
    const days = Math.ceil(diff / 86400);
    return { label: `${days} ${window.t("subDaysLeft")}`, expired: false, days };
  },
  esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  },
  pingHtml(ms) {
    const v = Number(ms);
    if (!v || v === 0) return `<span class="ping-pill ping-none">—</span>`;
    if (v < 0) return `<span class="ping-pill ping-bad">✕ Timeout</span>`;
    const cls = v < 160 ? "ping-good" : v < 380 ? "ping-med" : "ping-bad";
    const bars = v < 120 ? 4 : v < 260 ? 3 : v < 520 ? 2 : 1;
    const barHtml = `<span class="sig-bars">${[1, 2, 3, 4]
      .map((n) => `<i class="${n <= bars ? "on" : ""}"></i>`)
      .join("")}</span>`;
    return `<span class="ping-pill ${cls}">${barHtml}<span>${v} ms</span></span>`;
  },
  translateError(msg) {
    const s = String(msg || "");
    if (s.includes("CORE_NOT_INSTALLED")) return window.t("errCoreMissing");
    if (s.includes("TUN_NEEDS_ADMIN")) return window.t("errTunAdmin");
    if (s.includes("NO_CONFIGS") || s.includes("NO_NODES_IN_SUB")) return window.t("errNoConfigs");
    if (s.includes("EMPTY_INPUT")) return window.t("errEmptyInput");
    if (s.includes("NO_VALID_CONFIGS")) return window.t("errNoValidConfigs");
    if (s.includes("INVALID_SUB_URL")) return window.t("errInvalidSubUrl");
    if (s.includes("SUB_EMPTY_NODES")) return window.t("errSubEmptyNodes");
    return s;
  },
};
