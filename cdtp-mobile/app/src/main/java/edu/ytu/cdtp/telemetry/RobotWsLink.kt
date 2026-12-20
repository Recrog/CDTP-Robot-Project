package edu.ytu.cdtp.telemetry

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.wifi.WifiManager
import android.os.Build
import android.os.SystemClock
import android.util.Log
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.longOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import java.util.concurrent.TimeUnit

/**
 * Denge robotunun ESP32 HTTP/WebSocket API'si (docs/api.md, v1).
 *
 *  1. POST {base}/api/session → {"client":"…"}
 *  2. {base→ws}/ws aç, onopen'da {"type":"subscribe","client":"…"} gönder
 *  3. ~10 Hz {"type":"state","data":{…}} gelir. Uygulama yalnız izler; komut göndermez,
 *     kontrol sahipliği almaz, heartbeat göndermez.
 *
 * `base` örnekleri: http://192.168.4.1 (robot AP), http://robot.local,
 * https://denge-robotu-api-test.kurs4d.chatgpt.site/t/<profil> (mock test sunucusu).
 */
class RobotWsLink(
    private val ctx: Context,
    private val cb: RobotApiCallbacks,
    baseUrl: String,
) : TelemetryLink {
    override val kind = LinkKind.ROBOT_WS

    val base: String = normalizeBase(baseUrl)
    private val wsUrl: String = base.replaceFirst(Regex("^http"), "ws") + "/ws"

    private val baseHttp = OkHttpClient.Builder()
        .connectTimeout(4, TimeUnit.SECONDS)
        .readTimeout(0, TimeUnit.SECONDS)
        // OkHttp ping'i kapalı: mock sunucu (Cloudflare) boş ping'ten sonra yayını durduruyor.
        // Bağlantı canlılığını TelemetryRepository'nin 2 s watchdog'u izler.
        .pingInterval(0, TimeUnit.SECONDS)
        // permessage-deflate kapalı: 1,2 kB'lık JSON için gereksiz; Cloudflare + OkHttp inflater
        // kombinasyonunda telefonda yayın birkaç saniye sonra duruyordu. ESP zaten sıkıştırma yapmaz.
        .addInterceptor { chain ->
            chain.proceed(chain.request().newBuilder().removeHeader("Sec-WebSocket-Extensions").build())
        }
        .build()

    /** WS + oturum istemcisi; Wi-Fi ağına bağlanmış hâli (bkz. bindToWifi). */
    @Volatile private var http: OkHttpClient = baseHttp

    /** Yoklama istekleri kısa süreli: takılan bir istek sonrakileri bekletmesin. Ayrı bağlantı havuzu. */
    @Volatile private var pollHttp: OkHttpClient = pollClient(baseHttp)

    private fun pollClient(from: OkHttpClient) = from.newBuilder()
        .connectionPool(okhttp3.ConnectionPool())
        .readTimeout(1500, TimeUnit.MILLISECONDS)
        .callTimeout(2000, TimeUnit.MILLISECONDS)
        .build()

    /**
     * Robotun AP'sinde (192.168.4.1) internet yok; Android bu durumda mobil veriyi varsayılan ağ
     * yapar ve uygulama soketleri robota gitmez. Bu yüzden istemciler Wi-Fi ağına açıkça bağlanır.
     * Wi-Fi yoksa varsayılan ağ kullanılır.
     */
    @Suppress("DEPRECATION")
    private fun bindToWifi() {
        val cm = ctx.getSystemService(ConnectivityManager::class.java) ?: return
        val wifi: Network? = cm.allNetworks.firstOrNull { n ->
            cm.getNetworkCapabilities(n)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true
        }
        if (wifi == boundNet && wifi != null) return
        boundNet = wifi
        val b = if (wifi == null) baseHttp else baseHttp.newBuilder()
            .socketFactory(wifi.socketFactory)
            .dns(object : okhttp3.Dns { override fun lookup(hostname: String) = wifi.getAllByName(hostname).toList() })
            .connectionPool(okhttp3.ConnectionPool())
            .build()
        http = b
        pollHttp = pollClient(b)
        Log.i(TAG, "Ağ: ${if (wifi == null) "varsayılan (Wi-Fi yok)" else "Wi-Fi $wifi"}")
    }
    @Volatile private var boundNet: Network? = null
    private val pollsInFlight = java.util.concurrent.atomic.AtomicInteger(0)

    /** Aktif WS denemesinin başlama anı ve açılıp açılmadığı (watchdog yeni açılan soketi kesmesin). */
    @Volatile private var connectStartMs = 0L
    @Volatile private var wsOpen = false

    private var scope: CoroutineScope? = null
    @Volatile private var socket: WebSocket? = null
    @Volatile private var client: String? = null
    /** Aktif soketin kapanma sinyali; her bağlantıda yenisi kurulur (eski soketin olayı yenisini kapatmasın). */
    @Volatile private var closed = Channel<String>(Channel.CONFLATED)

    /** Son WS state mesajının zamanı (elapsedRealtime). */
    @Volatile private var lastWsMs = 0L

    /**
     * API dokümanı (bölüm 9): "WS koparsa isteğe bağlı HTTP polling yapılabilir; ~500 ms".
     * WS 0,7 s susarsa GET /api/state ile 500 ms'de bir veri akışı sürer; WS arka planda yeniden bağlanır.
     */
    private suspend fun CoroutineScope.pollWhileWsSilent() {
        while (isActive) {
            delay(POLL_MS)
            if (SystemClock.elapsedRealtime() - lastWsMs < WS_SILENT_MS) continue
            // Önceki istek hâlâ sürüyorsa beklemeden yenisini at (en çok 3 eşzamanlı).
            if (pollsInFlight.get() >= 3) continue
            pollsInFlight.incrementAndGet()
            launch {
                try {
                    val req = Request.Builder().url("$base/api/state").get().build()
                    pollHttp.newCall(req).execute().use { r ->
                        if (!r.isSuccessful) return@use
                        val st = RobotApiState.parse(Json.parseToJsonElement(r.body?.string().orEmpty())) ?: return@use
                        // Her yoklama ayrı bir alış örneğidir; timeMs mock'ta sabit olabilir.
                        if (SystemClock.elapsedRealtime() - lastWsMs >= WS_SILENT_MS) cb.onRobotState(st)
                    }
                } catch (e: Exception) {
                    Log.d(TAG, "HTTP polling: ${e.message}")
                    // Takılmış bağlantı havuzda kalırsa sonraki istekler de takılır: temizle.
                    pollHttp.connectionPool.evictAll()
                } finally {
                    pollsInFlight.decrementAndGet()
                }
            }
        }
    }

    /** Wi-Fi güç tasarrufu 10 Hz akışı saniyelerce bekletebiliyor; bağlantı süresince kapat. */
    private var wifiLock: WifiManager.WifiLock? = null

    @Suppress("DEPRECATION")
    private fun acquireWifiLock() {
        val wm = ctx.applicationContext.getSystemService(WifiManager::class.java) ?: return
        val mode = if (Build.VERSION.SDK_INT >= 29) WifiManager.WIFI_MODE_FULL_LOW_LATENCY else WifiManager.WIFI_MODE_FULL_HIGH_PERF
        wifiLock = runCatching { wm.createWifiLock(mode, "cdtp-robot-ws").apply { setReferenceCounted(false); acquire() } }
            .onFailure { Log.w(TAG, "WifiLock alınamadı", it) }.getOrNull()
    }

    override fun start() {
        acquireWifiLock()
        bindToWifi()
        val s = CoroutineScope(SupervisorJob() + Dispatchers.IO)
        scope = s
        lastWsMs = SystemClock.elapsedRealtime()
        s.launch { pollWhileWsSilent() }
        s.launch {
            while (isActive) {
                try {
                    bindToWifi()
                    val token = client ?: newSession().also { client = it }
                    cb.onPhase(LinkPhase.CONNECTING, "WebSocket açılıyor: $wsUrl")
                    val done = Channel<String>(Channel.CONFLATED)
                    closed = done
                    wsOpen = false
                    connectStartMs = SystemClock.elapsedRealtime()
                    socket = http.newWebSocket(Request.Builder().url(wsUrl).build(), Listener(token, done))
                    // Soket kapanana kadar bekle (restart(), sunucu kapanışı veya hata).
                    val reason = done.receive()
                    if (isActive) cb.onPhase(LinkPhase.CONNECTING, "WS kapandı: $reason; 1 s sonra yeniden")
                } catch (e: Exception) {
                    if (isActive) cb.onPhase(LinkPhase.CONNECTING, "API hata: ${e.message}; 1 s sonra yeniden")
                } finally {
                    socket?.cancel()
                    socket = null
                    wsOpen = false
                }
                delay(1000)
            }
        }
    }

    private fun newSession(): String {
        cb.onPhase(LinkPhase.CONNECTING, "Oturum alınıyor: $base/api/session")
        val req = Request.Builder().url("$base/api/session")
            .post(ByteArray(0).toRequestBody("application/json".toMediaType()))
            .build()
        http.newCall(req).execute().use { r ->
            val body = r.body?.string().orEmpty()
            if (!r.isSuccessful) throw java.io.IOException("session HTTP ${r.code}: ${body.take(80)}")
            val o = Json.parseToJsonElement(body).jsonObject
            return o["client"]?.jsonPrimitive?.content ?: throw java.io.IOException("session yanıtında client yok")
        }
    }

    private inner class Listener(
        private val token: String,
        private val done: Channel<String>,
    ) : WebSocketListener() {
        private var count = 0L

        override fun onOpen(webSocket: WebSocket, response: Response) {
            webSocket.send("""{"type":"subscribe","client":"$token"}""")
            wsOpen = true
            cb.onPhase(LinkPhase.CONNECTED, "WS abone olundu (~10 Hz)", "ROBOT-API")
        }

        override fun onMessage(webSocket: WebSocket, text: String) {
            try {
                handle(webSocket, text)
            } catch (e: Exception) {
                // Tek bozuk paket soketi düşürmesin.
                Log.w(TAG, "WS paket işlenemedi: ${text.take(120)}", e)
            }
        }

        private fun handle(webSocket: WebSocket, text: String) {
            if (++count % 600 == 1L) Log.d(TAG, "WS mesaj #$count")
            val o = runCatching { Json.parseToJsonElement(text).jsonObject }.getOrNull() ?: return
            when (o["type"]?.jsonPrimitive?.content) {
                "state" -> o["data"]?.let { runCatching { it.jsonObject }.getOrNull() }
                    ?.let {
                        lastWsMs = SystemClock.elapsedRealtime()
                        cb.onRobotState(RobotApiState.from(it))
                    }
                "error" -> {
                    val err = o["error"]?.jsonPrimitive?.content ?: "error"
                    if (err == "session_expired") client = null
                    cb.onPhase(LinkPhase.ERROR, "WS: $err")
                    webSocket.close(1000, err)
                }
            }
        }

        override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
            webSocket.close(1000, null)
        }

        override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
            Log.i(TAG, "WS closed $code $reason")
            done.trySend("kod $code ${reason.take(40)}")
        }

        override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
            Log.w(TAG, "WS failure (HTTP ${response?.code})", t)
            // ESP resetlendiyse oturum kaybolmuştur; bir sonraki denemede yenisi alınır.
            if (response?.code == 410) client = null
            done.trySend(t.message ?: t.javaClass.simpleName)
        }
    }

    override fun stop() {
        runCatching { wifiLock?.release() }; wifiLock = null
        scope?.cancel(); scope = null
        socket?.close(1000, "stop")
        socket = null
        closed.trySend("stop")
    }

    /** Watchdog: veri akışı durdu → soketi kapat, döngü yeniden bağlansın. */
    override fun restart() {
        // Henüz el sıkışması süren soketi kesme; yeniden kurmak daha da geciktirir (yoklama akışı sürdürür).
        if (!wsOpen && SystemClock.elapsedRealtime() - connectStartMs < CONNECT_GRACE_MS) return
        socket?.cancel()
        closed.trySend("watchdog")
    }

    companion object {
        private const val TAG = "RobotWsLink"
        private const val POLL_MS = 500L
        private const val WS_SILENT_MS = 700L
        private const val CONNECT_GRACE_MS = 6000L

        /** "192.168.4.1" → "http://192.168.4.1"; sondaki "/" ve "/ws" atılır. */
        fun normalizeBase(raw: String): String {
            var s = raw.trim().trimEnd('/')
            if (s.endsWith("/ws")) s = s.removeSuffix("/ws")
            s = s.replaceFirst(Regex("^ws://"), "http://").replaceFirst(Regex("^wss://"), "https://")
            if (!s.startsWith("http://") && !s.startsWith("https://")) s = "http://$s"
            return s
        }
    }
}

interface RobotApiCallbacks : LinkCallbacks {
    fun onRobotState(s: RobotApiState)
}

/**
 * WS `data` / GET /api/state nesnesinin uygulamanın kullandığı kısmı. Birimler API'deki gibi:
 * pitch/yaw derece, yawRate rad/s. `batteryPct` ve `charging` mevcut firmware'de yayınlanmaz;
 * firmware bu alanları eklerse (battery|batteryPct|battery_pct, charging|chg) otomatik okunur.
 */
data class RobotApiState(
    val timeMs: Long,
    val mode: String,
    val armed: Boolean,
    val calibrated: Boolean,
    val busy: Boolean,
    val fault: String,
    val pitch: Double,
    val pitchRef: Double,
    val distance: Double,
    val speed: Double,
    val yaw: Double,
    val yawRate: Double,
    val wifiRssi: Int?,
    val batteryPct: Int?,
    val charging: Boolean?,
    val stateCode: Int?,
) {
    /** ICD durum koduna eşleme (uygulamanın geri kalanı bunu kullanır). */
    val icdState: Int
        get() = stateCode ?: when {
            fault.isNotBlank() && fault != "none" -> RobotState.HATA.code
            charging == true -> RobotState.SARJDA.code
            armed && mode in setOf("glove", "drive", "balance") -> RobotState.MANUEL.code
            else -> RobotState.BEKLE.code
        }

    companion object {
        private fun JsonObject.num(vararg k: String): Double? =
            k.firstNotNullOfOrNull { (this[it] as? JsonPrimitive)?.doubleOrNull }

        private fun JsonObject.bool(vararg k: String): Boolean? = k.firstNotNullOfOrNull { key ->
            val p = this[key] as? JsonPrimitive ?: return@firstNotNullOfOrNull null
            p.booleanOrNull ?: p.longOrNull?.let { it != 0L }
        }

        private fun JsonObject.str(k: String): String? = (this[k] as? JsonPrimitive)?.content

        fun from(o: JsonObject) = RobotApiState(
            timeMs = o.num("timeMs")?.toLong() ?: 0L,
            mode = o.str("mode") ?: "?",
            armed = o.bool("armed") ?: false,
            calibrated = o.bool("calibrated") ?: false,
            busy = o.bool("busy") ?: false,
            fault = o.str("fault") ?: "none",
            pitch = o.num("pitch") ?: 0.0,
            pitchRef = o.num("pitchRef") ?: 0.0,
            distance = o.num("distance") ?: 0.0,
            speed = o.num("speed") ?: 0.0,
            yaw = o.num("yaw") ?: 0.0,
            yawRate = o.num("yawRate") ?: 0.0,
            wifiRssi = o.num("wifiRssi")?.toInt(),
            batteryPct = o.num("battery", "batteryPct", "battery_pct")?.toInt()?.coerceIn(0, 100),
            charging = o.bool("charging", "chg"),
            stateCode = o.num("state")?.toInt(),
        )

        fun parse(e: JsonElement): RobotApiState? = runCatching { from(e.jsonObject) }.getOrNull()
    }
}
