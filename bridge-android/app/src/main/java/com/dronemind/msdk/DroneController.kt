package com.dronemind.msdk

import dji.sdk.keyvalue.key.FlightControllerKey
// VirtualStickFlightControlParam + the control-mode enums all live here
// (confirmed against the official sample's `dji.sdk.keyvalue.value.flightcontroller.*`).
import dji.sdk.keyvalue.value.flightcontroller.FlightControlAuthorityChangeReason
import dji.sdk.keyvalue.value.flightcontroller.FlightCoordinateSystem
import dji.sdk.keyvalue.value.flightcontroller.RollPitchControlMode
import dji.sdk.keyvalue.value.flightcontroller.VerticalControlMode
import dji.sdk.keyvalue.value.flightcontroller.VirtualStickFlightControlParam
import dji.sdk.keyvalue.value.flightcontroller.YawControlMode
import dji.v5.common.callback.CommonCallbacks
import dji.v5.common.error.IDJIError
import dji.v5.et.action
import dji.v5.et.create
import dji.v5.manager.aircraft.virtualstick.VirtualStickManager
import dji.v5.manager.aircraft.virtualstick.VirtualStickState
import dji.v5.manager.aircraft.virtualstick.VirtualStickStateListener
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicReference
import kotlin.math.cos
import kotlin.math.hypot

/**
 * Drives the aircraft. Two responsibilities:
 *  1. Lifecycle: arm (enable virtual stick + advanced mode), takeoff, land, RTH.
 *  2. A continuous 10 Hz sender — a virtual-stick param only applies for one tick
 *     then the drone hovers, so we MUST re-send at 5–25 Hz. The laptop just updates
 *     the desired velocities via setCommand(); this loop keeps pushing them.
 *
 * Every push is filtered through OnboardSafety, and a Deadman decays to hover
 * (then RTH) if the laptop stops talking.
 *
 * `armed` is ground truth for the laptop: it is set only when the aircraft
 * confirms virtual stick, and cleared when the aircraft reports it off (pilot
 * stick override, authority change, takeoff), on disarm, and on any RTH.
 *
 * ⚠️ MSDK-version-sensitive spots are marked VERIFY — field/enum/package names may
 * differ slightly by version; Android Studio will flag them and autocomplete fixes.
 */
class DroneController(
    private val telemetry: DroneTelemetry,
    private val safety: OnboardSafety = OnboardSafety(),
    private val deadman: Deadman = Deadman(),
    private val onNote: (String) -> Unit = {},
) {
    private val sender = Executors.newSingleThreadScheduledExecutor()
    private val armed = AtomicBoolean(false)

    // desired body-frame command (m/s, deg/s), updated by the laptop
    @Volatile private var vx = 0.0
    @Volatile private var vy = 0.0
    @Volatile private var vz = 0.0
    @Volatile private var yawRate = 0.0
    @Volatile private var lastCommandMs = 0L
    @Volatile private var armedAtMs = 0L

    // takeoff home, for the geofence
    @Volatile private var homeLat: Double? = null
    @Volatile private var homeLon: Double? = null

    fun start() {
        val vs = VirtualStickManager.getInstance()
        vs.init()
        // VERIFY: listener + VirtualStickState field names against your MSDK version.
        // The polled isVirtualStickEnable is reported unreliable on the Mini 3, so we
        // only use the pushed update, and only to CLEAR armed. Setting armed happens
        // solely in the enableVirtualStick success callback.
        vs.setVirtualStickStateListener(object : VirtualStickStateListener {
            override fun onVirtualStickStateUpdate(stateInfo: VirtualStickState) {
                if (!stateInfo.isVirtualStickEnable && armed.getAndSet(false)) {
                    zero()
                    onNote("virtual stick off on the aircraft — disarmed")
                }
            }
            override fun onChangeReasonUpdate(reason: FlightControlAuthorityChangeReason) {
                onNote("control authority changed: $reason")
            }
        })
        sender.scheduleAtFixedRate({ tick() }, 0, 100, TimeUnit.MILLISECONDS)  // 10 Hz
    }

    fun stop() {
        armed.set(false)
        sender.shutdownNow()
        VirtualStickManager.getInstance().disableVirtualStick(noopCallback("disableVirtualStick"))
    }

    // -- lifecycle ----------------------------------------------------------

    /** Fire and forget. [onResult] runs on the MSDK callback thread. */
    fun arm(onResult: (ok: Boolean, msg: String) -> Unit = { _, _ -> }) {
        val vs = VirtualStickManager.getInstance()
        vs.enableVirtualStick(object : CommonCallbacks.CompletionCallback {
            override fun onSuccess() {
                vs.setVirtualStickAdvancedModeEnabled(true)
                zero()
                armedAtMs = System.currentTimeMillis()   // deadman grace starts now
                rememberHomeIfOnGround()
                armed.set(true)
                onNote("virtual stick enabled ✓ (armed)")
                onResult(true, "armed")
            }
            override fun onFailure(error: IDJIError) {
                val msg = "enableVirtualStick failed: ${error.description()}"
                onNote(msg)
                onResult(false, msg)
            }
        })
    }

    /**
     * Arm and wait for the aircraft to confirm, up to [timeoutMs]. For the HTTP
     * thread only: never call this from the sender thread.
     * @return null on success, else the reason it failed.
     */
    fun armBlocking(timeoutMs: Long = 3000L): String? {
        val done = CountDownLatch(1)
        val failure = AtomicReference<String?>("timed out after ${timeoutMs}ms")
        arm { ok, msg -> failure.set(if (ok) null else msg); done.countDown() }
        if (!done.await(timeoutMs, TimeUnit.MILLISECONDS)) return "timed out after ${timeoutMs}ms"
        return failure.get()
    }

    /** Hand control back to the pilot's RC. The aircraft hovers; no RTH. */
    fun disarm() {
        armed.set(false)
        zero()
        VirtualStickManager.getInstance().disableVirtualStick(noopCallback("disableVirtualStick"))
        onNote("disarmed — pilot has the sticks")
    }

    fun takeoff() {
        onNote("takeoff…")
        // VERIFY: action DSL is the documented V5 style (FlightControllerKey.KeyStartTakeoff).
        FlightControllerKey.KeyStartTakeoff.create().action({
            homeLat = telemetry.latitude; homeLon = telemetry.longitude
            onNote("airborne — re-enabling virtual stick")
            // Takeoff interrupts virtual stick; re-enable after it completes.
            sender.schedule({ arm() }, 3, TimeUnit.SECONDS)
        }, { err: IDJIError -> onNote("takeoff failed: ${err.description()}") })
    }

    fun land() {
        zero()
        FlightControllerKey.KeyStartAutoLanding.create().action(
            { onNote("landing…") }, { err: IDJIError -> onNote("land failed: ${err.description()}") })
    }

    fun returnToHome() {
        armed.set(false)   // stop pushing sticks; the aircraft flies itself home
        zero()
        FlightControllerKey.KeyStartGoHome.create().action(
            { onNote("RTH engaged") }, { err: IDJIError -> onNote("RTH failed: ${err.description()}") })
    }

    // -- command in ---------------------------------------------------------

    fun setCommand(vx: Double, vy: Double, vz: Double, yawRate: Double) {
        this.vx = vx; this.vy = vy; this.vz = vz; this.yawRate = yawRate
        lastCommandMs = System.currentTimeMillis()
    }

    private fun zero() { vx = 0.0; vy = 0.0; vz = 0.0; yawRate = 0.0 }

    // -- the send loop ------------------------------------------------------

    private fun tick() {
        if (!armed.get()) return

        // Deadman: laptop went quiet -> stop moving; if quiet a long time -> RTH.
        when (deadman.decide(System.currentTimeMillis(), lastCommandMs, armedAtMs)) {
            Deadman.Action.RTH -> { onNote("link lost — RTH"); returnToHome(); return }
            Deadman.Action.HOVER -> zero()
            Deadman.Action.OK -> {}
        }

        val v = safety.review(vx, vy, vz, yawRate, telemetry.batteryPct, telemetry.relAltitude, distFromHome())
        if (v.abortRth) { onNote("safety abort: ${v.note}"); returnToHome(); return }

        // Map body-frame velocities -> virtual-stick param.
        // VERIFY: param fields + control-mode enums against your MSDK version.
        // Note the documented pitch/roll reversal quirk: forward = pitch, lateral = roll.
        val param = VirtualStickFlightControlParam().apply {
            pitch = v.vx                 // forward/back (body)
            roll = v.vy                  // left/right (body)
            yaw = v.yawRate              // angular velocity (deg/s)
            verticalThrottle = v.vz      // up/down (m/s)
            verticalControlMode = VerticalControlMode.VELOCITY
            rollPitchControlMode = RollPitchControlMode.VELOCITY
            yawControlMode = YawControlMode.ANGULAR_VELOCITY
            rollPitchCoordinateSystem = FlightCoordinateSystem.BODY
        }
        VirtualStickManager.getInstance().sendVirtualStickAdvancedParam(param)
    }

    // -- helpers ------------------------------------------------------------

    /**
     * If the pilot took off with the RC instead of the app button, home was never
     * recorded and the geofence was silently off. Arming on the ground records it.
     */
    private fun rememberHomeIfOnGround() {
        if (homeLat != null) return
        val alt = telemetry.relAltitude ?: return
        if (alt > 1.0) return
        val lat = telemetry.latitude ?: return
        val lon = telemetry.longitude ?: return
        homeLat = lat; homeLon = lon
    }

    /** Metres from the recorded home, or null if home or GPS is unknown. */
    fun distFromHome(): Double? {
        val hLat = homeLat ?: return null
        val hLon = homeLon ?: return null
        val cLat = telemetry.latitude ?: return null
        val cLon = telemetry.longitude ?: return null
        // equirectangular approximation — plenty accurate at <100 m
        val dLat = Math.toRadians(cLat - hLat)
        val dLon = Math.toRadians(cLon - hLon) * cos(Math.toRadians((cLat + hLat) / 2))
        return hypot(dLat, dLon) * 6_371_000.0
    }

    val homeSet: Boolean get() = homeLat != null && homeLon != null

    private fun noopCallback(label: String) = object : CommonCallbacks.CompletionCallback {
        override fun onSuccess() {}
        override fun onFailure(error: IDJIError) = onNote("$label: ${error.description()}")
    }

    val isArmed: Boolean get() = armed.get()
}
