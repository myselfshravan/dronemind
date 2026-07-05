package com.dronemind.msdk

import kotlin.math.max
import kotlin.math.min

/** A reviewed command: clamped velocities, plus an abort flag when unsafe. */
data class Verdict(
    val vx: Double, val vy: Double, val vz: Double, val yawRate: Double,
    val abortRth: Boolean = false, val note: String = "",
)

/**
 * The last line of defence, ON the aircraft's controller device. Enforced no
 * matter what the laptop sends. Deliberately conservative defaults for a Mini 3
 * (no obstacle avoidance in virtual-stick mode).
 */
class OnboardSafety(
    val maxSpeed: Double = 3.0,
    val maxYawRate: Double = 45.0,
    val maxAltitude: Double = 30.0,
    val geofenceRadius: Double = 50.0,
    val minBatteryPct: Int = 20,
) {
    /** @param distFromHome metres from takeoff point; null if unknown. */
    fun review(
        vx: Double, vy: Double, vz: Double, yawRate: Double,
        battery: Int?, relAlt: Double?, distFromHome: Double?,
    ): Verdict {
        if (battery != null && battery < minBatteryPct)
            return Verdict(0.0, 0.0, 0.0, 0.0, abortRth = true, note = "battery $battery% < $minBatteryPct%")
        if (distFromHome != null && distFromHome > geofenceRadius)
            return Verdict(0.0, 0.0, 0.0, 0.0, abortRth = true, note = "geofence ${geofenceRadius}m exceeded")

        var cz = clamp(vz, maxSpeed)
        var note = ""
        if (relAlt != null && relAlt >= maxAltitude && cz > 0) {
            cz = 0.0; note = "altitude ceiling ${maxAltitude}m"
        }
        return Verdict(
            vx = clamp(vx, maxSpeed),
            vy = clamp(vy, maxSpeed),
            vz = cz,
            yawRate = clamp(yawRate, maxYawRate),
            note = note,
        )
    }

    private fun clamp(v: Double, limit: Double) = max(-limit, min(limit, v))
}
