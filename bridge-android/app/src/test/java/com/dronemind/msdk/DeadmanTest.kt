package com.dronemind.msdk

import org.junit.Assert.assertEquals
import org.junit.Test

class DeadmanTest {
    private val d = Deadman()           // 700 ms hover, 3500 ms RTH
    private val armedAt = 1_700_000_000_000L

    @Test fun rightAfterArmingWithNoCommandIsOk() {
        // The old bug: lastCommandMs = 0 made this an instant RTH.
        assertEquals(Deadman.Action.OK, d.decide(armedAt + 100, lastCommandMs = 0L, armedAtMs = armedAt))
    }

    @Test fun hoversAfterGraceWithNoCommand() {
        assertEquals(Deadman.Action.OK, d.decide(armedAt + 700, 0L, armedAt))
        assertEquals(Deadman.Action.HOVER, d.decide(armedAt + 701, 0L, armedAt))
    }

    @Test fun rthAfterLongSilence() {
        assertEquals(Deadman.Action.HOVER, d.decide(armedAt + 3500, 0L, armedAt))
        assertEquals(Deadman.Action.RTH, d.decide(armedAt + 3501, 0L, armedAt))
    }

    @Test fun freshCommandResetsTheTimer() {
        val cmd = armedAt + 3000
        assertEquals(Deadman.Action.OK, d.decide(cmd + 200, cmd, armedAt))
        assertEquals(Deadman.Action.HOVER, d.decide(cmd + 800, cmd, armedAt))
    }

    @Test fun reArmingResetsAStaleCommand() {
        // Command from a previous arm session long ago, then re-armed (e.g. after takeoff).
        val oldCmd = armedAt - 60_000
        assertEquals(Deadman.Action.OK, d.decide(armedAt + 100, oldCmd, armedAt))
    }
}
