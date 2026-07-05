package com.dronemind

import android.Manifest
import android.content.Context
import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import com.dronemind.databinding.ActivityMainBinding
import com.dronemind.http.BridgeServer
import com.dronemind.msdk.DroneController
import com.dronemind.msdk.DroneTelemetry
import com.dronemind.msdk.LiveStream
import com.dronemind.msdk.SdkRegistration
import java.net.Inet4Address
import java.net.NetworkInterface

/**
 * Single-screen bridge: registers MSDK, and once the aircraft connects, starts
 * telemetry + the controller + the HTTP server the laptop drives. Takeoff/Land/RTH
 * are on-screen so a human is always in the loop for the risky bits.
 */
class MainActivity : AppCompatActivity() {

    private lateinit var ui: ActivityMainBinding
    private val telemetry = DroneTelemetry()
    private lateinit var controller: DroneController
    private val liveStream = LiveStream(::log)
    private var server: BridgeServer? = null
    private lateinit var prefs: android.content.SharedPreferences
    private val port = 8790

    private val permissions = arrayOf(
        Manifest.permission.ACCESS_FINE_LOCATION,
        Manifest.permission.ACCESS_COARSE_LOCATION,
        Manifest.permission.READ_PHONE_STATE,
    )

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ui = ActivityMainBinding.inflate(layoutInflater)
        setContentView(ui.root)
        keepScreenOn()

        controller = DroneController(telemetry, onNote = ::log)

        // Laptop IP is editable + remembered, so a changing hotspot IP never needs a rebuild.
        prefs = getSharedPreferences("dronemind", Context.MODE_PRIVATE)
        ui.laptopIp.setText(prefs.getString("laptop_ip", defaultLaptopIp()))
        ui.videoButton.setOnClickListener { startVideo() }

        ui.takeoffButton.setOnClickListener { controller.takeoff() }
        ui.landButton.setOnClickListener { controller.land() }
        ui.rthButton.setOnClickListener { controller.returnToHome() }

        ActivityCompat.requestPermissions(this, permissions, 1)
        SdkRegistration(onStatus = ::log, onConnected = ::onAircraftConnected).start(this)
    }

    private fun onAircraftConnected(connected: Boolean) = runOnUiThread {
        if (connected) {
            telemetry.start()
            controller.start()
            startVideo()   // push video to the laptop IP in the field
            if (server == null) {
                server = BridgeServer(port, telemetry, controller).also {
                    it.start(NanoTimeoutMs, false)
                }
                log("bridge server up on :$port")
            }
        } else {
            log("aircraft gone; controller paused")
        }
    }

    /** Start (or restart) the video push to whatever laptop IP is in the field. */
    private fun startVideo() {
        val ip = ui.laptopIp.text.toString().trim()
        if (ip.isEmpty()) { log("enter the laptop IP first"); return }
        prefs.edit().putString("laptop_ip", ip).apply()
        val rtmp = "rtmp://$ip:1935/live/mini3"
        liveStream.stop()
        liveStream.start(rtmp)
        ui.urlText.text = "control: http://${localIp()}:$port\nvideo → $rtmp"
    }

    private fun defaultLaptopIp(): String =
        BuildConfig.LAPTOP_RTMP.substringAfter("://").substringBefore(":")

    private fun log(msg: String) = runOnUiThread {
        ui.statusText.text = "$msg\n${ui.statusText.text}".take(4000)
    }

    private fun keepScreenOn() =
        window.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

    /** First site-local IPv4 (the address the laptop connects to). */
    private fun localIp(): String {
        NetworkInterface.getNetworkInterfaces().toList().forEach { nif ->
            nif.inetAddresses.toList().forEach { addr ->
                if (!addr.isLoopbackAddress && addr is Inet4Address && addr.isSiteLocalAddress)
                    return addr.hostAddress ?: "?"
            }
        }
        return "0.0.0.0"
    }

    override fun onDestroy() {
        server?.stop()
        liveStream.stop()
        controller.stop()
        telemetry.stop()
        super.onDestroy()
    }

    private companion object {
        const val NanoTimeoutMs = 5000
    }
}
