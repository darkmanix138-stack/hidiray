"""v2rayN-style Windows PAC (Proxy Auto-Config) generator with fast O(1) Iranian site bypass.

Generates pure ES5-compatible JavaScript (compatible with Windows WinHTTP/JScript,
Chrome, Edge, Firefox, and Electron apps) so Iranian sites & LAN addresses go DIRECT
without ever hitting the VPN tunnel.
"""
from __future__ import annotations

import json
from typing import Any

# Curated popular non-.ir Iranian websites, banks, shops, telecoms, CDNs, streaming & services.
# (All *.ir domains are automatically bypassed via suffix check without needing to be listed here.)
IRAN_DIRECT_DOMAINS: tuple[str, ...] = (
    # E-commerce, Marketplaces & Classifieds
    "digikala.com",
    "dkstatics-public.digikala.com",
    "digistyle.com",
    "digikala-business.com",
    "fidibo.com",
    "taaghche.com",
    "torob.com",
    "emalls.ir",
    "basalam.com",
    "sheypoor.com",
    "takhfifan.com",
    "netbarg.com",
    "technolife.com",
    "kalatik.com",
    "meghdadit.com",
    "lioncomputer.com",
    "khanoumi.com",
    "banimode.com",
    "okala.com",
    "snappmarket.com",
    "mrbilit.com",
    "alibaba.ir",
    "snapptrip.com",
    "jabama.com",
    "jajiga.com",
    "flightio.com",
    # Video, Streaming, Sports & News
    "aparat.com",
    "filimo.com",
    "tamasha.com",
    "telewebion.com",
    "namasha.com",
    "varzesh3.com",
    "tarafdari.com",
    "digiato.com",
    "zoomit.ir",
    "zoomg.ir",
    "khabaronline.ir",
    "namnak.com",
    "ninisite.com",
    "beytoote.com",
    "akairan.com",
    "bartarinha.ir",
    "entekhab.ir",
    "tabnak.ir",
    "asriran.com",
    "eghtesadnews.com",
    "donya-e-eqtesad.com",
    # Software & Downloads
    "soft98.ir",
    "downloadha.com",
    "yasdl.com",
    "p30download.com",
    "p30world.com",
    "sarzamindownload.com",
    "download.ir",
    "par30games.net",
    "vgdl.ir",
    "dlfox.com",
    "asandl.com",
    "patoghu.com",
    "softgozar.com",
    "mihandownload.com",
    "vivadl.com",
    # Banks, Payment Gateways & Iranian Fintech
    "zarinpal.com",
    "zibal.ir",
    "idpay.ir",
    "payping.ir",
    "blu.bank",
    "sb24.com",
    "samanbank.ir",
    "parsian-bank.ir",
    "enbank.ir",
    "melat.ir",
    "tejaratbank.ir",
    "bankmellat.ir",
    "banksepah.ir",
    "ramzinex.com",
    "wallex.ir",
    "bitpin.ir",
    "exir.io",
    "aban-tether.com",
    # Messengers, Maps & Local Services
    "eitaa.com",
    "bale.ai",
    "gap.im",
    "igap.net",
    "neshan.org",
    "balad.ir",
    "snapp.cab",
    "snappfood.ir",
    "tapsi.cab",
    "achareh.co",
    "ostadkar.ir",
    "paziresh24.com",
    "doctoreto.com",
    # Education, Dev & Iranian Cloud / Hosting / ISPs
    "virgool.io",
    "quera.org",
    "faradars.org",
    "maktabkhooneh.org",
    "roocket.ir",
    "sabzlearn.ir",
    "arvancloud.com",
    "abrnoc.com",
    "parspack.com",
    "iranhost.com",
    "iranserver.com",
    "mihanwebhost.com",
    "netafraz.com",
    "hostiran.net",
    "bertina.ir",
    "irancell.com",
    "shatel.ir",
    "pishgaman.net",
    "zi-tel.com",
    "yektanet.com",
    "tapsell.ir",
    "sanjesh.org",
    "shecan.ir",
    "403.online",
)


def _clean_domain(raw: str) -> str:
    s = (raw or "").strip().lower()
    for pfx in ("http://", "https://"):
        if s.startswith(pfx):
            s = s[len(pfx):]
    if "/" in s:
        s = s.split("/", 1)[0]
    if ":" in s and not s.startswith("["):
        s = s.split(":", 1)[0]
    return s.strip().lstrip("*.")


def _extract_rule_lists(routing_rules: list[dict[str, Any]] | None) -> tuple[list[str], list[str], list[str], list[str], list[str]]:
    direct_domains: list[str] = []
    proxy_domains: list[str] = []
    direct_keywords: list[str] = []
    proxy_keywords: list[str] = []
    direct_ips: list[str] = []

    for r in (routing_rules or []):
        if not r.get("enabled", True):
            continue
        action = str(r.get("action") or "direct").lower()
        if action not in ("direct", "proxy"):
            continue
        rtype = str(r.get("rule_type") or "domain").lower()
        raw_val = str(r.get("value") or "")
        for token in raw_val.replace("\n", ",").split(","):
            it = token.strip()
            if not it or it.startswith(("geosite:", "geoip:", "regexp:")):
                continue
            if rtype == "domain":
                if it.startswith("keyword:"):
                    kw = it[8:].strip().lower()
                    if kw:
                        (direct_keywords if action == "direct" else proxy_keywords).append(kw)
                else:
                    if it.startswith("full:"):
                        it = it[5:]
                    elif it.startswith("domain:"):
                        it = it[7:]
                    dom = _clean_domain(it)
                    if dom:
                        (direct_domains if action == "direct" else proxy_domains).append(dom)
            elif rtype == "ip" and action == "direct":
                direct_ips.append(it)

    return direct_domains, proxy_domains, direct_keywords, proxy_keywords, direct_ips


def generate_pac_script(
    http_port: int,
    socks_port: int,
    routing_rules: list[dict[str, Any]] | None = None,
    routing_preset: str = "bypass_iran",
) -> str:
    """Generate an ultra-fast ES5 PAC script (WinHTTP & browser compatible)."""
    preset = (routing_preset or "bypass_iran").strip().lower()
    user_direct_doms, user_proxy_doms, direct_kws, proxy_kws, direct_ips = _extract_rule_lists(routing_rules)

    direct_map: dict[str, int] = {}
    if preset == "bypass_iran":
        for d in IRAN_DIRECT_DOMAINS:
            dom = _clean_domain(d)
            if dom and not dom.endswith(".ir"):
                direct_map[dom] = 1
    for d in user_direct_doms:
        direct_map[d] = 1

    proxy_map: dict[str, int] = {d: 1 for d in user_proxy_doms}
    # Explicit user proxy rules override direct map
    for d in proxy_map:
        direct_map.pop(d, None)

    proxy_str = f"PROXY 127.0.0.1:{int(http_port)}; SOCKS5 127.0.0.1:{int(socks_port)}; DIRECT"
    bypass_ir_flag = "true" if preset == "bypass_iran" else "false"
    default_direct = "true" if preset == "direct" else "false"

    direct_json = json.dumps(direct_map, separators=(",", ":"))
    proxy_json = json.dumps(proxy_map, separators=(",", ":"))
    direct_kw_json = json.dumps(list(dict.fromkeys(direct_kws)), separators=(",", ":"))
    proxy_kw_json = json.dumps(list(dict.fromkeys(proxy_kws)), separators=(",", ":"))
    direct_ip_json = json.dumps(list(dict.fromkeys(direct_ips)), separators=(",", ":"))

    return f"""// HidiRay Smart PAC (Auto-Generated — Pure ES5 for Windows WinHTTP & Browsers)
var PROXY = "{proxy_str}";
var DIRECT = "DIRECT";
var BYPASS_IRAN = {bypass_ir_flag};
var DEFAULT_DIRECT = {default_direct};
var DIRECT_DOMAINS = {direct_json};
var PROXY_DOMAINS = {proxy_json};
var DIRECT_KEYWORDS = {direct_kw_json};
var PROXY_KEYWORDS = {proxy_kw_json};
var DIRECT_IPS = {direct_ip_json};

function _hasSuffix(host, mapObj) {{
  if (mapObj[host]) return true;
  var pos = host.indexOf(".");
  while (pos !== -1) {{
    host = host.slice(pos + 1);
    if (mapObj[host]) return true;
    pos = host.indexOf(".");
  }}
  return false;
}}

function _isPrivateHost(h) {{
  if (h === "localhost" || h === "127.0.0.1" || h === "::1" || h === "[::1]") return true;
  if (h.slice(-6) === ".local" || h.slice(-4) === ".lan" || h.slice(-10) === ".localhost") return true;
  if (h.indexOf("127.") === 0 || h.indexOf("10.") === 0 || h.indexOf("192.168.") === 0 || h.indexOf("169.254.") === 0) return true;
  if (h.indexOf("172.") === 0) {{
    var p = h.split(".");
    var o2 = parseInt(p[1], 10);
    if (o2 >= 16 && o2 <= 31) return true;
  }}
  return false;
}}

function FindProxyForURL(url, host) {{
  if (!host) return DIRECT;
  var h = host.toLowerCase();
  var colon = h.indexOf(":");
  if (colon !== -1 && h.charAt(0) !== "[") h = h.slice(0, colon);

  if (isPlainHostName(h) || _isPrivateHost(h)) return DIRECT;

  // 1. User explicit proxy rules take highest priority
  if (_hasSuffix(h, PROXY_DOMAINS)) return PROXY;
  for (var i = 0; i < PROXY_KEYWORDS.length; i++) {{
    if (h.indexOf(PROXY_KEYWORDS[i]) !== -1) return PROXY;
  }}

  // 2. Explicit direct rules (Bypass & Block + custom direct IPs)
  for (var j = 0; j < DIRECT_IPS.length; j++) {{
    if (h === DIRECT_IPS[j]) return DIRECT;
  }}
  if (_hasSuffix(h, DIRECT_DOMAINS)) return DIRECT;
  for (var k = 0; k < DIRECT_KEYWORDS.length; k++) {{
    if (h.indexOf(DIRECT_KEYWORDS[k]) !== -1) return DIRECT;
  }}

  // 3. Bypass all .ir domains directly in Iran PAC mode
  if (BYPASS_IRAN) {{
    if (h === "ir" || (h.length > 3 && h.slice(-3) === ".ir")) return DIRECT;
  }}

  if (DEFAULT_DIRECT) return DIRECT;
  return PROXY;
}}
"""
