package com.hidiray.app

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

class Storage(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("hidiray_store_v2", Context.MODE_PRIVATE)
    private val lock = Any()

    fun getSettings(): JSONObject = synchronized(lock) {
        val raw = prefs.getString("settings", null)
        val obj = try { if (raw != null) JSONObject(raw) else JSONObject() } catch (_: Exception) { JSONObject() }
        if (!obj.has("theme")) obj.put("theme", "midnight")
        if (!obj.has("language")) obj.put("language", "fa")
        if (!obj.has("bypass_iran")) obj.put("bypass_iran", true)
        if (!obj.has("lite_mode")) obj.put("lite_mode", false)
        if (!obj.has("selected_config_id")) obj.put("selected_config_id", "")
        if (!obj.has("selected_builtin_mode")) obj.put("selected_builtin_mode", "")
        if (!obj.has("psiphon_region")) obj.put("psiphon_region", "")
        obj
    }

    fun updateSettings(patch: JSONObject): JSONObject = synchronized(lock) {
        val cur = getSettings()
        val keys = patch.keys()
        while (keys.hasNext()) {
            val k = keys.next()
            cur.put(k, patch.get(k))
        }
        prefs.edit().putString("settings", cur.toString()).apply()
        cur
    }

    fun listConfigs(): JSONArray = synchronized(lock) {
        val raw = prefs.getString("configs", "[]") ?: "[]"
        try { JSONArray(raw) } catch (_: Exception) { JSONArray() }
    }

    fun saveConfigs(arr: JSONArray) = synchronized(lock) {
        prefs.edit().putString("configs", arr.toString()).apply()
    }

    fun getConfig(id: String): JSONObject? = synchronized(lock) {
        val arr = listConfigs()
        for (i in 0 until arr.length()) {
            val c = arr.getJSONObject(i)
            if (c.optString("id") == id) return@synchronized c
        }
        null
    }

    fun addConfigs(newItems: List<JSONObject>, subId: String = "", groupId: String = ""): List<JSONObject> = synchronized(lock) {
        val arr = listConfigs()
        val added = mutableListOf<JSONObject>()
        var seq = System.currentTimeMillis()
        for (item in newItems) {
            val copy = JSONObject(item.toString())
            if (copy.optString("id").isEmpty()) copy.put("id", "c_${seq++}")
            copy.put("sub_id", subId)
            copy.put("group_id", if (subId.isEmpty()) groupId else "")
            if (!copy.has("tcp_ping")) copy.put("tcp_ping", 0)
            arr.put(copy)
            added.add(copy)
        }
        saveConfigs(arr)
        val st = getSettings()
        if (st.optString("selected_config_id").isEmpty() && added.isNotEmpty()) {
            updateSettings(JSONObject().put("selected_config_id", added[0].optString("id")))
        }
        added
    }

    fun replaceSubConfigs(subId: String, fresh: List<JSONObject>): List<JSONObject> = synchronized(lock) {
        val cur = listConfigs()
        val kept = JSONArray()
        for (i in 0 until cur.length()) {
            val c = cur.getJSONObject(i)
            if (c.optString("sub_id") != subId) kept.put(c)
        }
        saveConfigs(kept)
        addConfigs(fresh, subId = subId, groupId = "")
    }

    fun updatePing(configId: String, pingMs: Int) = synchronized(lock) {
        val arr = listConfigs()
        var changed = false
        for (i in 0 until arr.length()) {
            val c = arr.getJSONObject(i)
            if (c.optString("id") == configId) {
                c.put("tcp_ping", pingMs)
                changed = true
                break
            }
        }
        if (changed) saveConfigs(arr)
    }

    fun sortConfigsByPing() = synchronized(lock) {
        val arr = listConfigs()
        if (arr.length() <= 1) return@synchronized
        val items = mutableListOf<JSONObject>()
        for (i in 0 until arr.length()) items.add(arr.getJSONObject(i))
        items.sortBy { c ->
            val p = c.optInt("tcp_ping", 0)
            when {
                p > 0 -> p
                p == 0 -> 500_000
                else -> 999_999
            }
        }
        val sorted = JSONArray()
        for (c in items) sorted.put(c)
        saveConfigs(sorted)
    }

    fun deleteConfig(configId: String) = synchronized(lock) {
        val cur = listConfigs()
        val next = JSONArray()
        for (i in 0 until cur.length()) {
            val c = cur.getJSONObject(i)
            if (c.optString("id") != configId) next.put(c)
        }
        saveConfigs(next)
    }

    fun listSubs(): JSONArray = synchronized(lock) {
        val raw = prefs.getString("subs", "[]") ?: "[]"
        try { JSONArray(raw) } catch (_: Exception) { JSONArray() }
    }

    fun saveSubs(arr: JSONArray) = synchronized(lock) {
        prefs.edit().putString("subs", arr.toString()).apply()
    }

    fun addSub(sub: JSONObject): JSONObject = synchronized(lock) {
        val arr = listSubs()
        val copy = JSONObject(sub.toString())
        if (copy.optString("id").isEmpty()) copy.put("id", "s_${System.currentTimeMillis()}")
        arr.put(copy)
        saveSubs(arr)
        copy
    }

    fun updateSub(subId: String, patch: JSONObject): JSONObject? = synchronized(lock) {
        val arr = listSubs()
        for (i in 0 until arr.length()) {
            val s = arr.getJSONObject(i)
            if (s.optString("id") == subId) {
                val keys = patch.keys()
                while (keys.hasNext()) {
                    val k = keys.next()
                    s.put(k, patch.get(k))
                }
                saveSubs(arr)
                return@synchronized s
            }
        }
        null
    }

    fun deleteSub(subId: String) = synchronized(lock) {
        val subs = listSubs()
        val nextSubs = JSONArray()
        for (i in 0 until subs.length()) {
            val s = subs.getJSONObject(i)
            if (s.optString("id") != subId) nextSubs.put(s)
        }
        saveSubs(nextSubs)
        val cfgs = listConfigs()
        val nextCfgs = JSONArray()
        for (i in 0 until cfgs.length()) {
            val c = cfgs.getJSONObject(i)
            if (c.optString("sub_id") != subId) nextCfgs.put(c)
        }
        saveConfigs(nextCfgs)
    }

    fun listGroups(): JSONArray = synchronized(lock) {
        val raw = prefs.getString("groups", "[]") ?: "[]"
        try { JSONArray(raw) } catch (_: Exception) { JSONArray() }
    }

    fun saveGroups(arr: JSONArray) = synchronized(lock) {
        prefs.edit().putString("groups", arr.toString()).apply()
    }

    fun createGroup(name: String, icon: String): JSONObject = synchronized(lock) {
        val arr = listGroups()
        val g = JSONObject()
            .put("id", "g_${System.currentTimeMillis()}")
            .put("name", name.trim().ifEmpty { "گروه جدید" })
            .put("icon", icon.trim().ifEmpty { "📁" })
        arr.put(g)
        saveGroups(arr)
        g
    }

    fun deleteGroup(groupId: String) = synchronized(lock) {
        val grps = listGroups()
        val nextG = JSONArray()
        for (i in 0 until grps.length()) {
            val g = grps.getJSONObject(i)
            if (g.optString("id") != groupId) nextG.put(g)
        }
        saveGroups(nextG)
        val cfgs = listConfigs()
        val nextC = JSONArray()
        for (i in 0 until cfgs.length()) {
            val c = cfgs.getJSONObject(i)
            if (c.optString("group_id") != groupId) nextC.put(c)
        }
        saveConfigs(nextC)
    }
}
