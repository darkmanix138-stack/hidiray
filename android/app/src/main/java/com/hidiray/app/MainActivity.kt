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
import android.webkit.JavascriptInterface
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import kotlinx.coroutines.*
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.Socket
import java.net.URL

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var storage: Storage
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private var pendingConfigId: String = ""

    companion object {
        private const val REQ_VPN = 101
        private const val REQ_NOTIF = 102
        const val APP_VERSION = "2.1.1"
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
                    pushJsEvent("update", JSONObject()
                        .put("checked", true)
                        .put("has_update", hasUpd)
                        .put("latest_version", latest.ifBlank { APP_VERSION })
                        .put("release_url", j.optString("html_url").ifBlank { "$GITHUB_URL/releases/latest" })
                    )
                } catch (_: Exception) {
                    pushJsEvent("update", JSONObject().put("checked", true).put("has_update", false).put("error", "1"))
                }
            }
        }

        private fun tcpPing(host: String, port: Int): Int {
            if (host.isBlank() || port <= 0) return -1
            val t0 = System.nanoTime()
            return try {
                Socket().use { sock ->
                    sock.connect(InetSocketAddress(host, port), 2400)
                }
                maxOf(1, ((System.nanoTime() - t0) / 1_000_000L).toInt())
            } catch (_: Exception) {
                -1
            }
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
