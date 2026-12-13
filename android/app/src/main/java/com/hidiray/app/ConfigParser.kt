package com.hidiray.app

import android.net.Uri
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLDecoder
import java.util.zip.GZIPInputStream

object ConfigParser {

    private val IRAN_DOMAINS = listOf(
        "digikala.com", "aparat.com", "filimo.com", "torob.com", "varzesh3.com",
        "digiato.com", "downloadha.com", "yasdl.com", "p30download.com",
        "zarinpal.com", "blu.bank", "sb24.com", "basalam.com", "sheypoor.com",
        "mrbilit.com", "eitaa.com", "bale.ai", "gap.im", "igap.net",
        "neshan.org", "virgool.io", "quera.org", "faradars.org", "arvancloud.com",
        "parspack.com", "iranhost.com", "iranserver.com", "irancell.com",
        "pishgaman.net", "telewebion.com", "tamasha.com", "takhfifan.com",
        "fidibo.com", "taaghche.com", "namnak.com", "ninisite.com", "sanjesh.org"
    )

    private val SCHEMES = listOf("vless://", "vmess://", "trojan://", "ss://", "socks://", "socks5://")

    private fun safeB64Decode(raw: String): String {
        val clean = raw.trim().replace("-", "+").replace("_", "/").replace("\n", "").replace("\r", "")
        val padded = when (clean.length % 4) {
            2 -> "$clean=="
            3 -> "$clean="
            else -> clean
        }
        return try {
            String(Base64.decode(padded, Base64.DEFAULT), Charsets.UTF_8)
        } catch (_: Exception) {
            ""
        }
    }

    private fun urlDec(s: String?): String {
        if (s.isNullOrEmpty()) return ""
        return try { URLDecoder.decode(s, "UTF-8") } catch (_: Exception) { s }
    }

    fun unwrapSubUrl(input: String): String {
        val s = input.trim().trimStart('\uFEFF')
        if (s.isEmpty()) return ""
        val low = s.lowercase()
        if (SCHEMES.any { low.startsWith(it) }) return ""

        if (low.startsWith("ssconf://")) {
            return "https://" + s.substring(9).substringBefore("#").trim()
        }
        if (low.startsWith("sub://")) {
            val dec = safeB64Decode(s.substring(6).substringBefore("#").substringBefore("?")).trim()
            if (dec.startsWith("http://", true) || dec.startsWith("https://", true)) {
                return normalizeGithubRaw(dec)
            }
        }
        if (low.startsWith("shadowrocket://add/")) {
            return unwrapSubUrl(s.substring("shadowrocket://add/".length))
        }
        val pathPrefixes = listOf(
            "hiddify://import/", "happ://add/", "streisand://import/",
            "v2raytun://import/", "sing-box://import-remote-profile?url=", "outline://"
        )
        for (pfx in pathPrefixes) {
            if (low.startsWith(pfx)) {
                val inner = urlDec(s.substring(pfx.length).substringBefore("#")).trim()
                if (inner.startsWith("http", true) || inner.startsWith("sub://", true) || inner.startsWith("ssconf://", true)) {
                    return unwrapSubUrl(inner)
                }
            }
        }
        val deepPrefixes = listOf("hiddify://", "happ://", "v2rayng://", "v2box://", "clash://", "karing://", "nekobox://", "sing-box://")
        if (deepPrefixes.any { low.startsWith(it) }) {
            val u = try { Uri.parse(s) } catch (_: Exception) { null }
            val qUrl = u?.getQueryParameter("url") ?: u?.getQueryParameter("sub") ?: u?.getQueryParameter("config")
            if (!qUrl.isNullOrBlank()) return unwrapSubUrl(urlDec(qUrl))
        }
        if (!s.contains("\n") && !s.contains(" ") && (low.startsWith("http://") || low.startsWith("https://"))) {
            return normalizeGithubRaw(s)
        }
        val regex = Regex("(https?://[^\\s<>\"'`]+)", RegexOption.IGNORE_CASE)
        val match = regex.find(s)
        if (match != null && !SCHEMES.any { s.lowercase().contains(it) }) {
            return normalizeGithubRaw(match.groupValues[1].trimEnd('.', ',', ';', ')'))
        }
        return ""
    }

    private fun normalizeGithubRaw(url: String): String {
        val m = Regex("^https?://github\\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$", RegexOption.IGNORE_CASE).find(url)
        if (m != null) {
            return "https://raw.githubusercontent.com/${m.groupValues[1]}/${m.groupValues[2]}/${m.groupValues[3]}/${m.groupValues[4]}"
        }
        return url
    }

    data class SubFetchResult(
        val title: String,
        val configs: List<JSONObject>,
        val upload: Long = 0,
        val download: Long = 0,
        val total: Long = 0,
        val expire: Long = 0
    )

    fun fetchSubscription(urlStr: String): SubFetchResult {
        val uas = listOf("HiddifyNext/2.5.7", "v2rayNG/1.9.30", "v2rayN/6.60", "Happ/2.0", "Mozilla/5.0")
        var lastErr = "خطا در دریافت اشتراک"
        for (ua in uas) {
            try {
                val conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 12000
                    readTimeout = 15000
                    instanceFollowRedirects = true
                    setRequestProperty("User-Agent", ua)
                    setRequestProperty("Accept-Encoding", "gzip")
                }
                val code = conn.responseCode
                if (code !in 200..299) {
                    lastErr = "HTTP $code"
                    conn.disconnect()
                    continue
                }
                val stream = if ("gzip".equals(conn.contentEncoding, true)) GZIPInputStream(conn.inputStream) else conn.inputStream
                val body = BufferedReader(InputStreamReader(stream, Charsets.UTF_8)).use { it.readText() }
                val rawTitle = conn.getHeaderField("profile-title") ?: ""
                val title = if (rawTitle.startsWith("base64:", true)) {
                    safeB64Decode(rawTitle.substring(7)).ifBlank { "اشتراک" }
                } else {
                    urlDec(rawTitle).ifBlank { URL(urlStr).host ?: "اشتراک" }
                }
                val ui = conn.getHeaderField("subscription-userinfo") ?: ""
                var up = 0L; var down = 0L; var total = 0L; var exp = 0L
                for (part in ui.split(";")) {
                    val kv = part.trim().split("=")
                    if (kv.size == 2) {
                        val v = kv[1].trim().toLongOrNull() ?: 0L
                        when (kv[0].trim().lowercase()) {
                            "upload" -> up = v
                            "download" -> down = v
                            "total" -> total = v
                            "expire" -> exp = v
                        }
                    }
                }
                conn.disconnect()
                val nodes = parseContent(body)
                if (nodes.isNotEmpty()) {
                    return SubFetchResult(title, nodes, up, down, total, exp)
                }
            } catch (e: Exception) {
                lastErr = e.message ?: "Network error"
            }
        }
        throw IllegalStateException(lastErr)
    }

    fun parseContent(rawText: String): List<JSONObject> {
        val text = rawText.trim().trimStart('\uFEFF')
        if (text.isEmpty()) return emptyList()

        // 1. Direct URIs
        val direct = extractUris(text)
        if (direct.isNotEmpty()) return direct

        // 2. Base64-encoded list (skip leading # comment lines)
        val b64Body = text.lines().filter { it.isNotBlank() && !it.trim().startsWith("#") }.joinToString("\n").trim()
        if (b64Body.isNotEmpty()) {
            val decoded = safeB64Decode(b64Body)
            if (decoded.isNotEmpty()) {
                val b64Nodes = extractUris(decoded)
                if (b64Nodes.isNotEmpty()) return b64Nodes
            }
        }
        return emptyList()
    }

    private fun extractUris(text: String): List<JSONObject> {
        val out = mutableListOf<JSONObject>()
        val regex = Regex("((?:vless|vmess|trojan|ss|socks5?)://[^\\s<>\"'`]+)", RegexOption.IGNORE_CASE)
        for (line in text.lines()) {
            val trimmed = line.trim()
            if (trimmed.isEmpty() || trimmed.startsWith("#")) continue
            val low = trimmed.lowercase()
            if (SCHEMES.any { low.startsWith(it) }) {
                parseUri(trimmed)?.let { out.add(it) }
            } else {
                for (m in regex.findAll(trimmed)) {
                    parseUri(m.groupValues[1].trimEnd('.', ',', ';', ')'))?.let { out.add(it) }
                }
            }
        }
        return out
    }

    fun parseUri(uriStr: String): JSONObject? {
        val s = uriStr.trim()
        val low = s.lowercase()
        return try {
            when {
                low.startsWith("vless://") -> parseVlessOrTrojan(s, "vless")
                low.startsWith("trojan://") -> parseVlessOrTrojan(s, "trojan")
                low.startsWith("vmess://") -> parseVmess(s)
                low.startsWith("ss://") -> parseShadowsocks(s)
                low.startsWith("socks://") || low.startsWith("socks5://") -> parseSocks(s)
                else -> null
            }
        } catch (_: Exception) {
            null
        }
    }

    private fun parseVlessOrTrojan(s: String, proto: String): JSONObject? {
        val uri = Uri.parse(s)
        val host = uri.host ?: return null
        val port = if (uri.port > 0) uri.port else 443
        val user = uri.userInfo ?: ""
        if (host.isBlank() || user.isBlank()) return null
        val name = urlDec(uri.fragment).ifBlank { "$proto $host" }
        val network = (uri.getQueryParameter("type") ?: "tcp").lowercase()
        val security = (uri.getQueryParameter("security") ?: if (proto == "trojan") "tls" else "none").lowercase()
        return JSONObject()
            .put("name", name)
            .put("protocol", proto)
            .put("address", host)
            .put("port", port)
            .put("uuid", if (proto == "vless") user else "")
            .put("password", if (proto == "trojan") urlDec(user) else "")
            .put("encryption", uri.getQueryParameter("encryption") ?: "none")
            .put("flow", uri.getQueryParameter("flow") ?: "")
            .put("network", network)
            .put("header_type", uri.getQueryParameter("headerType") ?: "")
            .put("host", uri.getQueryParameter("host") ?: "")
            .put("path", urlDec(uri.getQueryParameter("path")))
            .put("service_name", uri.getQueryParameter("serviceName") ?: "")
            .put("security", security)
            .put("sni", uri.getQueryParameter("sni") ?: uri.getQueryParameter("peer") ?: "")
            .put("fingerprint", uri.getQueryParameter("fp") ?: "chrome")
            .put("alpn", urlDec(uri.getQueryParameter("alpn")))
            .put("allow_insecure", (uri.getQueryParameter("allowInsecure") ?: uri.getQueryParameter("insecure")) in listOf("1", "true"))
            .put("pbk", uri.getQueryParameter("pbk") ?: "")
            .put("sid", uri.getQueryParameter("sid") ?: "")
            .put("spx", urlDec(uri.getQueryParameter("spx")))
            .put("raw_uri", s)
    }

    private fun parseVmess(s: String): JSONObject? {
        val raw = safeB64Decode(s.substring(8).substringBefore("#"))
        val j = JSONObject(raw)
        val addr = j.optString("add")
        val port = j.optString("port").toIntOrNull() ?: 443
        val uuid = j.optString("id")
        if (addr.isBlank() || uuid.isBlank()) return null
        val tls = j.optString("tls").lowercase()
        return JSONObject()
            .put("name", j.optString("ps").ifBlank { "VMess $addr" })
            .put("protocol", "vmess")
            .put("address", addr)
            .put("port", port)
            .put("uuid", uuid)
            .put("alter_id", j.optString("aid").toIntOrNull() ?: 0)
            .put("encryption", j.optString("scy").ifBlank { "auto" })
            .put("network", j.optString("net").lowercase().ifBlank { "tcp" })
            .put("header_type", j.optString("type"))
            .put("host", j.optString("host"))
            .put("path", j.optString("path"))
            .put("security", if (tls == "tls") "tls" else "none")
            .put("sni", j.optString("sni").ifBlank { j.optString("host") })
            .put("fingerprint", j.optString("fp").ifBlank { "chrome" })
            .put("alpn", j.optString("alpn"))
            .put("raw_uri", s)
    }

    private fun parseShadowsocks(s: String): JSONObject? {
        val withoutScheme = s.substring(5)
        val remark = urlDec(withoutScheme.substringAfter("#", ""))
        val main = withoutScheme.substringBefore("#").substringBefore("?")
        var method = ""
        var password = ""
        var host = ""
        var port = 443
        if (main.contains("@")) {
            val left = main.substringBefore("@")
            val right = main.substringAfter("@")
            val userInfo = if (left.contains(":")) urlDec(left) else safeB64Decode(left)
            method = userInfo.substringBefore(":")
            password = userInfo.substringAfter(":", "")
            host = right.substringBeforeLast(":").trim('[', ']')
            port = right.substringAfterLast(":").toIntOrNull() ?: 443
        } else {
            val dec = safeB64Decode(main)
            val left = dec.substringBeforeLast("@")
            val right = dec.substringAfterLast("@")
            method = left.substringBefore(":")
            password = left.substringAfter(":", "")
            host = right.substringBeforeLast(":").trim('[', ']')
            port = right.substringAfterLast(":").toIntOrNull() ?: 443
        }
        if (host.isBlank() || method.isBlank()) return null
        return JSONObject()
            .put("name", remark.ifBlank { "SS $host" })
            .put("protocol", "shadowsocks")
            .put("address", host)
            .put("port", port)
            .put("method", method)
            .put("password", password)
            .put("network", "tcp")
            .put("security", "none")
            .put("raw_uri", s)
    }

    private fun parseSocks(s: String): JSONObject? {
        val uri = Uri.parse(s)
        val host = uri.host ?: return null
        val port = if (uri.port > 0) uri.port else 1080
        val remark = urlDec(uri.fragment).ifBlank { "SOCKS $host" }
        val ui = uri.userInfo ?: ""
        return JSONObject()
            .put("name", remark)
            .put("protocol", "socks")
            .put("address", host)
            .put("port", port)
            .put("uuid", ui.substringBefore(":", ""))
            .put("password", ui.substringAfter(":", ""))
            .put("network", "tcp")
            .put("security", "none")
            .put("raw_uri", s)
    }

    fun buildXrayTunConfig(cfg: JSONObject, bypassIran: Boolean, hasIranGeo: Boolean): String {
        val proto = cfg.optString("protocol", "vless").lowercase()
        val addr = cfg.optString("address")
        val port = cfg.optInt("port", 443)

        val outbound = JSONObject().put("tag", "proxy")
        when (proto) {
            "vless" -> {
                val user = JSONObject()
                    .put("id", cfg.optString("uuid"))
                    .put("encryption", cfg.optString("encryption").ifBlank { "none" })
                val flow = cfg.optString("flow")
                if (flow.isNotBlank()) user.put("flow", flow)
                outbound.put("protocol", "vless")
                    .put("settings", JSONObject().put("vnext", JSONArray().put(
                        JSONObject().put("address", addr).put("port", port).put("users", JSONArray().put(user))
                    )))
            }
            "vmess" -> {
                val user = JSONObject()
                    .put("id", cfg.optString("uuid"))
                    .put("alterId", cfg.optInt("alter_id", 0))
                    .put("security", cfg.optString("encryption").ifBlank { "auto" })
                outbound.put("protocol", "vmess")
                    .put("settings", JSONObject().put("vnext", JSONArray().put(
                        JSONObject().put("address", addr).put("port", port).put("users", JSONArray().put(user))
                    )))
            }
            "trojan" -> {
                outbound.put("protocol", "trojan")
                    .put("settings", JSONObject().put("servers", JSONArray().put(
                        JSONObject().put("address", addr).put("port", port).put("password", cfg.optString("password"))
                    )))
            }
            "shadowsocks" -> {
                outbound.put("protocol", "shadowsocks")
                    .put("settings", JSONObject().put("servers", JSONArray().put(
                        JSONObject().put("address", addr).put("port", port)
                            .put("method", cfg.optString("method").ifBlank { "aes-256-gcm" })
                            .put("password", cfg.optString("password"))
                    )))
            }
            "socks" -> {
                val srv = JSONObject().put("address", addr).put("port", port)
                if (cfg.optString("uuid").isNotBlank()) {
                    srv.put("users", JSONArray().put(
                        JSONObject().put("user", cfg.optString("uuid")).put("pass", cfg.optString("password"))
                    ))
                }
                outbound.put("protocol", "socks")
                    .put("settings", JSONObject().put("servers", JSONArray().put(srv)))
            }
        }

        if (proto in listOf("vless", "vmess", "trojan")) {
            val net = cfg.optString("network", "tcp").lowercase()
            val sec = cfg.optString("security", "none").lowercase()
            val stream = JSONObject()
                .put("network", if (net == "h2") "http" else net)
                .put("security", sec)
                .put("sockopt", JSONObject().put("tcpNoDelay", true).put("tcpKeepAliveInterval", 15))

            val sni = cfg.optString("sni").ifBlank { cfg.optString("host").ifBlank { addr } }
            val fp = cfg.optString("fingerprint").ifBlank { "chrome" }
            if (sec == "tls") {
                val tls = JSONObject()
                    .put("serverName", sni)
                    .put("fingerprint", fp)
                    .put("allowInsecure", cfg.optBoolean("allow_insecure", false))
                val alpn = cfg.optString("alpn").split(",").map { it.trim() }.filter { it.isNotEmpty() }
                if (alpn.isNotEmpty()) tls.put("alpn", JSONArray(alpn))
                stream.put("tlsSettings", tls)
            } else if (sec == "reality") {
                stream.put("realitySettings", JSONObject()
                    .put("show", false)
                    .put("fingerprint", fp)
                    .put("serverName", sni)
                    .put("publicKey", cfg.optString("pbk"))
                    .put("shortId", cfg.optString("sid"))
                    .put("spiderX", cfg.optString("spx").ifBlank { "/" })
                )
            }

            when (net) {
                "ws" -> {
                    val ws = JSONObject().put("path", cfg.optString("path").ifBlank { "/" })
                    if (cfg.optString("host").isNotBlank()) {
                        ws.put("headers", JSONObject().put("Host", cfg.optString("host")))
                    }
                    stream.put("wsSettings", ws)
                }
                "grpc" -> {
                    stream.put("grpcSettings", JSONObject()
                        .put("serviceName", cfg.optString("service_name").ifBlank { cfg.optString("path") })
                        .put("idle_timeout", 30)
                        .put("health_check_timeout", 15)
                    )
                }
                "httpupgrade" -> {
                    val hu = JSONObject().put("path", cfg.optString("path").ifBlank { "/" })
                    if (cfg.optString("host").isNotBlank()) hu.put("host", cfg.optString("host"))
                    stream.put("httpupgradeSettings", hu)
                }
                "xhttp", "splithttp" -> {
                    val xh = JSONObject().put("path", cfg.optString("path").ifBlank { "/" })
                    if (cfg.optString("host").isNotBlank()) xh.put("host", cfg.optString("host"))
                    stream.put("xhttpSettings", xh)
                }
            }
            outbound.put("streamSettings", stream)
        }

        val rules = JSONArray()
        // Intercept TUN port-53 DNS queries through Xray's internal TCP DNS over proxy
        // (avoids SOCKS5 UDP ASSOCIATE rejections in MASQUE/usque and works on TCP-only CDN nodes)
        rules.put(JSONObject()
            .put("type", "field")
            .put("inboundTag", JSONArray(listOf("tun-in")))
            .put("port", "53")
            .put("outboundTag", "dns-out")
        )
        rules.put(JSONObject()
            .put("type", "field")
            .put("inboundTag", JSONArray(listOf("dns-internal")))
            .put("outboundTag", "proxy")
        )
        // Reject QUIC on UDP 443 for smoother video/web over tunnels
        rules.put(JSONObject().put("type", "field").put("network", "udp").put("port", "443").put("outboundTag", "block"))

        val privIps = JSONArray(listOf(
            "127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "::1/128"
        ))
        if (bypassIran) {
            val irDoms = JSONArray()
            if (hasIranGeo) irDoms.put("geosite:ir")
            irDoms.put("regexp:\\.ir$")
            irDoms.put("domain:ir")
            for (d in IRAN_DOMAINS) irDoms.put("domain:$d")
            rules.put(JSONObject().put("type", "field").put("domain", irDoms).put("outboundTag", "direct"))

            val irIps = JSONArray(privIps.toString())
            if (hasIranGeo) irIps.put("geoip:ir")
            rules.put(JSONObject().put("type", "field").put("ip", irIps).put("outboundTag", "direct"))
        } else {
            rules.put(JSONObject().put("type", "field").put("ip", privIps).put("outboundTag", "direct"))
        }
        rules.put(JSONObject().put("type", "field").put("port", "0-65535").put("outboundTag", "proxy"))

        val isIpLiteral = addr.matches(Regex("^\\d+\\.\\d+\\.\\d+\\.\\d+$")) || addr.contains(":")
        val dnsServers = JSONArray()
        if (addr.isNotBlank() && !isIpLiteral) {
            dnsServers.put(JSONObject()
                .put("address", "localhost")
                .put("domains", JSONArray(listOf("full:$addr")))
            )
        }
        dnsServers.put("tcp://1.1.1.1")
        dnsServers.put("tcp://8.8.8.8")

        val doc = JSONObject()
            .put("log", JSONObject().put("loglevel", "warning"))
            .put("stats", JSONObject())
            .put("policy", JSONObject()
                .put("system", JSONObject().put("statsOutboundUplink", true).put("statsOutboundDownlink", true))
                .put("levels", JSONObject().put("0", JSONObject().put("handshake", 10).put("connIdle", 300).put("bufferSize", 512)))
            )
            .put("dns", JSONObject()
                .put("servers", dnsServers)
                .put("queryStrategy", "UseIPv4")
                .put("tag", "dns-internal")
            )
            .put("inbounds", JSONArray()
                .put(JSONObject()
                    .put("tag", "tun-in")
                    .put("protocol", "tun")
                    .put("settings", JSONObject().put("name", "xray0").put("MTU", 1400).put("userLevel", 0))
                    .put("sniffing", JSONObject().put("enabled", true).put("destOverride", JSONArray(listOf("http", "tls", "quic"))))
                )
                .put(JSONObject()
                    .put("tag", "socks-in")
                    .put("listen", "127.0.0.1")
                    .put("port", 10808)
                    .put("protocol", "socks")
                    .put("settings", JSONObject().put("auth", "noauth").put("udp", true))
                )
            )
            .put("outbounds", JSONArray()
                .put(outbound)
                .put(JSONObject().put("tag", "direct").put("protocol", "freedom").put("settings", JSONObject()))
                .put(JSONObject().put("tag", "block").put("protocol", "blackhole").put("settings", JSONObject()))
                .put(JSONObject().put("tag", "dns-out").put("protocol", "dns"))
            )
            .put("routing", JSONObject().put("domainStrategy", "AsIs").put("rules", rules))

        return doc.toString()
    }
}
