package com.dronemind.http

import com.dronemind.msdk.DroneController
import com.dronemind.msdk.DroneTelemetry
import fi.iki.elonen.NanoHTTPD
import org.json.JSONObject

/**
 * The bridge contract, served on the phone's LAN IP:8790. The laptop's
 * VirtualStickController (Python) talks to this:
 *
 *   GET  /telemetry  -> DroneState json + armed, telemetry_age_s, dist_from_home_m, home_set
 *   POST /arm        -> enable virtual stick; 200 once the aircraft confirms, else 503
 *   POST /disarm     -> disable virtual stick; the pilot's RC has the drone (no RTH)
 *   POST /command    -> intent {type, vx, vy, vz, yaw_rate}, applied for one tick
 *   POST /rth        -> return to home / abort
 *   POST /takeoff    -> auto-takeoff        (also driven by the on-screen button)
 *   POST /land       -> auto-landing
 *
 * Anything that moves the aircraft is POST only, so a stray GET (a browser tab,
 * a link preview) can never arm or take off. The wrong method gets 405.
 *
 * Takeoff/land are here for completeness, but the safe habit is to initiate
 * takeoff from the phone (a human in the loop) and let the laptop only stream
 * velocities via /command.
 */
class BridgeServer(
    port: Int,
    private val telemetry: DroneTelemetry,
    private val controller: DroneController,
) : NanoHTTPD(port) {

    override fun serve(session: IHTTPSession): Response {
        return try {
            val path = session.uri.trimEnd('/')
            val method = session.method
            when (allowed(path, method)) {
                Route.NOT_FOUND -> return text(Response.Status.NOT_FOUND, "no such endpoint")
                Route.WRONG_METHOD -> return text(Response.Status.METHOD_NOT_ALLOWED, "method not allowed")
                Route.OK -> {}
            }
            when (path) {
                "/telemetry" -> json(
                    telemetry.toJson(controller.isArmed, controller.distFromHome(), controller.homeSet)
                )
                "/arm" -> handleArm()
                "/disarm" -> { controller.disarm(); status("disarmed") }
                "/takeoff" -> { controller.takeoff(); status("takeoff") }
                "/land" -> { controller.land(); status("landing") }
                "/rth" -> { controller.returnToHome(); status("rth") }
                "/command" -> handleCommand(session)
                else -> text(Response.Status.NOT_FOUND, "no such endpoint")
            }
        } catch (e: Exception) {
            text(Response.Status.INTERNAL_ERROR, "error: ${e.message}")
        }
    }

    private fun handleArm(): Response {
        val failure = controller.armBlocking(3000L)
        return if (failure == null) status("armed")
        else json(
            JSONObject().put("status", "arm failed: $failure").put("armed", false),
            Response.Status.SERVICE_UNAVAILABLE,
        )
    }

    private fun handleCommand(session: IHTTPSession): Response {
        val body = HashMap<String, String>()
        session.parseBody(body)
        val json = JSONObject(body["postData"] ?: "{}")

        when (json.optString("type", "hover")) {
            "move", "yaw" -> controller.setCommand(
                vx = json.optDouble("vx", 0.0),
                vy = json.optDouble("vy", 0.0),
                vz = json.optDouble("vz", 0.0),
                yawRate = json.optDouble("yaw_rate", 0.0),
            )
            "rth" -> controller.returnToHome()
            // hover / hold / none -> stop moving, keep the loop alive
            else -> controller.setCommand(0.0, 0.0, 0.0, 0.0)
        }
        return status("applied")
    }

    /** Every reply to a mutation carries the real armed state. */
    private fun status(msg: String) =
        json(JSONObject().put("status", msg).put("armed", controller.isArmed))

    private fun json(obj: JSONObject, code: Response.Status = Response.Status.OK): Response =
        newFixedLengthResponse(code, "application/json", obj.toString())

    private fun text(code: Response.Status, msg: String): Response =
        newFixedLengthResponse(code, MIME_PLAINTEXT, msg)

    private fun allowed(path: String, method: Method): Route = Contract.check(path, method.name)
}
