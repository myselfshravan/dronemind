package com.dronemind.http

enum class Route { OK, WRONG_METHOD, NOT_FOUND }

/**
 * Which HTTP method each endpoint accepts, as pure logic so JUnit can test it
 * without NanoHTTPD. Anything that moves the aircraft is POST only.
 */
object Contract {
    private val GET_PATHS = setOf("/telemetry")
    private val POST_PATHS = setOf("/arm", "/disarm", "/command", "/takeoff", "/land", "/rth")

    fun check(path: String, method: String): Route = when (path) {
        in GET_PATHS -> if (method == "GET") Route.OK else Route.WRONG_METHOD
        in POST_PATHS -> if (method == "POST") Route.OK else Route.WRONG_METHOD
        else -> Route.NOT_FOUND
    }
}
