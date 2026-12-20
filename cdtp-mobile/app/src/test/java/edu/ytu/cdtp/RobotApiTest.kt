package edu.ytu.cdtp

import edu.ytu.cdtp.telemetry.RobotApiState
import edu.ytu.cdtp.telemetry.RobotState
import edu.ytu.cdtp.telemetry.RobotWsLink
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class RobotApiTest {
    /** Mock sunucunun gönderdiği gerçek WS paketinden (kısaltılmış). */
    private val mockState = """{"type":"state","data":{"armed":false,"calibrated":true,"calibrating":false,"busy":false,
        "pitch":0.2,"pitchRef":0,"distance":0.5,"speed":0,"yaw":90,"yawRate":0,"timeMs":100,"mode":"hold",
        "fault":"none","wifiRssi":-55,"gains":{"pitchKp":3.85},"api":{"version":1}}}"""

    private fun data(text: String) = Json.parseToJsonElement(text).jsonObject["data"]!!.jsonObject

    @Test fun parsesApiV1State() {
        val s = RobotApiState.from(data(mockState))
        assertEquals("hold", s.mode)
        assertEquals(0.2, s.pitch, 1e-9)
        assertEquals(90.0, s.yaw, 1e-9)
        assertEquals(100L, s.timeMs)
        assertEquals(-55, s.wifiRssi)
        assertNull("API v1 batarya yayınlamıyor", s.batteryPct)
        assertNull(s.charging)
        assertEquals(RobotState.BEKLE.code, s.icdState)
    }

    @Test fun mapsStatesAndOptionalBattery() {
        val armed = RobotApiState.from(data("""{"data":{"armed":true,"mode":"glove","fault":"none"}}"""))
        assertEquals(RobotState.MANUEL.code, armed.icdState)
        val fault = RobotApiState.from(data("""{"data":{"armed":false,"mode":"hold","fault":"tilt_limit"}}"""))
        assertEquals(RobotState.HATA.code, fault.icdState)
        val chg = RobotApiState.from(data("""{"data":{"mode":"hold","battery":77,"charging":1}}"""))
        assertEquals(77, chg.batteryPct)
        assertTrue(chg.charging!!)
        assertEquals(RobotState.SARJDA.code, chg.icdState)
    }

    @Test fun normalizesBaseUrl() {
        assertEquals("http://192.168.4.1", RobotWsLink.normalizeBase("192.168.4.1/"))
        assertEquals("http://robot.local", RobotWsLink.normalizeBase("ws://robot.local/ws"))
        assertEquals("https://x.site/t/abc", RobotWsLink.normalizeBase("wss://x.site/t/abc/ws"))
    }
}
