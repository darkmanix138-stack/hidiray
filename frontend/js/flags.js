/* Crisp Offline Inline SVG Country Flags (Fixes Windows missing emoji flags!) */
(function () {
  const H3 = (c1, c2, c3) =>
    `<rect width="24" height="5.34" fill="${c1}"/><rect y="5.33" width="24" height="5.34" fill="${c2}"/><rect y="10.66" width="24" height="5.34" fill="${c3}"/>`;
  const V3 = (c1, c2, c3) =>
    `<rect width="8" height="16" fill="${c1}"/><rect x="8" width="8" height="16" fill="${c2}"/><rect x="16" width="8" height="16" fill="${c3}"/>`;
  const H2 = (c1, c2) =>
    `<rect width="24" height="8" fill="${c1}"/><rect y="8" width="24" height="8" fill="${c2}"/>`;
  const NORDIC = (bg, cross, inner) =>
    `<rect width="24" height="16" fill="${bg}"/>` +
    (inner
      ? `<rect x="6" width="5" height="16" fill="${inner}"/><rect y="5.5" width="24" height="5" fill="${inner}"/>`
      : "") +
    `<rect x="7" width="3" height="16" fill="${cross}"/><rect y="6.5" width="24" height="3" fill="${cross}"/>`;

  const FLAGS = {
    DE: H3("#18181b", "#dc2626", "#facc15"),
    NL: H3("#ae1c28", "#ffffff", "#21468b"),
    FR: V3("#002395", "#ffffff", "#ed2939"),
    IT: V3("#009246", "#ffffff", "#ce2b37"),
    BE: V3("#18181b", "#facc15", "#ef4444"),
    IE: V3("#169b62", "#ffffff", "#ff883e"),
    RO: V3("#002b7f", "#fcd116", "#ce1126"),
    AT: H3("#ed2939", "#ffffff", "#ed2939"),
    RU: H3("#ffffff", "#0039a6", "#d52b1e"),
    BG: H3("#ffffff", "#00966e", "#d62612"),
    HU: H3("#ce2939", "#ffffff", "#477050"),
    LU: H3("#ed2939", "#ffffff", "#00a1de"),
    EE: H3("#0072ce", "#111827", "#ffffff"),
    LT: H3("#fdb913", "#006a44", "#c1272d"),
    LV: `<rect width="24" height="16" fill="#9e3039"/><rect y="6.4" width="24" height="3.2" fill="#ffffff"/>`,
    AM: H3("#d90012", "#0033a0", "#f2a800"),
    AZ: `${H3("#00b5e2", "#ef3340", "#509e2f")}<circle cx="11.6" cy="8" r="2.1" fill="#fff"/><circle cx="12.2" cy="8" r="1.65" fill="#ef3340"/>`,
    IR: `${H3("#239f40", "#ffffff", "#da0000")}<circle cx="12" cy="8" r="1.7" fill="none" stroke="#da0000" stroke-width="0.9"/><line x1="12" y1="6.1" x2="12" y2="9.9" stroke="#da0000" stroke-width="0.8"/>`,
    PL: H2("#ffffff", "#dc143c"),
    UA: H2("#0057b7", "#ffd700"),
    ID: H2("#ce1126", "#ffffff"),
    SG: `${H2("#ef3340", "#ffffff")}<circle cx="6.2" cy="4" r="2.4" fill="#fff"/><circle cx="7.1" cy="4" r="2" fill="#ef3340"/>`,
    FI: NORDIC("#ffffff", "#003580"),
    SE: NORDIC("#006aa7", "#fecc00"),
    DK: NORDIC("#c8102e", "#ffffff"),
    NO: NORDIC("#ba0c2f", "#00205b", "#ffffff"),
    CH: `<rect width="24" height="16" fill="#d52b1e"/><rect x="10.2" y="3.5" width="3.6" height="9" fill="#fff"/><rect x="7.5" y="6.2" width="9" height="3.6" fill="#fff"/>`,
    TR: `<rect width="24" height="16" fill="#e30a17"/><circle cx="9.6" cy="8" r="3.8" fill="#fff"/><circle cx="10.7" cy="8" r="3.0" fill="#e30a17"/><polygon points="14.2,8 15.6,8.5 15.1,7.1 16,6.2 14.7,6.2" fill="#fff"/>`,
    JP: `<rect width="24" height="16" fill="#ffffff"/><circle cx="12" cy="8" r="4.4" fill="#bc002d"/>`,
    KR: `<rect width="24" height="16" fill="#ffffff"/><circle cx="12" cy="8" r="4" fill="#cd2e3a"/><path d="M8,8 A4,4 0 0,0 16,8 A2,2 0 0,0 12,8 A2,2 0 0,1 8,8 Z" fill="#0047a0"/>`,
    US: `<rect width="24" height="16" fill="#b22234"/>` +
        `<rect y="2.2" width="24" height="1.4" fill="#fff"/><rect y="5" width="24" height="1.4" fill="#fff"/>` +
        `<rect y="7.8" width="24" height="1.4" fill="#fff"/><rect y="10.6" width="24" height="1.4" fill="#fff"/>` +
        `<rect y="13.4" width="24" height="1.4" fill="#fff"/><rect width="10.5" height="8.6" fill="#3c3b6e"/>`,
    GB: `<rect width="24" height="16" fill="#012169"/>` +
        `<path d="M0,0 L24,16 M24,0 L0,16" stroke="#fff" stroke-width="3"/>` +
        `<path d="M0,0 L24,16 M24,0 L0,16" stroke="#c8102e" stroke-width="1.4"/>` +
        `<path d="M12,0 V16 M0,8 H24" stroke="#fff" stroke-width="4.4"/>` +
        `<path d="M12,0 V16 M0,8 H24" stroke="#c8102e" stroke-width="2.4"/>`,
    CA: `<rect width="24" height="16" fill="#ff0000"/><rect x="6" width="12" height="16" fill="#fff"/><path d="M12,3.8 L13.1,6.5 L15.2,6.1 L14,8.2 L15.6,9.2 L12.7,9.7 L12.4,12.2 H11.6 L11.3,9.7 L8.4,9.2 L10,8.2 L8.8,6.1 L10.9,6.5 Z" fill="#ff0000"/>`,
    AE: `<rect width="24" height="16" fill="#ffffff"/><rect width="24" height="5.34" fill="#00732f"/><rect y="10.66" width="24" height="5.34" fill="#18181b"/><rect width="6.5" height="16" fill="#ff0000"/>`,
    CZ: `<rect width="24" height="8" fill="#ffffff"/><rect y="8" width="24" height="8" fill="#d7141a"/><polygon points="0,0 11,8 0,16" fill="#11457e"/>`,
    ES: `<rect width="24" height="16" fill="#aa151b"/><rect y="4" width="24" height="8" fill="#f1bf00"/>`,
    PT: `<rect width="24" height="16" fill="#ff0000"/><rect width="9.5" height="16" fill="#006600"/><circle cx="9.5" cy="8" r="2.6" fill="#ff0"/>`,
    GR: `<rect width="24" height="16" fill="#0d5eaf"/><rect y="2" width="24" height="1.8" fill="#fff"/><rect y="5.6" width="24" height="1.8" fill="#fff"/><rect y="9.2" width="24" height="1.8" fill="#fff"/><rect y="12.8" width="24" height="1.8" fill="#fff"/><rect width="9" height="9" fill="#0d5eaf"/><path d="M4.5,0 V9 M0,4.5 H9" stroke="#fff" stroke-width="1.8"/>`,
    IN: `${H3("#ff9933", "#ffffff", "#138808")}<circle cx="12" cy="8" r="1.8" fill="none" stroke="#000080" stroke-width="0.7"/>`,
    BR: `<rect width="24" height="16" fill="#009c3b"/><polygon points="12,2 21.5,8 12,14 2.5,8" fill="#ffdf00"/><circle cx="12" cy="8" r="3" fill="#002776"/>`,
    AU: `<rect width="24" height="16" fill="#00008b"/><rect width="11" height="7.5" fill="#012169"/><path d="M5.5,0 V7.5 M0,3.75 H11" stroke="#fff" stroke-width="2"/><path d="M5.5,0 V7.5 M0,3.75 H11" stroke="#c8102e" stroke-width="1"/><circle cx="18" cy="5" r="1" fill="#fff"/><circle cx="16.5" cy="9" r="1" fill="#fff"/><circle cx="19.5" cy="11.5" r="1.1" fill="#fff"/>`,
    HK: `<rect width="24" height="16" fill="#de2910"/><circle cx="12" cy="8" r="3.2" fill="#fff"/>`,
    TW: `<rect width="24" height="16" fill="#fe0000"/><rect width="11.5" height="8" fill="#000095"/><circle cx="5.75" cy="4" r="2.2" fill="#fff"/>`,
    VN: `<rect width="24" height="16" fill="#da251d"/><polygon points="12,4 13.1,7.3 16.5,7.3 13.7,9.3 14.8,12.6 12,10.6 9.2,12.6 10.3,9.3 7.5,7.3 10.9,7.3" fill="#ffff00"/>`,
    TH: `<rect width="24" height="16" fill="#a51931"/><rect y="2.6" width="24" height="10.8" fill="#fff"/><rect y="5.2" width="24" height="5.6" fill="#2d2a4a"/>`,
    KZ: `<rect width="24" height="16" fill="#00afca"/><circle cx="12" cy="8" r="3" fill="#fec50c"/>`,
    GE: `<rect width="24" height="16" fill="#ffffff"/><path d="M12,0 V16 M0,8 H24" stroke="#ff0000" stroke-width="3.2"/>`,
    MD: V3("#0046ae", "#ffd200", "#cc092f"),
    SK: `${H3("#ffffff", "#0b4ea2", "#ee1c25")}<rect x="5" y="5" width="4" height="5.5" rx="1.5" fill="#ee1c25" stroke="#fff" stroke-width="0.6"/>`,
    MX: V3("#006847", "#ffffff", "#ce1126"),
    ZA: `<rect width="24" height="8" fill="#e03c31"/><rect y="8" width="24" height="8" fill="#001489"/><polygon points="0,0 10,8 0,16" fill="#18181b"/><path d="M0,1.5 L8.5,8 L0,14.5 M8.5,8 H24" fill="none" stroke="#007749" stroke-width="3.2"/>`,
  };

  const NAMES_FA = {
    DE: "آلمان", NL: "هلند", US: "آمریکا", GB: "انگلیس", FR: "فرانسه", FI: "فنلاند",
    SE: "سوئد", CH: "سوئیس", TR: "ترکیه", AE: "امارات", SG: "سنگاپور", JP: "ژاپن",
    CA: "کانادا", AU: "استرالیا", PL: "لهستان", IT: "ایتالیا", ES: "اسپانیا", AT: "اتریش",
    BE: "بلژیک", CZ: "چک", RO: "رومانی", BG: "بلغارستان", UA: "اوکراین", RU: "روسیه",
    IN: "هند", KR: "کره جنوبی", HK: "هنگ کنگ", TW: "تایوان", BR: "برزیل", IR: "ایران",
    IE: "ایرلند", NO: "نروژ", DK: "دانمارک", LU: "لوکزامبورگ", HU: "مجارستان", GR: "یونان",
    PT: "پرتغال", EE: "استونی", LV: "لتونی", LT: "لیتوانی", KZ: "قزاقستان", AM: "ارمنستان",
    AZ: "آذربایجان", GE: "گرجستان", MD: "مولداوی",
  };

  function emojiToCode(str) {
    if (!str) return "";
    const chars = Array.from(str);
    for (let i = 0; i < chars.length - 1; i++) {
      const a = chars[i].codePointAt(0);
      const b = chars[i + 1].codePointAt(0);
      if (a >= 0x1f1e6 && a <= 0x1f1ff && b >= 0x1f1e6 && b <= 0x1f1ff) {
        return String.fromCharCode(a - 0x1f1e6 + 65, b - 0x1f1e6 + 65);
      }
    }
    return "";
  }

  window.Flags = {
    resolveCode(codeOrCfg) {
      if (!codeOrCfg) return "";
      if (typeof codeOrCfg === "string") {
        const up = codeOrCfg.trim().toUpperCase();
        if (/^[A-Z]{2}$/.test(up)) return up;
        return emojiToCode(codeOrCfg);
      }
      const cc = String(codeOrCfg.country_code || "").trim().toUpperCase();
      if (/^[A-Z]{2}$/.test(cc)) return cc;
      const fromFlag = emojiToCode(codeOrCfg.flag || codeOrCfg.name || "");
      if (fromFlag) return fromFlag;
      return "";
    },

    countryName(code) {
      const cc = String(code || "").toUpperCase();
      if (!cc) return "";
      return window.currentLang === "fa" ? (NAMES_FA[cc] || cc) : cc;
    },

    svg(codeOrCfg, size = "md") {
      const cc = window.Flags.resolveCode(codeOrCfg);
      const cls = `flag-svg flag-${size}`;
      const title = cc ? `${cc}${NAMES_FA[cc] && window.currentLang === "fa" ? " — " + NAMES_FA[cc] : ""}` : "Global";
      if (cc && FLAGS[cc]) {
        return `<span class="${cls}" title="${title}"><svg viewBox="0 0 24 16" xmlns="http://www.w3.org/2000/svg">${FLAGS[cc]}</svg></span>`;
      }
      if (cc) {
        return `<span class="flag-code-badge flag-${size}" title="${title}">${cc}</span>`;
      }
      // Clean globe icon fallback
      return `<span class="${cls} flag-globe" title="Server"><svg viewBox="0 0 24 16" xmlns="http://www.w3.org/2000/svg"><rect width="24" height="16" fill="#1e293b"/><circle cx="12" cy="8" r="5" fill="none" stroke="#64748b" stroke-width="1.3"/><ellipse cx="12" cy="8" rx="2.4" ry="5" fill="none" stroke="#64748b" stroke-width="1"/><line x1="7" y1="8" x2="17" y2="8" stroke="#64748b" stroke-width="1"/></svg></span>`;
    },

    stripFlagEmoji(name) {
      return String(name || "").replace(/[\u{1F1E6}-\u{1F1FF}]{2}\s*/gu, "").trim() || String(name || "");
    },
  };
})();
