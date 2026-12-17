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
import java.util.concurrent.atomic.AtomicBoolean
import java.util.zip.InflaterInputStream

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
        @Volatile var activePsiphonRegion: String = ""
        @Volatile var connectedAt: Long = 0L
        @Volatile var upSpeed: Long = 0L
        @Volatile var downSpeed: Long = 0L
        @Volatile var totalUp: Long = 0L
        @Volatile var totalDown: Long = 0L

        private val VALID_PSIPHON_REGIONS = setOf(
            "DE", "NL", "US", "GB", "CA", "FR", "SE", "CH", "ES", "SG", "JP",
            "PL", "IT", "AT", "FI", "NO", "BE", "DK", "IE", "CZ", "RO", "RS",
            "LT", "IN", "AU", "BR"
        )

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
                .put("active_psiphon_region", activePsiphonRegion)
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
    @Volatile private var connectingProc: Process? = null
    private var helperDrainJob: Job? = null
    private var statsJob: Job? = null
    private var tunnelJob: Job? = null
    private val cancelFlag = AtomicBoolean(false)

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
                tunnelJob?.cancel()
                cancelFlag.set(false)
                tunnelJob = scope.launch { startTunnel(cfgId) }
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

    private data class AetherStage(
        val args: List<String>,
        val readySubstr: String,
        val timeoutMs: Long
    )

    private fun destroyProcessTree(proc: Process?) {
        if (proc == null) return
        try {
            proc.destroy()
            val end = System.currentTimeMillis() + 450L
            while (System.currentTimeMillis() < end && isProcessRunning(proc)) {
                Thread.sleep(60)
            }
            if (isProcessRunning(proc)) {
                proc.destroyForcibly()
            }
        } catch (_: Exception) {
            try { proc.destroyForcibly() } catch (_: Exception) {}
        }
    }

    private fun ensurePsiphonServers(workDir: File): File? {
        val target = File(workDir, "psiphon-servers.txt")
        if (target.exists() && target.length() > 50_000L) {
            return target
        }
        return try {
            val raw = assets.open("psiphon/servers.dat").use { inp ->
                InflaterInputStream(inp).bufferedReader(Charsets.UTF_8).use { it.readText() }
            }
            val data = JSONObject(raw).optString("data", "")
            if (data.length > 50_000) {
                val part = File(workDir, "psiphon-servers.txt.part")
                part.writeText(data, Charsets.UTF_8)
                if (!part.renameTo(target)) {
                    target.writeText(data, Charsets.UTF_8)
                    part.delete()
                }
                target
            } else {
                null
            }
        } catch (_: Exception) {
            null
        }
    }

    private fun ensurePsiphonOverlay(workDir: File): File? {
        return try {
            val target = File(workDir, "psiphon-overlay.json")
            val payload = """{"DNSResolverAlternateServers":["1.1.1.1","1.0.0.1","8.8.8.8"]}"""
            if (!target.exists() || target.readText(Charsets.UTF_8).trim() != payload) {
                target.writeText(payload, Charsets.UTF_8)
            }
            target
        } catch (_: Exception) {
            null
        }
    }

    private fun startBuiltinHelper(mode: String, en: Boolean, psiphonRegion: String = ""): JSONObject {
        val workDir = File(filesDir, "builtin_aether").apply { if (!exists()) mkdirs() }
        val nativeDir = File(applicationInfo.nativeLibraryDir)
        val serversTxt = ensurePsiphonServers(workDir)
        val overlayJson = ensurePsiphonOverlay(workDir)
        val socksPort = pickFreePort(10860)
        val auxPort = pickFreePort(socksPort + 1)
        val bindMain = "127.0.0.1:$socksPort"
        val bindAux = "127.0.0.1:$auxPort"
        val region = psiphonRegion.trim().uppercase().let { if (it in VALID_PSIPHON_REGIONS) it else "" }

        fun buildProc(args: List<String>): ProcessBuilder {
            return ProcessBuilder(args).apply {
                directory(workDir)
                redirectErrorStream(true)
                environment()["HOME"] = workDir.absolutePath
                environment()["TMPDIR"] = cacheDir.absolutePath
                environment()["XDG_CONFIG_HOME"] = workDir.absolutePath
                environment()["SSL_CERT_DIR"] = "/apex/com.android.conscrypt/cacerts:/system/etc/security/cacerts"
            }
        }

        val label = when (mode) {
            "masque1" -> "MASQUE 1"
            "masque2" -> "MASQUE 2"
            "psiphon" -> if (region.isNotEmpty()) "Psiphon • $region" else "Psiphon"
            else -> "Gool"
        }

        val bin = File(nativeDir, "libaether.so")
        if (!bin.exists()) {
            throw IllegalStateException(if (en) "$label engine not bundled" else "موتور $label یافت نشد")
        }

        val base = listOf(
            bin.absolutePath,
            "--native-lib-dir", nativeDir.absolutePath,
            "--perf", "low",
            "--fragment",
            "--turbo",
            "--no-quick-reconnect",
            "-4"
        )
        val revBase = listOf(
            bin.absolutePath,
            "--native-lib-dir", nativeDir.absolutePath,
            "--perf", "low",
            "--turbo",
            "--no-quick-reconnect",
            "-4"
        )

        val stages = when (mode) {
            "masque1" -> {
                val cfg = File(workDir, "aether-masque1.toml").absolutePath
                listOf(
                    AetherStage(
                        base + listOf(
                            "--masque", "--h3", "--handshake-via", "DE", "--exit-loc", "DE",
                            "--opener", "auto", "--startup-secs", "18",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_m1_h3").absolutePath,
                            "--bind", bindMain
                        ),
                        "socks5 server listening on $bindMain",
                        24_000L
                    ),
                    AetherStage(
                        base + listOf(
                            "--masque", "--h2", "--startup-secs", "24",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_m1_in").absolutePath,
                            "--bind", bindAux,
                            "--psiphon", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                            "--psiphon-bind", bindMain
                        ),
                        "psiphon is ready",
                        34_000L
                    ),
                    AetherStage(
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "45",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_m1_rev").absolutePath,
                            "--bind", bindMain,
                            "--psiphon-reverse", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                            "--psiphon-bind", bindAux
                        ),
                        "socks5 server listening on $bindMain",
                        68_000L
                    ),
                    AetherStage(
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "45",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_m1_rev_cdn").absolutePath,
                            "--bind", bindMain,
                            "--psiphon-reverse", "--psiphon-mode", "cdn",
                            "--psiphon-bind", bindAux
                        ),
                        "socks5 server listening on $bindMain",
                        68_000L
                    )
                )
            }
            "masque2" -> {
                val cfg = File(workDir, "aether-masque2.toml").absolutePath
                listOf(
                    AetherStage(
                        base + listOf(
                            "--masque", "--h2", "--startup-secs", "22",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_m2_in").absolutePath,
                            "--bind", bindAux,
                            "--psiphon", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                            "--psiphon-bind", bindMain
                        ),
                        "psiphon is ready",
                        32_000L
                    ),
                    AetherStage(
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "45",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_m2_rev").absolutePath,
                            "--bind", bindMain,
                            "--psiphon-reverse", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                            "--psiphon-bind", bindAux
                        ),
                        "socks5 server listening on $bindMain",
                        68_000L
                    ),
                    AetherStage(
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "45",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_m2_rev_cdn").absolutePath,
                            "--bind", bindMain,
                            "--psiphon-reverse", "--psiphon-mode", "cdn",
                            "--psiphon-bind", bindAux
                        ),
                        "socks5 server listening on $bindMain",
                        68_000L
                    ),
                    AetherStage(
                        base + listOf(
                            "--masque", "--h2", "--noize", "gfw", "--startup-secs", "35",
                            "--masque-config", cfg,
                            "--bind", bindMain
                        ),
                        "socks5 server listening on $bindMain",
                        45_000L
                    )
                )
            }
            "psiphon" -> {
                val cfg = File(workDir, "aether-psiphon.toml").absolutePath
                val regArgs = if (region.isNotEmpty()) listOf("--psiphon-region", region) else emptyList()
                val cdnRegArgs = if (region in setOf("ES", "JP", "SE")) listOf("--psiphon-region", region) else emptyList()
                val dirSuffix = if (region.isNotEmpty()) region.lowercase() else "auto"
                val pBase = listOf(
                    bin.absolutePath,
                    "--native-lib-dir", nativeDir.absolutePath,
                    "--perf", "low",
                    "--psiphon-only"
                )
                listOf(
                    AetherStage(
                        pBase + listOf("--psiphon-mode", "auto") + regArgs + listOf(
                            "--psiphon-dir", File(workDir, "ps_only_$dirSuffix").absolutePath,
                            "--bind", bindMain
                        ),
                        "psiphon is ready",
                        45_000L
                    ),
                    AetherStage(
                        pBase + listOf("--psiphon-mode", "cdn") + cdnRegArgs + listOf(
                            "--psiphon-dir", File(workDir, "ps_only_cdn").absolutePath,
                            "--bind", bindMain
                        ),
                        "psiphon is ready",
                        45_000L
                    ),
                    AetherStage(
                        base + listOf(
                            "--masque", "--h2", "--startup-secs", "35",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_h2_$dirSuffix").absolutePath,
                            "--bind", bindAux,
                            "--psiphon", "--psiphon-mode", "auto"
                        ) + regArgs + listOf("--psiphon-bind", bindMain),
                        "psiphon is ready",
                        60_000L
                    )
                )
            }
            else -> {
                val cfg = File(workDir, "aether-gool.toml").absolutePath
                listOf(
                    AetherStage(
                        base + listOf(
                            "--gool", "--h3", "--opener", "auto", "--startup-secs", "16",
                            "--masque-config", cfg,
                            "--bind", bindMain
                        ),
                        "socks5 server listening on $bindMain",
                        22_000L
                    ),
                    AetherStage(
                        base + listOf(
                            "--gool", "--h2", "--startup-secs", "24",
                            "--masque-config", cfg,
                            "--bind", bindMain
                        ),
                        "socks5 server listening on $bindMain",
                        32_000L
                    ),
                    AetherStage(
                        revBase + listOf(
                            "--gool", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "48",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_gool_rev").absolutePath,
                            "--bind", bindMain,
                            "--psiphon-reverse", "--psiphon-mode", "auto",
                            "--psiphon-bind", bindAux
                        ),
                        "socks5 server listening on $bindMain",
                        75_000L
                    ),
                    AetherStage(
                        revBase + listOf(
                            "--gool", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "48",
                            "--masque-config", cfg,
                            "--psiphon-dir", File(workDir, "ps_gool_rev_cdn").absolutePath,
                            "--bind", bindMain,
                            "--psiphon-reverse", "--psiphon-mode", "cdn",
                            "--psiphon-bind", bindAux
                        ),
                        "socks5 server listening on $bindMain",
                        75_000L
                    ),
                    AetherStage(
                        base + listOf(
                            "--mim", "--h2", "--startup-secs", "30",
                            "--masque-config", cfg,
                            "--bind", bindMain
                        ),
                        "socks5 server listening on $bindMain",
                        40_000L
                    )
                )
            }
        }

        var connectedProc: Process? = null
        var connectedDrain: Job? = null

        for (st in stages) {
            if (cancelFlag.get()) {
                throw IllegalStateException(if (en) "Connection cancelled" else "اتصال لغو شد")
            }
            val usesPsiphon = st.args.any {
                it == "--psiphon" || it == "--psiphon-reverse" || it == "--psiphon-only" || it == "--handshake-via"
            }
            val fullArgs = buildList {
                addAll(st.args)
                if (usesPsiphon && serversTxt != null && serversTxt.exists()) {
                    add("--psiphon-server-entries")
                    add(serversTxt.absolutePath)
                }
                if (usesPsiphon && overlayJson != null && overlayJson.exists()) {
                    add("--psiphon-config")
                    add(overlayJson.absolutePath)
                }
            }
            val proc = buildProc(fullArgs).start()
            connectingProc = proc
            val readyFlag = AtomicBoolean(false)
            val needle = st.readySubstr.lowercase()
            val drainJob = scope.launch {
                try {
                    proc.inputStream.bufferedReader().useLines { lines ->
                        lines.forEach { ln ->
                            if (ln.lowercase().contains(needle)) {
                                readyFlag.set(true)
                            }
                        }
                    }
                } catch (_: Exception) {}
            }

            val deadline = System.currentTimeMillis() + st.timeoutMs
            var ok = false
            while (System.currentTimeMillis() < deadline) {
                if (cancelFlag.get()) break
                if (!isProcessRunning(proc)) break
                if (readyFlag.get()) {
                    try {
                        Socket().use { s -> s.connect(InetSocketAddress("127.0.0.1", socksPort), 250) }
                        ok = true
                        break
                    } catch (_: Exception) {}
                }
                Thread.sleep(180)
            }

            if (ok && !cancelFlag.get()) {
                connectedProc = proc
                connectedDrain = drainJob
                connectingProc = null
                break
            } else {
                connectingProc = null
                drainJob.cancel()
                destroyProcessTree(proc)
                if (cancelFlag.get()) {
                    throw IllegalStateException(if (en) "Connection cancelled" else "اتصال لغو شد")
                }
                Thread.sleep(200)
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
        stopTunnel(emit = false, cancelJob = false)
        cancelFlag.set(false)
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

        val psRegion = settings.optString("psiphon_region", "").trim().uppercase().let {
            if (it in VALID_PSIPHON_REGIONS) it else ""
        }
        status = "connecting"
        lastError = ""
        activeBuiltinMode = builtinMode
        activePsiphonRegion = if (builtinMode == "psiphon") psRegion else ""
        activeConfigId = if (builtinMode.isNotBlank()) "builtin:$builtinMode" else normalCfg!!.optString("id")
        activeConfigName = when (builtinMode) {
            "masque1" -> "MASQUE 1"
            "masque2" -> "MASQUE 2"
            "psiphon" -> if (psRegion.isNotEmpty()) "Psiphon • $psRegion" else "Psiphon"
            "gool" -> "Gool"
            else -> normalCfg!!.optString("name")
        }
        notifyState()

        try {
            val cfg = if (builtinMode.isNotBlank()) {
                startBuiltinHelper(builtinMode, en, psRegion)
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
            val wasCancelled = cancelFlag.get()
            stopTunnel(emit = false, cancelJob = false)
            if (wasCancelled) {
                status = "disconnected"
                lastError = ""
            } else {
                status = "error"
                lastError = e.message ?: if (en) "Connection failed" else "خطا در برقراری اتصال"
            }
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

    private fun stopTunnel(emit: Boolean = true, cancelJob: Boolean = true) {
        cancelFlag.set(true)
        if (cancelJob) {
            tunnelJob?.cancel()
            tunnelJob = null
        }
        statsJob?.cancel()
        statsJob = null
        helperDrainJob?.cancel()
        helperDrainJob = null
        activeCore = null
        try { coreController?.stopLoop() } catch (_: Exception) {}
        coreController = null
        destroyProcessTree(connectingProc)
        connectingProc = null
        destroyProcessTree(helperProcess)
        helperProcess = null
        try { tunInterface?.close() } catch (_: Exception) {}
        tunInterface = null
        status = "disconnected"
        activeBuiltinMode = ""
        activePsiphonRegion = ""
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
