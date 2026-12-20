package com.dronemind.msdk

/**
 * The link-loss timer, as pure logic so JUnit can test it without a phone.
 *
 * Silence is measured from the later of the last laptop command and the moment
 * virtual stick was confirmed. Measuring from the last command alone was a bug:
 * before the first command it is 0, so the very first tick after arming looked
 * like decades of silence and triggered an immediate RTH.
 */
class Deadman(
    val hoverAfterMs: Long = 700L,          // no command this long -> stop moving
    val rthAfterMs: Long = hoverAfterMs * 5, // no command this long -> RTH
) {
    enum class Action { OK, HOVER, RTH }

    fun decide(nowMs: Long, lastCommandMs: Long, armedAtMs: Long): Action {
        val silent = nowMs - maxOf(lastCommandMs, armedAtMs)
        return when {
            silent > rthAfterMs -> Action.RTH
            silent > hoverAfterMs -> Action.HOVER
            else -> Action.OK
        }
    }
}
