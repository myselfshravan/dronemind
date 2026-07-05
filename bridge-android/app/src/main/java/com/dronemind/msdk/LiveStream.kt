package com.dronemind.msdk

import dji.v5.common.callback.CommonCallbacks
import dji.v5.common.error.IDJIError
import dji.v5.manager.datacenter.MediaDataCenter
import dji.v5.manager.datacenter.livestream.LiveStreamSettings
import dji.v5.manager.datacenter.livestream.LiveStreamType
import dji.v5.manager.datacenter.livestream.settings.RtmpSettings

/**
 * Pushes the drone's live video out of THIS app via MSDK's LiveStreamManager,
 * as RTMP to the laptop's mediamtx. This is what lets one app own both the video
 * (for the laptop's perception) and control (virtual stick) — no DJI Fly, no
 * connection conflict. The laptop then reads the same rtmp:// URL as before.
 *
 * API verified against dji-sdk/Mobile-SDK-Android-V5 (LiveStreamVM.kt).
 */
class LiveStream(private val onNote: (String) -> Unit = {}) {

    private val mgr = MediaDataCenter.getInstance().liveStreamManager

    fun start(rtmpUrl: String) {
        if (mgr.isStreaming) return
        mgr.liveStreamSettings = LiveStreamSettings.Builder()
            .setLiveStreamType(LiveStreamType.RTMP)
            .setRtmpSettings(RtmpSettings.Builder().setUrl(rtmpUrl).build())
            .build()
        onNote("starting video → $rtmpUrl")
        mgr.startStream(object : CommonCallbacks.CompletionCallback {
            override fun onSuccess() = onNote("video streaming ✓")
            override fun onFailure(error: IDJIError) = onNote("livestream failed: ${error.description()}")
        })
    }

    fun stop() {
        if (mgr.isStreaming) mgr.stopStream(null)
    }

    val isStreaming: Boolean get() = mgr.isStreaming
}
