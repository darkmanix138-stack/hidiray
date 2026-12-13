package com.hidiray.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.VpnService
import android.os.Build
import android.os.ParcelFileDescriptor
import androidx.core.app.NotificationCompat
import go.Seq
import kotlinx.coroutines.*
import libv2ray.CoreCallbackHandler
import libv2ray.CoreController
import libv2ray.Libv2ray
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket

class HidiRayVpnService : VpnService() {

    companion object {
        const val ACTION_START = "com.hidiray.app.START"
        const val ACTION_STOP = "com.hidiray.app.STOP"
        const val EXTRA_CONFIG_ID = "config_id"
        private const val CHANNEL_ID = "hidiray_vpn_channel"
        private const val NOTIF_ID = 1001

        @Volatile var status: String = "disconnected"
        @Volatile var lastError: String = ""
        @Volatile var activeConfigId: String = ""
        @Volatile var activeConfigName: String = ""
        @Volatile var activeBuiltinMode: String = ""
        @Volatile var connectedAt: Long = 0L
        @Volatile var upSpeed: Long = 0L
        @Volatile var downSpeed: Long = 0L
        @Volatile var totalUp: Long = 0L
        @Volatile var totalDown: Long = 0L

        @Volatile private var activeCore: CoreController? = null
        @Volatile var onStateListener: ((JSONObject) -> Unit)? = null

        fun snapshot(): JSONObject {
            val uptime = if (status == "connected" && connectedAt > 0L) ((System.currentTimeMillis() - connectedAt) / 1000L) else 0L
            return JSONObject()
                .put("status", status)
                .put("last_error", lastError)
                .put("active_config_id", activeConfigId)
                .put("active_config_name", activeConfigName)
                .put("active_builtin_mode", activeBuiltinMode)
                .put("uptime", uptime)
                .put("up_speed", upSpeed)
                .put("down_speed", downSpeed)
                .put("total_up", totalUp)
                .put("total_down", totalDown)
        }

        fun measureActiveDelay(): Long {
            val core = activeCore ?: return -1L
            return try {
                core.measureDelay("https://www.gstatic.com/generate_204")
            } catch (_: Exception) {
                -1L
            }
        }
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var tunInterface: ParcelFileDescriptor? = null
    private var coreController: CoreController? = null
    private var helperProcess: Process? = null
    private var helperDrainJob: Job? = null
    private var statsJob: Job? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                stopTunnel()
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_START -> {
                val cfgId = intent.getStringExtra(EXTRA_CONFIG_ID) ?: ""
                val en = Storage(this).getSettings().optString("language") == "en"
                startForegroundSafe(if (en) "Connecting..." else "در حال اتصال...", en)
                scope.launch { startTunnel(cfgId) }
                return START_STICKY
            }
        }
        return START_NOT_STICKY
    }

    private fun copyGeoAssetsIfNeeded(): Pair<File, Boolean> {
        val dir = File(filesDir, "geo")
        if (!dir.exists()) dir.mkdirs()
        var ok = true
        for (name in listOf("geoip.dat", "geosite.dat")) {
            val target = File(dir, name)
            if (!target.exists() || target.length() < 100_000L) {
                try {
                    assets.open("geo/$name").use { inp ->
                        FileOutputStream(target).use { out -> inp.copyTo(out) }
                    }
                } catch (_: Exception) {
                    ok = false
                }
            }
        }
        return dir to (ok && File(dir, "geosite.dat").length() > 100_000L && File(dir, "geoip.dat").length() > 100_000L)
    }

    private fun pickFreePort(preferred: Int = 10860): Int {
        for (p in preferred..(preferred + 30)) {
            try {
                ServerSocket(p).use { return p }
            } catch (_: Exception) {}
        }
        return try {
            ServerSocket(0).use { it.localPort }
        } catch (_: Exception) {
            preferred
        }
    }

    private fun isProcessRunning(p: Process): Boolean {
        return try {
            p.exitValue()
            false
        } catch (_: IllegalThreadStateException) {
            true
        }
    }

    private fun waitProcessFinish(p: Process, timeoutMs: Long): Int? {
        val end = System.currentTimeMillis() + timeoutMs
        while (System.currentTimeMillis() < end) {
            try {
                return p.exitValue()
            } catch (_: IllegalThreadStateException) {
                Thread.sleep(150)
            }
        }
        return null
    }

    private data class UsqueAttempt(val http2: Boolean, val connectPort: Int, val timeoutMs: Long)

    private fun isValidUsqueConfig(cfgFile: File): Boolean {
        if (!cfgFile.exists() || cfgFile.length() < 100L) return false
        return try {
            val j = JSONObject(cfgFile.readText())
            j.optString("private_key").isNotBlank() &&
                (j.optString("endpoint_v4").isNotBlank() || j.optString("endpoint_h2_v4").isNotBlank())
        } catch (_: Exception) {
            false
        }
    }

    private fun startBuiltinHelper(mode: String, en: Boolean): JSONObject {
        val workDir = File(filesDir, "builtin").apply { if (!exists()) mkdirs() }
        val nativeDir = File(applicationInfo.nativeLibraryDir)
        val socksPort = pickFreePort(10860)

        fun buildProc(args: List<String>): ProcessBuilder {
            return ProcessBuilder(args).apply {
                directory(workDir)
                redirectErrorStream(true)
                environment()["HOME"] = workDir.absolutePath
                environment()["TMPDIR"] = cacheDir.absolutePath
                environment()["XDG_CONFIG_HOME"] = workDir.absolutePath
            }
        }

        val label = when (mode) {
            "masque1" -> "MASQUE 1"
            "masque2" -> "MASQUE 2"
            else -> "Gool"
        }

        val bin = File(nativeDir, "libusque.so")
        if (!bin.exists()) {
            throw IllegalStateException(if (en) "$label engine not bundled" else "موتور $label یافت نشد")
        }

        val cfgName = if (mode == "gool") "usque_gool_config.json" else "usque_config.json"
        val cfgFile = File(workDir, cfgName)
        if (!isValidUsqueConfig(cfgFile)) {
            try { cfgFile.delete() } catch (_: Exception) {}
            val regProc = buildProc(listOf(bin.absolutePath, "-c", cfgFile.absolutePath, "register", "--accept-tos")).start()
            val reader = scope.launch {
                try {
                    regProc.inputStream.bufferedReader().useLines { lines ->
                        lines.forEach { _ -> }
                    }
                } catch (_: Exception) {}
            }
            val rc = waitProcessFinish(regProc, 25_000L)
            if (rc == null) {
                try { regProc.destroy() } catch (_: Exception) {}
            }
            reader.cancel()
            if (!isValidUsqueConfig(cfgFile)) {
                throw IllegalStateException(
                    if (en) "$label registration failed. Check internet." else "ثبت‌نام خودکار $label ناموفق بود. اینترنت را بررسی کنید."
                )
            }
        }

        val attempts = when (mode) {
            "masque1" -> listOf(
                UsqueAttempt(false, 443, 2_800L),
                UsqueAttempt(true, 4443, 10_000L),
                UsqueAttempt(true, 443, 14_000L),
                UsqueAttempt(true, 8443, 10_000L)
            )
            "masque2" -> listOf(
                UsqueAttempt(true, 8443, 10_000L),
                UsqueAttempt(true, 443, 14_000L),
                UsqueAttempt(true, 4443, 10_000L)
            )
            else -> listOf(
                UsqueAttempt(true, 4443, 10_000L),
                UsqueAttempt(true, 8443, 10_000L),
                UsqueAttempt(true, 443, 14_000L)
            )
        }

        var connectedProc: Process? = null
        var connectedDrain: Job? = null

        for (att in attempts) {
            val cmd = mutableListOf(
                bin.absolutePath,
                "-c", cfgFile.absolutePath,
                "socks",
                "-b", "127.0.0.1",
                "-p", socksPort.toString(),
                "-S",
                "-d", "1.1.1.1",
                "-d", "8.8.8.8",
                "-P", att.connectPort.toString(),
                "-k", "20s",
                "--always-reconnect"
            )
            if (att.http2) cmd.add("--http2")

            val proc = buildProc(cmd).start()
            val connectedFlag = java.util.concurrent.atomic.AtomicBoolean(false)
            val drainJob = scope.launch {
                try {
                    proc.inputStream.bufferedReader().useLines { lines ->
                        lines.forEach { ln ->
                            if (ln.contains("Connected to MASQUE server", ignoreCase = true)) {
                                connectedFlag.set(true)
                            }
                        }
                    }
                } catch (_: Exception) {}
            }

            val deadline = System.currentTimeMillis() + att.timeoutMs
            var ok = false
            while (System.currentTimeMillis() < deadline) {
                if (!isProcessRunning(proc)) break
                if (connectedFlag.get()) {
                    try {
                        Socket().use { s -> s.connect(InetSocketAddress("127.0.0.1", socksPort), 250) }
                        ok = true
                        break
                    } catch (_: Exception) {}
                }
                Thread.sleep(150)
            }

            if (ok) {
                connectedProc = proc
                connectedDrain = drainJob
                break
            } else {
                drainJob.cancel()
                try { proc.destroy() } catch (_: Exception) {}
                Thread.sleep(150)
            }
        }

        if (connectedProc == null) {
            throw IllegalStateException(
                if (en) "$label could not connect on this network" else "اتصال $label روی این اینترنت برقرار نشد"
            )
        }

        helperProcess = connectedProc
        helperDrainJob = connectedDrain

        return JSONObject()
            .put("id", "builtin:$mode")
            .put("name", label)
            .put("protocol", "socks")
            .put("address", "127.0.0.1")
            .put("port", socksPort)
            .put("uuid", "")
            .put("password", "")
            .put("network", "tcp")
            .put("security", "none")
    }

    private fun startTunnel(configId: String) {
        stopTunnel(emit = false)
        val storage = Storage(this)
        val settings = storage.getSettings()
        val en = settings.optString("language") == "en"

        val builtinMode = when {
            configId.startsWith("builtin:") -> configId.removePrefix("builtin:").lowercase()
            configId.isBlank() && settings.optString("selected_builtin_mode").isNotBlank() ->
                settings.optString("selected_builtin_mode").lowercase()
            else -> ""
        }

        val normalCfg = if (builtinMode.isBlank()) {
            storage.getConfig(configId)
                ?: storage.getConfig(settings.optString("selected_config_id"))
                ?: run {
                    val all = storage.listConfigs()
                    if (all.length() > 0) all.getJSONObject(0) else null
                }
        } else null

        if (builtinMode.isBlank() && normalCfg == null) {
            status = "error"
            lastError = if (en) "No configs available" else "هیچ کانفیگی وجود ندارد"
            notifyState()
            stopSelf()
            return
        }

        status = "connecting"
        lastError = ""
        activeBuiltinMode = builtinMode
        activeConfigId = if (builtinMode.isNotBlank()) "builtin:$builtinMode" else normalCfg!!.optString("id")
        activeConfigName = when (builtinMode) {
            "masque1" -> "MASQUE 1"
            "masque2" -> "MASQUE 2"
            "gool" -> "Gool"
            else -> normalCfg!!.optString("name")
        }
        notifyState()

        try {
            val cfg = if (builtinMode.isNotBlank()) {
                startBuiltinHelper(builtinMode, en)
            } else {
                normalCfg!!
            }

            val (geoDir, hasGeo) = copyGeoAssetsIfNeeded()
            Seq.setContext(applicationContext)
            Libv2ray.initCoreEnv(geoDir.absolutePath, "")

            val builder = Builder()
                .setSession("HidiRay")
                .setMtu(1400)
                .addAddress("172.19.0.1", 30)
                .addRoute("0.0.0.0", 0)
                .addDnsServer("1.1.1.1")
                .addDnsServer("8.8.8.8")

            try {
                builder.addDisallowedApplication(packageName)
            } catch (_: Exception) {}

            val pfd = builder.establish() ?: throw IllegalStateException(
                if (en) "VPN permission denied by system" else "دسترسی VPN توسط سیستم تایید نشد"
            )
            tunInterface = pfd

            val bypassIran = settings.optBoolean("bypass_iran", true)
            val xrayJson = ConfigParser.buildXrayTunConfig(cfg, bypassIran, hasGeo)

            val callback = object : CoreCallbackHandler {
                override fun startup(): Long = 0L
                override fun shutdown(): Long = 0L
                override fun onEmitStatus(p0: Long, p1: String?): Long = 0L
            }

            val ctrl = Libv2ray.newCoreController(callback)
            try {
                ctrl.startLoop(xrayJson, pfd.fd)
            } catch (geoErr: Exception) {
                val fallbackJson = ConfigParser.buildXrayTunConfig(cfg, bypassIran, false)
                ctrl.startLoop(fallbackJson, pfd.fd)
            }

            coreController = ctrl
            activeCore = ctrl
            status = "connected"
            connectedAt = System.currentTimeMillis()
            totalUp = 0L
            totalDown = 0L
            upSpeed = 0L
            downSpeed = 0L
            startForegroundSafe((if (en) "Connected • " else "متصل • ") + activeConfigName, en)
            notifyState()
            startStatsLoop(ctrl)
        } catch (e: Exception) {
            stopTunnel(emit = false)
            status = "error"
            lastError = e.message ?: if (en) "Connection failed" else "خطا در برقراری اتصال"
            notifyState()
            stopSelf()
        }
    }

    private fun startStatsLoop(ctrl: CoreController) {
        statsJob?.cancel()
        statsJob = scope.launch {
            while (isActive && status == "connected") {
                delay(1500)
                try {
                    val raw = ctrl.queryAllOutboundTrafficStats()
                    var dUp = 0L
                    var dDown = 0L
                    if (!raw.isNullOrBlank()) {
                        for (entry in raw.split(";")) {
                            val parts = entry.split(",")
                            if (parts.size == 3) {
                                val v = parts[2].toLongOrNull() ?: 0L
                                if (parts[1] == "uplink") dUp += v
                                else if (parts[1] == "downlink") dDown += v
                            }
                        }
                    }
                    upSpeed = (dUp * 1000L) / 1500L
                    downSpeed = (dDown * 1000L) / 1500L
                    totalUp += dUp
                    totalDown += dDown
                    notifyState()
                } catch (_: Exception) {}
            }
        }
    }

    private fun stopTunnel(emit: Boolean = true) {
        statsJob?.cancel()
        statsJob = null
        helperDrainJob?.cancel()
        helperDrainJob = null
        activeCore = null
        try { coreController?.stopLoop() } catch (_: Exception) {}
        coreController = null
        try { helperProcess?.destroy() } catch (_: Exception) {}
        helperProcess = null
        try { tunInterface?.close() } catch (_: Exception) {}
        tunInterface = null
        status = "disconnected"
        activeBuiltinMode = ""
        connectedAt = 0L
        upSpeed = 0L
        downSpeed = 0L
        if (emit) notifyState()
    }

    private fun notifyState() {
        onStateListener?.invoke(snapshot())
    }

    private fun startForegroundSafe(subtitle: String, en: Boolean = false) {
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel(CHANNEL_ID, "HidiRay VPN", NotificationManager.IMPORTANCE_LOW)
            nm.createNotificationChannel(ch)
        }
        val openIntent = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val stopIntent = PendingIntent.getService(
            this, 1, Intent(this, HidiRayVpnService::class.java).setAction(ACTION_STOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val notif: Notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_vpn_shield)
            .setContentTitle("HidiRay")
            .setContentText(subtitle)
            .setOngoing(true)
            .setContentIntent(openIntent)
            .addAction(0, if (en) "Disconnect" else "قطع اتصال", stopIntent)
            .build()

        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(NOTIF_ID, notif)
        }
    }

    override fun onRevoke() {
        stopTunnel()
        stopSelf()
        super.onRevoke()
    }

    override fun onDestroy() {
        stopTunnel()
        scope.cancel()
        super.onDestroy()
    }
}
