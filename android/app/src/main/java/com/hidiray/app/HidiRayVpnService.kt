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

    private fun startTunnel(configId: String) {
        stopTunnel(emit = false)
        val storage = Storage(this)
        val settings = storage.getSettings()
        val en = settings.optString("language") == "en"
        val cfg = storage.getConfig(configId)
            ?: storage.getConfig(settings.optString("selected_config_id"))
            ?: run {
                val all = storage.listConfigs()
                if (all.length() > 0) all.getJSONObject(0) else null
            }

        if (cfg == null) {
            status = "error"
            lastError = if (en) "No configs available" else "هیچ کانفیگی وجود ندارد"
            notifyState()
            stopSelf()
            return
        }

        status = "connecting"
        lastError = ""
        activeConfigId = cfg.optString("id")
        activeConfigName = cfg.optString("name")
        notifyState()

        try {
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
                // Self-healing fallback without geoip/geosite tags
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
        activeCore = null
        try { coreController?.stopLoop() } catch (_: Exception) {}
        coreController = null
        try { tunInterface?.close() } catch (_: Exception) {}
        tunInterface = null
        status = "disconnected"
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
