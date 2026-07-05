package com.dronemind.msdk

import dji.sdk.keyvalue.key.BatteryKey
import dji.sdk.keyvalue.key.FlightControllerKey
import dji.sdk.keyvalue.value.common.LocationCoordinate3D
import dji.sdk.keyvalue.value.common.Velocity3D
import dji.v5.et.create
import dji.v5.et.listen
import dji.v5.manager.KeyManager
import org.json.JSONObject
import kotlin.math.hypot

/**
 * Subscribes to flight-controller keys via the confirmed MSDK V5 DSL
 * (`SomeKey.create().listen(holder) { newValue -> }`, same pattern as the
 * official sample) and keeps the latest values in a thread-safe snapshot.
 * `toJson()` emits exactly the shape the Python DroneState expects.
 *
 * All key names below are verified to exist in dji-sdk/Mobile-SDK-Android-V5.
 */
class DroneTelemetry {

    @Volatile private var lat: Double? = null
    @Volatile private var lon: Double? = null
    @Volatile private var altAbs: Double? = null
    @Volatile private var altRel: Double? = null
    @Volatile private var speed: Double? = null
    @Volatile private var heading: Double? = null
    @Volatile private var battery: Int? = null
    @Volatile var lastUpdateMs: Long = 0L
        private set

    fun start() {
        FlightControllerKey.KeyAircraftLocation3D.create().listen(this) { v ->
            (v as? LocationCoordinate3D)?.let { lat = it.latitude; lon = it.longitude; altAbs = it.altitude; touch() }
        }
        FlightControllerKey.KeyAltitude.create().listen(this) { v ->        // above takeoff point
            (v as? Double)?.let { altRel = it; touch() }
        }
        FlightControllerKey.KeyAircraftVelocity.create().listen(this) { v ->
            (v as? Velocity3D)?.let { speed = hypot(it.x, it.y); touch() }
        }
        FlightControllerKey.KeyCompassHeading.create().listen(this) { v ->
            (v as? Double)?.let { heading = it; touch() }
        }
        BatteryKey.KeyChargeRemainingInPercent.create().listen(this) { v ->
            (v as? Int)?.let { battery = it; touch() }
        }
    }

    fun stop() = KeyManager.getInstance().cancelListen(this)

    private fun touch() { lastUpdateMs = System.currentTimeMillis() }

    val batteryPct: Int? get() = battery
    val relAltitude: Double? get() = altRel
    val latitude: Double? get() = lat
    val longitude: Double? get() = lon

    fun toJson(): JSONObject = JSONObject().apply {
        put("timestamp", System.currentTimeMillis() / 1000.0)
        putOpt("latitude", lat)
        putOpt("longitude", lon)
        putOpt("rel_altitude_m", altRel)
        putOpt("abs_altitude_m", altAbs)
        putOpt("speed_mps", speed)
        putOpt("heading_deg", heading)
        putOpt("battery_pct", battery?.toDouble())
    }
}
