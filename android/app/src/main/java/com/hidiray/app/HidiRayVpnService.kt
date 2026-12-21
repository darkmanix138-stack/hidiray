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
import java.util.concurrent.CopyOnWriteArrayList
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
            val urls = listOf(
                "https://cp.cloudflare.com/generate_204",
                "https://www.gstatic.com/generate_204",
                "http://connectivitycheck.gstatic.com/generate_204"
            )
            for (u in urls) {
                try {
                    val ms = core.measureDelay(u)
                    if (ms > 0L) return ms
                } catch (_: Exception) {}
            }
            return -1L
        }
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var tunInterface: ParcelFileDescriptor? = null
    private var coreController: CoreController? = null
    private var helperProcess: Process? = null
    private val connectingProcs = CopyOnWriteArrayList<Process>()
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

    private fun pickFreePorts(preferred: Int = 10860, count: Int = 6): List<Int> {
        val chosen = mutableListOf<Int>()
        val used = mutableSetOf<Int>()
        for (p in preferred..(preferred + 120)) {
            if (chosen.size >= count) break
            if (p in used) continue
            try {
                ServerSocket(p).use {
                    chosen.add(p)
                    used.add(p)
                }
            } catch (_: Exception) {}
        }
        while (chosen.size < count) {
            val fallback = try {
                ServerSocket(0).use { it.localPort }
            } catch (_: Exception) {
                preferred + chosen.size + 1
            }
            if (fallback !in used) {
                chosen.add(fallback)
                used.add(fallback)
            } else {
                var f = preferred + chosen.size + 1
                while (f in used) f++
                chosen.add(f)
                used.add(f)
            }
        }
        return chosen
    }

    private fun isProcessRunning(p: Process): Boolean {
        return try {
            p.exitValue()
            false
        } catch (_: IllegalThreadStateException) {
            true
        }
    }

    private data class AetherRacer(
        val id: String,
        val delayMs: Long,
        val argsFn: (String, String) -> List<String>,
        val readyFn: (String) -> String,
        val cfgFile: File? = null
    )

    private class ActiveSlot(
        val racer: AetherRacer,
        val port: Int,
        val auxPort: Int,
        var started: Boolean = false,
        var proc: Process? = null,
        var drainJob: Job? = null,
        val readyFlag: AtomicBoolean = AtomicBoolean(false)
    )

    private fun loadLastWinner(workDir: File, key: String): String {
        return try {
            val f = File(workDir, "last_winner_$key.json")
            if (f.exists()) JSONObject(f.readText(Charsets.UTF_8)).optString("id", "") else ""
        } catch (_: Exception) {
            ""
        }
    }

    private fun saveLastWinner(workDir: File, key: String, id: String) {
        try {
            val f = File(workDir, "last_winner_$key.json")
            f.writeText(JSONObject().put("id", id).put("ts", System.currentTimeMillis()).toString(), Charsets.UTF_8)
        } catch (_: Exception) {}
    }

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
            val payload = """{"DNSResolverAlternateServers":["1.1.1.1","1.0.0.1","8.8.8.8","9.9.9.9"]}"""
            if (!target.exists() || target.readText(Charsets.UTF_8).trim() != payload) {
                target.writeText(payload, Charsets.UTF_8)
            }
            target
        } catch (_: Exception) {
            null
        }
    }

    private fun seedSharedIdentity(workDir: File, target: File, kind: String) {
        try {
            if (target.exists() && target.length() > 200L) return
            val shared = File(workDir, "aether-$kind-shared.toml")
            val candidates = mutableListOf(shared)
            workDir.listFiles()?.forEach { f ->
                val n = f.name
                if (f != target && !n.endsWith("-lastconn.toml") && !n.endsWith("-gool.toml") && !n.endsWith("-secondary.toml")) {
                    if ((kind == "masque" && n.startsWith("aether-m") && n.endsWith(".toml")) ||
                        (kind == "gool" && n.startsWith("aether-gool") && n.endsWith(".toml"))
                    ) {
                        candidates.add(f)
                    }
                }
            }
            for (cand in candidates) {
                if (cand.exists() && cand.length() > 200L) {
                    cand.copyTo(target, overwrite = true)
                    if (kind == "gool") {
                        val donorInner = File(workDir, cand.nameWithoutExtension + "-gool.toml")
                        val tgtInner = File(workDir, target.nameWithoutExtension + "-gool.toml")
                        if (donorInner.exists() && donorInner.length() > 150L && !tgtInner.exists()) {
                            donorInner.copyTo(tgtInner, overwrite = true)
                        }
                    }
                    return
                }
            }
        } catch (_: Exception) {}
    }

    private fun saveSharedIdentity(workDir: File, winnerCfg: File?, kind: String) {
        try {
            if (winnerCfg == null || !winnerCfg.exists() || winnerCfg.length() <= 200L) return
            val shared = File(workDir, "aether-$kind-shared.toml")
            winnerCfg.copyTo(shared, overwrite = true)
            if (kind == "gool") {
                val winInner = File(workDir, winnerCfg.nameWithoutExtension + "-gool.toml")
                if (winInner.exists() && winInner.length() > 150L) {
                    winInner.copyTo(File(workDir, shared.nameWithoutExtension + "-gool.toml"), overwrite = true)
                }
            }
        } catch (_: Exception) {}
    }

    private fun startBuiltinHelper(mode: String, en: Boolean, psiphonRegion: String = ""): JSONObject {
        val workDir = File(filesDir, "builtin_aether").apply { if (!exists()) mkdirs() }
        val nativeDir = File(applicationInfo.nativeLibraryDir)
        val serversTxt = ensurePsiphonServers(workDir)
        val overlayJson = ensurePsiphonOverlay(workDir)
        val region = psiphonRegion.trim().uppercase().let { if (it in VALID_PSIPHON_REGIONS) it else "" }
        val cacheKey = if (mode == "psiphon" && region.isNotEmpty()) "${mode}_${region.lowercase()}" else mode
        val lastWinner = loadLastWinner(workDir, cacheKey)

        fun buildProc(args: List<String>): ProcessBuilder {
            return ProcessBuilder(args).apply {
                directory(workDir)
                redirectErrorStream(true)
                environment()["HOME"] = workDir.absolutePath
                environment()["TMPDIR"] = cacheDir.absolutePath
                environment()["XDG_CONFIG_HOME"] = workDir.absolutePath
                environment()["SSL_CERT_DIR"] = "/apex/com.android.conscrypt/cacerts:/system/etc/security/cacerts"
                environment()["AETHER_MASQUE_H2_KEEPALIVE_SECS"] = "10"
                environment()["AETHER_MASQUE_H2_KEEPALIVE_TIMEOUT_SECS"] = "25"
                environment()["AETHER_MASQUE_RECONNECT_SECS"] = "1"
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

        val directBase = listOf(
            bin.absolutePath,
            "--native-lib-dir", nativeDir.absolutePath,
            "--perf", "low",
            "--fragment",
            "--turbo",
            "-4"
        )
        val revBase = listOf(
            bin.absolutePath,
            "--native-lib-dir", nativeDir.absolutePath,
            "--perf", "low",
            "--turbo",
            "-4"
        )
        val readySocks: (String) -> String = { bm -> "socks5 server listening on $bm" }
        val readyPs: (String) -> String = { _ -> "psiphon is ready" }
        fun prepCfg(name: String, kind: String): File {
            val f = File(workDir, name)
            seedSharedIdentity(workDir, f, kind)
            return f
        }

        val idKind = if (mode == "gool") "gool" else "masque"
        // Strictly <= 1 Psiphon process per wave so home ADSL modems and mobile NAT never flood!
        val waves = mutableListOf<Pair<List<AetherRacer>, Long>>()

        when (mode) {
            "masque1" -> {
                val cRevDe = prepCfg("aether-m1-rev-de.toml", "masque")
                val cRevAny = prepCfg("aether-m1-rev-any.toml", "masque")
                val cH2 = prepCfg("aether-m1-h2.toml", "masque")
                val cRevCdn = prepCfg("aether-m1-rev-cdn.toml", "masque")
                waves.add(listOf(
                    AetherRacer("m1_rev_de", 0L, { bm, ba ->
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "65",
                            "--masque-config", cRevDe.absolutePath,
                            "--psiphon-dir", File(workDir, "ps_m1_rev_de").absolutePath,
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                            "--psiphon-bind", ba
                        )
                    }, readySocks, cRevDe)
                ) to 68_000L)
                waves.add(listOf(
                    AetherRacer("m1_rev_any", 0L, { bm, ba ->
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "70",
                            "--masque-config", cRevAny.absolutePath,
                            "--psiphon-dir", File(workDir, "ps_m1_rev_any").absolutePath,
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto",
                            "--psiphon-bind", ba
                        )
                    }, readySocks, cRevAny),
                    AetherRacer("m1_h2_direct", 0L, { bm, _ ->
                        directBase + listOf(
                            "--masque", "--h2", "--noize", "gfw", "--api-address", "104.18.0.6", "--exit-loc", "!IR", "--startup-secs", "45",
                            "--masque-config", cH2.absolutePath,
                            "--bind", bm
                        )
                    }, readySocks, cH2)
                ) to 78_000L)
                waves.add(listOf(
                    AetherRacer("m1_rev_cdn", 0L, { bm, ba ->
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "75",
                            "--masque-config", cRevCdn.absolutePath,
                            "--psiphon-dir", File(workDir, "ps_m1_rev_cdn").absolutePath,
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "cdn",
                            "--psiphon-bind", ba
                        )
                    }, readySocks, cRevCdn),
                    AetherRacer("m1_wg_gfw", 0L, { bm, _ ->
                        revBase + listOf(
                            "--wg", "--noize", "gfw",
                            "--wg-config", File(workDir, "aether-m1-wg.toml").absolutePath,
                            "--bind", bm
                        )
                    }, readySocks)
                ) to 82_000L)
            }
            "masque2" -> {
                val cRevDe = prepCfg("aether-m2-rev-de.toml", "masque")
                val cRevAny = prepCfg("aether-m2-rev-any.toml", "masque")
                val cH2 = prepCfg("aether-m2-h2.toml", "masque")
                val cRevCdn = prepCfg("aether-m2-rev-cdn.toml", "masque")
                waves.add(listOf(
                    AetherRacer("m2_rev_de", 0L, { bm, ba ->
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "65",
                            "--masque-config", cRevDe.absolutePath,
                            "--psiphon-dir", File(workDir, "ps_m2_rev_de").absolutePath,
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                            "--psiphon-bind", ba
                        )
                    }, readySocks, cRevDe)
                ) to 68_000L)
                waves.add(listOf(
                    AetherRacer("m2_rev_cdn", 0L, { bm, ba ->
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "75",
                            "--masque-config", cRevCdn.absolutePath,
                            "--psiphon-dir", File(workDir, "ps_m2_rev_cdn").absolutePath,
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "cdn",
                            "--psiphon-bind", ba
                        )
                    }, readySocks, cRevCdn),
                    AetherRacer("m2_h2_direct", 0L, { bm, _ ->
                        directBase + listOf(
                            "--masque", "--h2", "--noize", "gfw", "--quick-reconnect",
                            "--api-address", "104.18.0.6", "--exit-loc", "!IR", "--startup-secs", "42",
                            "--masque-config", cH2.absolutePath,
                            "--bind", bm
                        )
                    }, readySocks, cH2)
                ) to 82_000L)
                waves.add(listOf(
                    AetherRacer("m2_rev_any", 0L, { bm, ba ->
                        revBase + listOf(
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "70",
                            "--masque-config", cRevAny.absolutePath,
                            "--psiphon-dir", File(workDir, "ps_m2_rev_any").absolutePath,
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto",
                            "--psiphon-bind", ba
                        )
                    }, readySocks, cRevAny),
                    AetherRacer("m2_wg_gfw", 0L, { bm, _ ->
                        revBase + listOf(
                            "--wg", "--noize", "gfw",
                            "--wg-config", File(workDir, "aether-m2-wg.toml").absolutePath,
                            "--bind", bm
                        )
                    }, readySocks)
                ) to 78_000L)
            }
            "psiphon" -> {
                val regArgs = if (region.isNotEmpty()) listOf("--psiphon-region", region) else emptyList()
                val cdnRegArgs = if (region in setOf("ES", "JP", "SE")) listOf("--psiphon-region", region) else emptyList()
                val dirSuffix = if (region.isNotEmpty()) region.lowercase() else "auto"
                val pBase = listOf(
                    bin.absolutePath,
                    "--native-lib-dir", nativeDir.absolutePath,
                    "--perf", "low",
                    "--psiphon-only"
                )
                waves.add(listOf(
                    AetherRacer("ps_auto", 0L, { bm, _ ->
                        pBase + listOf("--psiphon-mode", "auto") + regArgs + listOf(
                            "--psiphon-dir", File(workDir, "ps_only_$dirSuffix").absolutePath,
                            "--bind", bm
                        )
                    }, readyPs)
                ) to 42_000L)
                waves.add(listOf(
                    AetherRacer("ps_cdn", 0L, { bm, _ ->
                        pBase + listOf("--psiphon-mode", "cdn") + cdnRegArgs + listOf(
                            "--psiphon-dir", File(workDir, "ps_only_cdn").absolutePath,
                            "--bind", bm
                        )
                    }, readyPs)
                ) to 48_000L)
                if (region.isNotEmpty()) {
                    waves.add(listOf(
                        AetherRacer("ps_any_auto", 0L, { bm, _ ->
                            pBase + listOf(
                                "--psiphon-mode", "auto",
                                "--psiphon-dir", File(workDir, "ps_only_auto").absolutePath,
                                "--bind", bm
                            )
                        }, readyPs)
                    ) to 42_000L)
                }
                waves.add(listOf(
                    AetherRacer("ps_wg", 0L, { bm, ba ->
                        revBase + listOf(
                            "--wg", "--noize", "gfw",
                            "--wg-config", File(workDir, "aether-ps-wg.toml").absolutePath,
                            "--psiphon-dir", File(workDir, "ps_wg_$dirSuffix").absolutePath,
                            "--bind", ba,
                            "--psiphon", "--psiphon-mode", "auto"
                        ) + regArgs + listOf("--psiphon-bind", bm)
                    }, readyPs)
                ) to 55_000L)
            }
            else -> {
                val cRev = prepCfg("aether-gool-rev.toml", "gool")
                val cH3 = prepCfg("aether-gool-h3.toml", "gool")
                val cCdn = prepCfg("aether-gool-cdn.toml", "gool")
                val cH2 = prepCfg("aether-gool-h2.toml", "gool")
                val cMim = prepCfg("aether-gool-mim.toml", "masque")
                waves.add(listOf(
                    AetherRacer("g_rev_auto", 0L, { bm, ba ->
                        revBase + listOf(
                            "--gool", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "85",
                            "--masque-config", cRev.absolutePath,
                            "--psiphon-dir", File(workDir, "ps_gool_rev").absolutePath,
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto",
                            "--psiphon-bind", ba
                        )
                    }, readySocks, cRev),
                    AetherRacer("g_h3_direct", 0L, { bm, _ ->
                        directBase + listOf(
                            "--gool", "--h3", "--opener", "auto", "--quick-reconnect",
                            "--api-address", "104.18.0.6", "--startup-secs", "35",
                            "--masque-config", cH3.absolutePath,
                            "--bind", bm
                        )
                    }, readySocks, cH3)
                ) to 95_000L)
                waves.add(listOf(
                    AetherRacer("g_rev_cdn", 0L, { bm, ba ->
                        revBase + listOf(
                            "--gool", "--h2", "--peer", "162.159.198.2:443", "--startup-secs", "85",
                            "--masque-config", cCdn.absolutePath,
                            "--psiphon-dir", File(workDir, "ps_gool_cdn").absolutePath,
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "cdn",
                            "--psiphon-bind", ba
                        )
                    }, readySocks, cCdn),
                    AetherRacer("g_h2_direct", 0L, { bm, _ ->
                        directBase + listOf(
                            "--gool", "--h2", "--quick-reconnect", "--api-address", "104.18.0.6", "--startup-secs", "45",
                            "--masque-config", cH2.absolutePath,
                            "--bind", bm
                        )
                    }, readySocks, cH2)
                ) to 95_000L)
                waves.add(listOf(
                    AetherRacer("g_wg_gfw", 0L, { bm, _ ->
                        revBase + listOf(
                            "--wg", "--noize", "gfw",
                            "--wg-config", File(workDir, "aether-gool-wg.toml").absolutePath,
                            "--bind", bm
                        )
                    }, readySocks),
                    AetherRacer("g_mim_h2", 0L, { bm, _ ->
                        directBase + listOf(
                            "--mim", "--h2", "--api-address", "104.18.0.6", "--startup-secs", "45",
                            "--masque-config", cMim.absolutePath,
                            "--bind", bm
                        )
                    }, readySocks, cMim)
                ) to 55_000L)
            }
        }

        val allowPromote = lastWinner.isNotEmpty() &&
            modeKey !in setOf("masque1", "masque2") &&
            !(modeKey == "psiphon" && region.isNotEmpty() && lastWinner in setOf("ps_any_auto", "ps_cdn"))
        if (allowPromote) {
            val winWaveIdx = waves.indexOfFirst { (rs, _) -> rs.any { it.id == lastWinner } }
            if (winWaveIdx > 0) {
                val chosen = waves.removeAt(winWaveIdx)
                waves.add(0, chosen)
            }
        }

        fun raceWave(racers: List<AetherRacer>, waveTimeoutMs: Long): Triple<Process, Job?, Int>? {
            if (racers.isEmpty()) return null
            val ports = pickFreePorts(10860, racers.size * 2)
            val slots = racers.mapIndexed { i, r -> ActiveSlot(r, ports[i * 2], ports[i * 2 + 1]) }
            val t0 = System.currentTimeMillis()
            val deadline = t0 + waveTimeoutMs

            fun cleanupAll(except: ActiveSlot? = null) {
                for (s in slots) {
                    if (s === except) continue
                    s.drainJob?.cancel()
                    s.proc?.let { p ->
                        connectingProcs.remove(p)
                        scope.launch { destroyProcessTree(p) }
                    }
                }
            }

            while (System.currentTimeMillis() < deadline) {
                if (cancelFlag.get()) {
                    cleanupAll()
                    throw IllegalStateException(if (en) "Connection cancelled" else "اتصال لغو شد")
                }
                val elapsed = System.currentTimeMillis() - t0
                for (s in slots) {
                    if (!s.started && elapsed >= s.racer.delayMs) {
                        s.started = true
                        val bm = "127.0.0.1:${s.port}"
                        val ba = "127.0.0.1:${s.auxPort}"
                        val rawArgs = s.racer.argsFn(bm, ba)
                        val usesPs = rawArgs.any {
                            it == "--psiphon" || it == "--psiphon-reverse" || it == "--psiphon-only" || it == "--handshake-via"
                        }
                        val fullArgs = buildList {
                            addAll(rawArgs)
                            if (usesPs && serversTxt != null && serversTxt.exists()) {
                                add("--psiphon-server-entries")
                                add(serversTxt.absolutePath)
                            }
                            if (usesPs && overlayJson != null && overlayJson.exists()) {
                                add("--psiphon-config")
                                add(overlayJson.absolutePath)
                            }
                        }
                        try {
                            val p = buildProc(fullArgs).start()
                            s.proc = p
                            connectingProcs.add(p)
                            val needle = s.racer.readyFn(bm).lowercase()
                            s.drainJob = scope.launch {
                                try {
                                    p.inputStream.bufferedReader().useLines { lines ->
                                        lines.forEach { ln ->
                                            if (ln.lowercase().contains(needle)) {
                                                s.readyFlag.set(true)
                                            }
                                        }
                                    }
                                } catch (_: Exception) {}
                            }
                        } catch (_: Exception) {}
                    }
                }

                for (s in slots) {
                    val p = s.proc ?: continue
                    if (isProcessRunning(p) && s.readyFlag.get()) {
                        try {
                            Socket().use { sock -> sock.connect(InetSocketAddress("127.0.0.1", s.port), 250) }
                            connectingProcs.remove(p)
                            cleanupAll(except = s)
                            saveLastWinner(workDir, cacheKey, s.racer.id)
                            if (mode != "psiphon") {
                                saveSharedIdentity(workDir, s.racer.cfgFile, idKind)
                            }
                            return Triple(p, s.drainJob, s.port)
                        } catch (_: Exception) {}
                    }
                }

                if (slots.all { it.started } && slots.all { it.proc == null || !isProcessRunning(it.proc!!) }) {
                    cleanupAll()
                    return null
                }
                Thread.sleep(160)
            }

            cleanupAll()
            return null
        }

        var win: Triple<Process, Job?, Int>? = null
        for ((wRacers, wTimeout) in waves) {
            if (cancelFlag.get()) break
            win = raceWave(wRacers, wTimeout)
            if (win != null) break
        }
        if (win == null || cancelFlag.get()) {
            if (cancelFlag.get()) {
                throw IllegalStateException(if (en) "Connection cancelled" else "اتصال لغو شد")
            }
            throw IllegalStateException(
                if (en) "$label could not connect on this network" else "اتصال $label روی این اینترنت برقرار نشد"
            )
        }

        val (connectedProc, connectedDrain, winPort) = win
        helperProcess = connectedProc
        helperDrainJob = connectedDrain

        return JSONObject()
            .put("id", "builtin:$mode")
            .put("name", label)
            .put("protocol", "socks")
            .put("address", "127.0.0.1")
            .put("port", winPort)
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
                .setMtu(if (builtinMode.isNotBlank()) 1280 else 1400)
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
        val activeRacers = connectingProcs.toList()
        connectingProcs.clear()
        for (p in activeRacers) {
            destroyProcessTree(p)
        }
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
