package com.dronemind.msdk

import android.content.Context
import dji.v5.common.error.IDJIError
import dji.v5.common.register.DJISDKInitEvent
import dji.v5.manager.SDKManager
import dji.v5.manager.interfaces.SDKManagerCallback

/**
 * Owns the MSDK lifecycle: initialise -> (on INITIALIZE_COMPLETE) registerApp ->
 * auto-connect to the aircraft. Registration hits DJI's servers once to verify the
 * App Key against the package name, then caches locally.
 *
 * Reports human-readable status + a connected flag upward for the UI and server.
 */
class SdkRegistration(
    private val onStatus: (String) -> Unit,
    private val onConnected: (Boolean) -> Unit,
) {
    @Volatile var isRegistered = false
        private set
    @Volatile var isConnected = false
        private set

    fun start(context: Context) {
        onStatus("initialising MSDK…")
        SDKManager.getInstance().init(context, object : SDKManagerCallback {
            override fun onInitProcess(event: DJISDKInitEvent, totalProcess: Int) {
                onStatus("init: $event")
                // registerApp must be called only after init finishes.
                if (event == DJISDKInitEvent.INITIALIZE_COMPLETE) {
                    SDKManager.getInstance().registerApp()
                }
            }

            override fun onRegisterSuccess() {
                isRegistered = true
                onStatus("registered ✓  (waiting for aircraft)")
            }

            override fun onRegisterFailure(error: IDJIError?) {
                isRegistered = false
                onStatus("registration FAILED: ${error?.description()}\n" +
                    "check DJI_API_KEY + that the app's Package Name = com.dronemind")
            }

            override fun onProductConnect(productId: Int) {
                isConnected = true
                onStatus("aircraft connected ✓ (product $productId)")
                onConnected(true)
            }

            override fun onProductDisconnect(productId: Int) {
                isConnected = false
                onStatus("aircraft disconnected")
                onConnected(false)
            }

            override fun onProductChanged(productId: Int) {
                onStatus("product changed: $productId")
            }

            override fun onDatabaseDownloadProgress(current: Long, total: Long) {
                if (total > 0) onStatus("flysafe db: ${current * 100 / total}%")
            }
        })
    }
}
