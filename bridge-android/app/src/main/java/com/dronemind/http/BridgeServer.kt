package com.dronemind.http

import com.dronemind.msdk.DroneController
import com.dronemind.msdk.DroneTelemetry
import fi.iki.elonen.NanoHTTPD
import org.json.JSONObject

/**
 * The bridge contract, served on the phone's LAN IP:8790. The laptop's
 * VirtualStickController (Python) talks to this:
 *
 *   GET  /telemetry  -> DroneState json
 *   POST /arm        -> enable virtual stick
 *   POST /command    -> intent {type, vx, vy, vz, yaw_rate}, applied for one tick
 *   POST /rth        -> return to home / abort
 *   POST /takeoff    -> auto-takeoff        (also driven by the on-screen button)
 *   POST /land       -> auto-landing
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
            when (session.uri.trimEnd('/')) {
                "/telemetry" -> json(telemetry.toJson())
                "/arm" -> { controller.arm(); ok("arming") }
                "/takeoff" -> { controller.takeoff(); ok("takeoff") }
                "/land" -> { controller.land(); ok("landing") }
                "/rth" -> { controller.returnToHome(); ok("rth") }
                "/command" -> handleCommand(session)
                else -> newFixedLengthResponse(
                    Response.Status.NOT_FOUND, MIME_PLAINTEXT, "no such endpoint"
                )
            }
        } catch (e: Exception) {
            newFixedLengthResponse(
                Response.Status.INTERNAL_ERROR, MIME_PLAINTEXT, "error: ${e.message}"
            )
        }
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
        return ok("applied")
    }

    private fun ok(msg: String) = json(JSONObject().put("status", msg))

    private fun json(obj: JSONObject): Response =
        newFixedLengthResponse(Response.Status.OK, "application/json", obj.toString())
}
