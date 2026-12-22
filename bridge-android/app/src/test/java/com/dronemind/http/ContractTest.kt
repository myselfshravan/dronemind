package com.dronemind.http

import org.junit.Assert.assertEquals
import org.junit.Test

class ContractTest {
    @Test fun telemetryIsGetOnly() {
        assertEquals(Route.OK, Contract.check("/telemetry", "GET"))
        assertEquals(Route.WRONG_METHOD, Contract.check("/telemetry", "POST"))
    }

    @Test fun anythingThatMovesIsPostOnly() {
        for (p in listOf("/arm", "/disarm", "/command", "/takeoff", "/land", "/rth")) {
            assertEquals(p, Route.OK, Contract.check(p, "POST"))
            assertEquals(p, Route.WRONG_METHOD, Contract.check(p, "GET"))
            assertEquals(p, Route.WRONG_METHOD, Contract.check(p, "HEAD"))
        }
    }

    @Test fun unknownPathIsNotFound() {
        assertEquals(Route.NOT_FOUND, Contract.check("/selfdestruct", "POST"))
    }
}
