package com.hidiray.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.net.VpnService
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.webkit.JavascriptInterface
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import kotlinx.coroutines.*
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.File
import java.io.FileOutputStream
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.Proxy
import java.net.Socket
import java.net.URL

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var storage: Storage
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private var pendingConfigId: String = ""
    private var pendingApkFile: File? = null
    @Volatile private var downloadingUpdate: Boolean = false

    companion object {
        private const val REQ_VPN = 101
        private const val REQ_NOTIF = 102
        private const val REQ_INSTALL_UNKNOWN = 103
        const val APP_VERSION = "2.5.2"
        const val GITHUB_URL = "https://github.com/darkmanix138-stack/hidiray"
    }

    private fun isEnglish(): Boolean = storage.getSettings().optString("language") == "en"

    private fun themeBgColor(theme: String): Int = when (theme) {
        "cyber_neon" -> 0xFF0D0F14.toInt()
        "volcanic", "sunset" -> 0xFF0F0E11.toInt()
        "venom" -> 0xFF050309.toInt()
        "neon" -> 0xFF0A0A0F.toInt()
        "emerald" -> 0xFF0C1512.toInt()
        "galaxy" -> 0xFF060618.toInt()
        "amoled" -> 0xFF000000.toInt()
        "cloud" -> 0xFFF8FAFC.toInt()
        else -> 0xFF0B1020.toInt()
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        storage = Storage(this)

        if (Build.VERSION.SDK_INT >= 33) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQ_NOTIF)
            }
        }

        val initialBg = themeBgColor(storage.getSettings().optString("theme", "midnight"))
        webView = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.cacheMode = WebSettings.LOAD_NO_CACHE
            settings.allowFileAccess = true
            setBackgroundColor(initialBg)
            webViewClient = WebViewClient()
            addJavascriptInterface(AndroidBridge(), "AndroidBridge")
        }
        setContentView(webView)
        webView.loadUrl("file:///android_asset/www/index.html")

        HidiRayVpnService.onStateListener = { st ->
            pushJsEvent("state", st)
        }
    }

    override fun onDestroy() {
        HidiRayVpnService.onStateListener = null
        scope.cancel()
        super.onDestroy()
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQ_VPN && resultCode == Activity.RESULT_OK) {
            launchVpnService(pendingConfigId)
        } else if (requestCode == REQ_INSTALL_UNKNOWN) {
            val f = pendingApkFile
            if (f != null && f.exists()) {
                pendingApkFile = null
                installApkFile(f)
            }
        }
    }

    private fun installApkFile(apkFile: File) {
        if (!apkFile.exists()) return
        runOnUiThread {
            try {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !packageManager.canRequestPackageInstalls()) {
                    pendingApkFile = apkFile
                    val permIntent = Intent(
                        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:$packageName")
                    )
                    @Suppress("DEPRECATION")
                    startActivityForResult(permIntent, REQ_INSTALL_UNKNOWN)
                    return@runOnUiThread
                }
                val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", apkFile)
                val intent = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(uri, "application/vnd.android.package-archive")
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                startActivity(intent)
            } catch (e: Exception) {
                pushJsEvent("update_progress", JSONObject()
                    .put("status", "error")
                    .put("error", e.message ?: if (isEnglish()) "Install failed" else "خطا در اجرای نصب")
                )
            }
        }
    }

    private fun launchVpnService(configId: String) {
        val intent = Intent(this, HidiRayVpnService::class.java).apply {
            action = HidiRayVpnService.ACTION_START
            putExtra(HidiRayVpnService.EXTRA_CONFIG_ID, configId)
        }
        ContextCompat.startForegroundService(this, intent)
    }

    private fun pushJsEvent(type: String, payload: Any) {
        val msg = JSONObject().put("type", type).put("data", payload).toString()
        val escaped = JSONObject.quote(msg)
        runOnUiThread {
            try {
                webView.evaluateJavascript("window.onAndroidEvent && window.onAndroidEvent(JSON.parse($escaped));", null)
            } catch (_: Exception) {}
        }
    }

    private fun buildBootstrap(): JSONObject = JSONObject()
        .put("version", APP_VERSION)
        .put("author", "DarkManix")
        .put("github", GITHUB_URL)
        .put("state", HidiRayVpnService.snapshot())
        .put("settings", storage.getSettings())
        .put("configs", storage.listConfigs())
        .put("subscriptions", storage.listSubs())
        .put("groups", storage.listGroups())

    inner class AndroidBridge {

        @JavascriptInterface
        fun getBootstrap(): String = buildBootstrap().toString()

        @JavascriptInterface
        fun connect(configId: String) {
            runOnUiThread {
                val targetId = if (configId.isNotBlank()) {
                    configId
                } else {
                    val b = storage.getSettings().optString("selected_builtin_mode")
                    if (b.isNotBlank()) "builtin:$b" else storage.getSettings().optString("selected_config_id")
                }
                pendingConfigId = targetId
                if (targetId.startsWith("builtin:")) {
                    storage.updateSettings(JSONObject().put("selected_builtin_mode", targetId.removePrefix("builtin:")))
                } else if (targetId.isNotBlank()) {
                    storage.updateSettings(JSONObject().put("selected_config_id", targetId).put("selected_builtin_mode", ""))
                }
                val prep = VpnService.prepare(this@MainActivity)
                if (prep != null) {
                    @Suppress("DEPRECATION")
                    startActivityForResult(prep, REQ_VPN)
                } else {
                    launchVpnService(targetId)
                }
            }
        }

        @JavascriptInterface
        fun disconnect() {
            val intent = Intent(this@MainActivity, HidiRayVpnService::class.java).setAction(HidiRayVpnService.ACTION_STOP)
            startService(intent)
        }

        @JavascriptInterface
        fun selectConfig(configId: String): String {
            if (configId.startsWith("builtin:")) {
                storage.updateSettings(JSONObject().put("selected_builtin_mode", configId.removePrefix("builtin:")))
            } else {
                storage.updateSettings(JSONObject().put("selected_config_id", configId).put("selected_builtin_mode", ""))
            }
            return buildBootstrap().toString()
        }

        @JavascriptInterface
        fun deleteConfig(configId: String): String {
            storage.deleteConfig(configId)
            return buildBootstrap().toString()
        }

        @JavascriptInterface
        fun createGroup(name: String, icon: String): String {
            storage.createGroup(name, icon)
            return buildBootstrap().toString()
        }

        @JavascriptInterface
        fun deleteGroup(groupId: String): String {
            storage.deleteGroup(groupId)
            return buildBootstrap().toString()
        }

        @JavascriptInterface
        fun deleteSub(subId: String): String {
            storage.deleteSub(subId)
            return buildBootstrap().toString()
        }

        @JavascriptInterface
        fun saveSettings(jsonStr: String): String {
            val patch = JSONObject(jsonStr)
            val updated = storage.updateSettings(patch)
            if (patch.has("theme")) {
                val bg = themeBgColor(updated.optString("theme", "midnight"))
                runOnUiThread { try { webView.setBackgroundColor(bg) } catch (_: Exception) {} }
            }
            return buildBootstrap().toString()
        }

        @JavascriptInterface
        fun getClipboard(): String {
            var res = ""
            val latch = java.util.concurrent.CountDownLatch(1)
            runOnUiThread {
                try {
                    val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    res = cm.primaryClip?.getItemAt(0)?.coerceToText(this@MainActivity)?.toString() ?: ""
                } catch (_: Exception) {}
                latch.countDown()
            }
            try { latch.await() } catch (_: Exception) {}
            return res
        }

        @JavascriptInterface
        fun copyText(text: String) {
            runOnUiThread {
                try {
                    val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    cm.setPrimaryClip(ClipData.newPlainText("HidiRay", text))
                } catch (_: Exception) {}
            }
        }

        @JavascriptInterface
        fun openUrl(url: String) {
            if (url.startsWith("https://") || url.startsWith("http://")) {
                runOnUiThread {
                    try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) } catch (_: Exception) {}
                }
            }
        }

        @JavascriptInterface
        fun importText(text: String, groupId: String, subId: String) {
            scope.launch(Dispatchers.IO) {
                try {
                    val subUrl = ConfigParser.unwrapSubUrl(text)
                    if (subUrl.isNotEmpty() && subId.isEmpty() && groupId.isEmpty()) {
                        val fetched = ConfigParser.fetchSubscription(subUrl)
                        val sub = storage.addSub(JSONObject()
                            .put("name", fetched.title)
                            .put("url", subUrl)
                            .put("upload", fetched.upload)
                            .put("download", fetched.download)
                            .put("total", fetched.total)
                            .put("expire", fetched.expire)
                            .put("node_count", fetched.configs.size)
                        )
                        storage.addConfigs(fetched.configs, subId = sub.optString("id"))
                        pushJsEvent("import_done", JSONObject().put("ok", true).put("type", "sub").put("count", fetched.configs.size).put("bootstrap", buildBootstrap()))
                    } else {
                        val parsed = ConfigParser.parseContent(text)
                        if (parsed.isEmpty()) {
                            val msg = if (isEnglish()) "No valid config or subscription link found" else "کانفیگ یا لینک اشتراک معتبری یافت نشد"
                            pushJsEvent("import_done", JSONObject().put("ok", false).put("error", msg))
                            return@launch
                        }
                        storage.addConfigs(parsed, subId = subId, groupId = groupId)
                        pushJsEvent("import_done", JSONObject().put("ok", true).put("type", "configs").put("count", parsed.size).put("bootstrap", buildBootstrap()))
                    }
                } catch (e: Exception) {
                    val fallback = if (isEnglish()) "Import failed" else "خطا در وارد کردن"
                    pushJsEvent("import_done", JSONObject().put("ok", false).put("error", e.message ?: fallback))
                }
            }
        }

        @JavascriptInterface
        fun refreshSub(subId: String) {
            scope.launch(Dispatchers.IO) {
                try {
                    val subs = storage.listSubs()
                    var url = ""
                    for (i in 0 until subs.length()) {
                        val s = subs.getJSONObject(i)
                        if (s.optString("id") == subId) { url = s.optString("url"); break }
                    }
                    if (url.isBlank()) throw IllegalStateException(if (isEnglish()) "Subscription not found" else "اشتراک یافت نشد")
                    val fetched = ConfigParser.fetchSubscription(url)
                    storage.replaceSubConfigs(subId, fetched.configs)
                    storage.updateSub(subId, JSONObject()
                        .put("upload", fetched.upload)
                        .put("download", fetched.download)
                        .put("total", fetched.total)
                        .put("expire", fetched.expire)
                        .put("node_count", fetched.configs.size)
                    )
                    pushJsEvent("sub_updated", JSONObject().put("ok", true).put("count", fetched.configs.size).put("bootstrap", buildBootstrap()))
                } catch (e: Exception) {
                    val fallback = if (isEnglish()) "Update failed" else "خطا در بروزرسانی"
                    pushJsEvent("sub_updated", JSONObject().put("ok", false).put("error", e.message ?: fallback))
                }
            }
        }

        @JavascriptInterface
        fun pingConfigs(idsJson: String, autoConnectBest: Boolean) {
            scope.launch(Dispatchers.IO) {
                val idSet = mutableSetOf<String>()
                try {
                    val arr = JSONArray(idsJson)
                    for (i in 0 until arr.length()) idSet.add(arr.getString(i))
                } catch (_: Exception) {}

                val all = storage.listConfigs()
                val targets = mutableListOf<JSONObject>()
                for (i in 0 until all.length()) {
                    val c = all.getJSONObject(i)
                    if (idSet.isEmpty() || idSet.contains(c.optString("id"))) targets.add(c)
                }

                val results = java.util.concurrent.ConcurrentHashMap<String, Int>()
                val jobs = targets.map { cfg ->
                    async {
                        val ms = tcpPing(cfg.optString("address"), cfg.optInt("port", 443))
                        val cid = cfg.optString("id")
                        storage.updatePing(cid, ms)
                        results[cid] = ms
                        pushJsEvent("ping", JSONObject().put("id", cid).put("ms", ms))
                    }
                }
                jobs.awaitAll()
                storage.sortConfigsByPing()

                val best = results.entries.filter { it.value > 0 }.minByOrNull { it.value }
                if (autoConnectBest && best != null) {
                    connect(best.key)
                }
                pushJsEvent("ping_done", JSONObject()
                    .put("best_id", best?.key ?: "")
                    .put("best_ms", best?.value ?: -1)
                    .put("bootstrap", buildBootstrap())
                )
            }
        }

        @JavascriptInterface
        fun testActiveDelay() {
            scope.launch(Dispatchers.IO) {
                val ms = HidiRayVpnService.measureActiveDelay()
                pushJsEvent("active_ping", JSONObject().put("ms", ms))
            }
        }

        @JavascriptInterface
        fun testHealth() {
            scope.launch(Dispatchers.IO) {
                val probes = mapOf(
                    "masque1" to listOf("162.159.198.2" to 443, "162.159.199.2" to 443, "162.159.195.2" to 443, "162.159.198.2" to 4443, "188.114.96.3" to 443),
                    "masque2" to listOf("162.159.198.2" to 8443, "162.159.199.2" to 443, "162.159.193.10" to 443, "162.159.198.2" to 443, "188.114.98.3" to 443),
                    "gool" to listOf("162.159.192.1" to 443, "162.159.199.2" to 443, "162.159.198.2" to 443, "188.114.97.2" to 443, "188.114.96.3" to 443),
                    "psiphon" to listOf("104.16.132.229" to 443, "www.cloudflare.com" to 443, "github.com" to 443, "151.101.1.69" to 443)
                )
                val bPings = JSONObject()
                val jobs = probes.map { (key, list) ->
                    async {
                        var best = -1
                        for ((h, p) in list) {
                            val ms = tcpPing(h, p)
                            if (ms > 0 && (best == -1 || ms < best)) {
                                best = ms
                                if (ms < 350) break
                            }
                        }
                        synchronized(bPings) { bPings.put(key, best) }
                    }
                }

                var activeMs = -1L
                var exitIp = ""
                var exitCc = ""
                val connected = HidiRayVpnService.status == "connected"
                if (connected) {
                    activeMs = HidiRayVpnService.measureActiveDelay()
                    val proxy = Proxy(Proxy.Type.SOCKS, InetSocketAddress("127.0.0.1", 10808))
                    if (activeMs <= 0L) {
                        try {
                            val t0 = System.nanoTime()
                            val c = (URL("https://cp.cloudflare.com/generate_204").openConnection(proxy) as HttpURLConnection).apply {
                                connectTimeout = 5000
                                readTimeout = 5000
                            }
                            if (c.responseCode in 200..399) {
                                activeMs = maxOf(1L, (System.nanoTime() - t0) / 1_000_000L)
                            }
                            c.disconnect()
                        } catch (_: Exception) {}
                    }
                    try {
                        val conn = (URL("https://cloudflare.com/cdn-cgi/trace").openConnection(proxy) as HttpURLConnection).apply {
                            connectTimeout = 6000
                            readTimeout = 6000
                            setRequestProperty("User-Agent", "HidiRay/$APP_VERSION")
                        }
                        val txt = BufferedReader(InputStreamReader(conn.inputStream, Charsets.UTF_8)).use { it.readText() }
                        conn.disconnect()
                        for (ln in txt.lines()) {
                            if (ln.startsWith("ip=")) exitIp = ln.substring(3).trim()
                            else if (ln.startsWith("loc=")) exitCc = ln.substring(4).trim().uppercase()
                        }
                    } catch (_: Exception) {}
                }
                jobs.awaitAll()

                val healthy = if (connected) activeMs > 0L else {
                    listOf("masque1", "masque2", "gool", "psiphon").any { bPings.optInt(it, -1) > 0 }
                }
                pushJsEvent("health_result", JSONObject()
                    .put("via_proxy", connected)
                    .put("healthy", healthy)
                    .put("ping_ms", if (connected) activeMs else -1L)
                    .put("ip", exitIp)
                    .put("country_code", exitCc)
                    .put("builtin_pings", bPings)
                )
            }
        }

        @JavascriptInterface
        fun runSpeedTest() {
            scope.launch(Dispatchers.IO) {
                val connected = HidiRayVpnService.status == "connected"
                val proxy = if (connected) Proxy(Proxy.Type.SOCKS, InetSocketAddress("127.0.0.1", 10808)) else Proxy.NO_PROXY
                try {
                    pushJsEvent("speedtest_update", JSONObject().put("running", true).put("phase", "ping").put("progress", 12))
                    var pingMs = if (connected) HidiRayVpnService.measureActiveDelay().toInt() else -1
                    if (pingMs <= 0) {
                        val t0 = System.nanoTime()
                        val c = (URL("https://www.gstatic.com/generate_204").openConnection(proxy) as HttpURLConnection).apply {
                            connectTimeout = 6000; readTimeout = 6000
                        }
                        c.responseCode
                        c.disconnect()
                        pingMs = maxOf(1, ((System.nanoTime() - t0) / 1_000_000L).toInt())
                    }
                    pushJsEvent("speedtest_update", JSONObject().put("running", true).put("phase", "download").put("progress", 35).put("ping_ms", pingMs))

                    // Download test (4 MB via Cloudflare speed endpoint)
                    val dlStart = System.nanoTime()
                    var dlBytes = 0L
                    val dlConn = (URL("https://speed.cloudflare.com/__down?bytes=4000000").openConnection(proxy) as HttpURLConnection).apply {
                        connectTimeout = 9000; readTimeout = 14000
                        setRequestProperty("User-Agent", "HidiRay/$APP_VERSION")
                    }
                    dlConn.inputStream.use { inp ->
                        val buf = ByteArray(32768)
                        while (true) {
                            val n = inp.read(buf)
                            if (n <= 0) break
                            dlBytes += n
                            if ((System.nanoTime() - dlStart) > 8_000_000_000L) break
                        }
                    }
                    dlConn.disconnect()
                    val dlSec = maxOf(0.1, (System.nanoTime() - dlStart) / 1_000_000_000.0)
                    val downMbps = Math.round(((dlBytes * 8.0) / dlSec / 1_000_000.0) * 100.0) / 100.0
                    pushJsEvent("speedtest_update", JSONObject().put("running", true).put("phase", "upload").put("progress", 72).put("ping_ms", pingMs).put("down_mbps", downMbps))

                    // Upload test (1.2 MB via Cloudflare speed endpoint)
                    var upMbps = 0.0
                    try {
                        val payload = ByteArray(1_200_000) { 0x41 }
                        val upStart = System.nanoTime()
                        val upConn = (URL("https://speed.cloudflare.com/__up").openConnection(proxy) as HttpURLConnection).apply {
                            requestMethod = "POST"
                            doOutput = true
                            connectTimeout = 9000; readTimeout = 14000
                            setFixedLengthStreamingMode(payload.size)
                            setRequestProperty("Content-Type", "application/octet-stream")
                            setRequestProperty("User-Agent", "HidiRay/$APP_VERSION")
                        }
                        upConn.outputStream.use { it.write(payload); it.flush() }
                        upConn.responseCode
                        upConn.disconnect()
                        val upSec = maxOf(0.1, (System.nanoTime() - upStart) / 1_000_000_000.0)
                        upMbps = Math.round(((payload.size * 8.0) / upSec / 1_000_000.0) * 100.0) / 100.0
                    } catch (_: Exception) {}

                    pushJsEvent("speedtest_update", JSONObject()
                        .put("running", false).put("phase", "done").put("progress", 100)
                        .put("ping_ms", pingMs).put("down_mbps", downMbps).put("up_mbps", upMbps)
                        .put("via_proxy", connected)
                    )
                } catch (e: Exception) {
                    pushJsEvent("speedtest_update", JSONObject()
                        .put("running", false).put("phase", "error").put("progress", 0)
                        .put("error", e.message ?: if (isEnglish()) "Speed test failed" else "خطا در تست سرعت")
                    )
                }
            }
        }

        @JavascriptInterface
        fun checkUpdate() {
            scope.launch(Dispatchers.IO) {
                try {
                    val conn = (URL("https://api.github.com/repos/darkmanix138-stack/hidiray/releases/latest").openConnection() as HttpURLConnection).apply {
                        connectTimeout = 8000
                        readTimeout = 8000
                        setRequestProperty("User-Agent", "HidiRay/$APP_VERSION")
                        setRequestProperty("Accept", "application/vnd.github+json")
                    }
                    val txt = BufferedReader(InputStreamReader(conn.inputStream, Charsets.UTF_8)).use { it.readText() }
                    conn.disconnect()
                    val j = JSONObject(txt)
                    val latest = j.optString("tag_name").trimStart('v', 'V')
                    val hasUpd = isNewer(latest, APP_VERSION)
                    val abis = Build.SUPPORTED_ABIS.map { it.lowercase() }
                    val wantAbi = when {
                        abis.any { it.contains("arm64") } -> "arm64-v8a"
                        abis.any { it.contains("armeabi-v7a") } -> "armeabi-v7a"
                        else -> "universal"
                    }
                    var dlUrl = ""
                    var dlSize = 0L
                    var univUrl = ""
                    var univSize = 0L
                    val assets = j.optJSONArray("assets")
                    if (assets != null) {
                        for (i in 0 until assets.length()) {
                            val a = assets.getJSONObject(i)
                            val nm = a.optString("name").lowercase()
                            if (!nm.endsWith(".apk")) continue
                            val u = a.optString("browser_download_url")
                            val sz = a.optLong("size", 0L)
                            if (nm.contains(wantAbi)) { dlUrl = u; dlSize = sz }
                            if (nm.contains("universal")) { univUrl = u; univSize = sz }
                        }
                    }
                    if (dlUrl.isBlank()) { dlUrl = univUrl; dlSize = univSize }
                    pushJsEvent("update", JSONObject()
                        .put("checked", true)
                        .put("has_update", hasUpd)
                        .put("latest_version", latest.ifBlank { APP_VERSION })
                        .put("download_url", dlUrl)
                        .put("asset_size", dlSize)
                        .put("release_url", j.optString("html_url").ifBlank { "$GITHUB_URL/releases/latest" })
                    )
                } catch (_: Exception) {
                    pushJsEvent("update", JSONObject().put("checked", true).put("has_update", false).put("error", "1"))
                }
            }
        }

        @JavascriptInterface
        fun downloadAndInstallUpdate(urlStr: String, version: String) {
            if (downloadingUpdate) return
            if (!urlStr.startsWith("https://") && !urlStr.startsWith("http://")) {
                pushJsEvent("update_progress", JSONObject()
                    .put("status", "error")
                    .put("error", if (isEnglish()) "Invalid update link" else "لینک آپدیت معتبر نیست")
                )
                return
            }
            downloadingUpdate = true
            scope.launch(Dispatchers.IO) {
                val safeVer = version.replace(Regex("[^0-9A-Za-z._-]"), "").ifBlank { "latest" }
                val updDir = File(cacheDir, "updates").apply { if (!exists()) mkdirs() }
                val apkFile = File(updDir, "HidiRay-v$safeVer.apk")
                val partFile = File(updDir, "HidiRay-v$safeVer.apk.part")
                try {
                    pushJsEvent("update_progress", JSONObject()
                        .put("status", "downloading").put("percent", 1)
                        .put("downloaded_bytes", 0L).put("total_bytes", 0L).put("version", safeVer)
                    )
                    var currentUrl = urlStr
                    var conn: HttpURLConnection? = null
                    for (hop in 0 until 6) {
                        val c = (URL(currentUrl).openConnection() as HttpURLConnection).apply {
                            connectTimeout = 15000
                            readTimeout = 30000
                            instanceFollowRedirects = false
                            setRequestProperty("User-Agent", "HidiRay/$APP_VERSION")
                        }
                        val code = c.responseCode
                        if (code in listOf(301, 302, 303, 307, 308)) {
                            val loc = c.getHeaderField("Location") ?: break
                            c.disconnect()
                            currentUrl = URL(URL(currentUrl), loc).toString()
                        } else {
                            conn = c
                            break
                        }
                    }
                    if (conn == null || conn.responseCode !in 200..299) {
                        throw IllegalStateException("HTTP ${conn?.responseCode ?: 0}")
                    }
                    val total = conn.contentLengthLong.coerceAtLeast(0L)
                    var done = 0L
                    var lastEmit = 0L
                    conn.inputStream.use { inp ->
                        FileOutputStream(partFile).use { out ->
                            val buf = ByteArray(32768)
                            while (true) {
                                val n = inp.read(buf)
                                if (n <= 0) break
                                out.write(buf, 0, n)
                                done += n
                                val now = System.currentTimeMillis()
                                if (now - lastEmit >= 220L) {
                                    val pct = if (total > 0L) ((done * 100L) / total).toInt().coerceIn(1, 99) else 50
                                    pushJsEvent("update_progress", JSONObject()
                                        .put("status", "downloading")
                                        .put("percent", pct)
                                        .put("downloaded_bytes", done)
                                        .put("total_bytes", total)
                                        .put("version", safeVer)
                                    )
                                    lastEmit = now
                                }
                            }
                        }
                    }
                    conn.disconnect()
                    if (!partFile.exists() || partFile.length() < 3_000_000L) {
                        partFile.delete()
                        throw IllegalStateException(if (isEnglish()) "Incomplete APK download" else "دانلود فایل آپدیت ناقص بود")
                    }
                    if (apkFile.exists()) apkFile.delete()
                    partFile.renameTo(apkFile)
                    pushJsEvent("update_progress", JSONObject()
                        .put("status", "ready")
                        .put("percent", 100)
                        .put("downloaded_bytes", apkFile.length())
                        .put("total_bytes", apkFile.length())
                        .put("version", safeVer)
                    )
                    installApkFile(apkFile)
                } catch (e: Exception) {
                    try { partFile.delete() } catch (_: Exception) {}
                    pushJsEvent("update_progress", JSONObject()
                        .put("status", "error")
                        .put("error", e.message ?: if (isEnglish()) "Download failed" else "خطا در دانلود آپدیت")
                    )
                } finally {
                    downloadingUpdate = false
                }
            }
        }

        private fun tcpPing(host: String, port: Int): Int {
            if (host.isBlank() || port <= 0) return -1
            val addr = try {
                java.net.InetAddress.getByName(host)
            } catch (_: Exception) {
                return -1
            }
            var best = -1
            for (attempt in 0 until 2) {
                val t0 = System.nanoTime()
                try {
                    Socket().use { sock ->
                        sock.connect(InetSocketAddress(addr, port), 2400)
                    }
                    val ms = maxOf(1, ((System.nanoTime() - t0) / 1_000_000L).toInt())
                    if (best == -1 || ms < best) best = ms
                } catch (_: Exception) {
                    if (best == -1) break
                }
            }
            return best
        }

        private fun isNewer(latest: String, current: String): Boolean {
            val a = latest.split(".").mapNotNull { it.toIntOrNull() }
            val b = current.split(".").mapNotNull { it.toIntOrNull() }
            for (i in 0 until maxOf(a.size, b.size)) {
                val av = a.getOrElse(i) { 0 }
                val bv = b.getOrElse(i) { 0 }
                if (av > bv) return true
                if (av < bv) return false
            }
            return false
        }
    }
}
