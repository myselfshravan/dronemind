package com.dronemind

import android.app.Application
import android.content.Context
import androidx.multidex.MultiDex

/**
 * MSDK's native libraries are packed by DJI's "secneo" protector and MUST be
 * unpacked in attachBaseContext before anything else touches the SDK — skip this
 * and registration crashes with an UnsatisfiedLinkError.
 *
 * Note: some MSDK versions renamed this helper to `com.cySdkyc.clx.Helper`.
 * If `com.secneo.sdk.Helper` doesn't resolve, switch the import below.
 */
class BridgeApplication : Application() {

    override fun attachBaseContext(base: Context) {
        super.attachBaseContext(base)
        MultiDex.install(this)
        // MSDK 5.15 packs natives under the cySdkyc helper (older versions: com.secneo.sdk.Helper).
        com.cySdkyc.clx.Helper.install(this)
    }
}
