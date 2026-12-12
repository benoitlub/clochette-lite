package com.feuch.clochette

import android.content.Context

data class NowPlayingSnapshot(
    val appName: String? = null,
    val title: String? = null,
    val artist: String? = null,
    val playing: Boolean? = null,
)

/** The voice preview cannot read notifications or infer media from other apps. */
object NowPlayingObserver {
    @Suppress("UNUSED_PARAMETER")
    fun snapshot(context: Context): NowPlayingSnapshot = NowPlayingSnapshot()

    @Suppress("UNUSED_PARAMETER")
    fun hasPermission(context: Context): Boolean = false
}
