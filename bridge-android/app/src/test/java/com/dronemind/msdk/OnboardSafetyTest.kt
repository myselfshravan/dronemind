package com.dronemind.msdk

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class OnboardSafetyTest {
    private val s = OnboardSafety()   // 3 m/s, 45 deg/s, 30 m, 50 m, 20 %

    @Test fun clampsSpeedAndYaw() {
        val v = s.review(10.0, -10.0, 1.0, 90.0, battery = 80, relAlt = 5.0, distFromHome = 5.0)
        assertEquals(3.0, v.vx, 0.0)
        assertEquals(-3.0, v.vy, 0.0)
        assertEquals(45.0, v.yawRate, 0.0)
        assertFalse(v.abortRth)
    }

    @Test fun lowBatteryAborts() {
        assertTrue(s.review(1.0, 0.0, 0.0, 0.0, battery = 19, relAlt = 5.0, distFromHome = 5.0).abortRth)
    }

    @Test fun geofenceAborts() {
        assertTrue(s.review(1.0, 0.0, 0.0, 0.0, battery = 80, relAlt = 5.0, distFromHome = 51.0).abortRth)
    }

    @Test fun altitudeCeilingBlocksClimbOnly() {
        val up = s.review(0.0, 0.0, 1.0, 0.0, battery = 80, relAlt = 30.0, distFromHome = 5.0)
        assertEquals(0.0, up.vz, 0.0)
        val down = s.review(0.0, 0.0, -1.0, 0.0, battery = 80, relAlt = 30.0, distFromHome = 5.0)
        assertEquals(-1.0, down.vz, 0.0)
    }

    @Test fun unknownsDoNotAbort() {
        assertFalse(s.review(1.0, 0.0, 0.0, 0.0, battery = null, relAlt = null, distFromHome = null).abortRth)
    }
}
