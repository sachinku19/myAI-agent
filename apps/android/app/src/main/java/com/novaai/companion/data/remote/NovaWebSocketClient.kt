package com.novaai.companion.data.remote

import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import java.util.concurrent.TimeUnit

class NovaWebSocketClient(
    private val onConnectionChanged: (Boolean) -> Unit,
    private val onEventMessage: (String) -> Unit
) {
    private val client = OkHttpClient.Builder()
        .pingInterval(20, TimeUnit.SECONDS)
        .build()

    private var socket: WebSocket? = null

    fun connect(baseUrl: String, token: String) {
        disconnect()
        val wsBase = baseUrl
            .trimEnd('/')
            .replace("https://", "wss://")
            .replace("http://", "ws://")
        val request = Request.Builder()
            .url("$wsBase/api/v1/mobile/ws?token=$token")
            .build()

        socket = client.newWebSocket(
            request,
            object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    onConnectionChanged(true)
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    onEventMessage(text)
                }

                override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                    onConnectionChanged(false)
                }

                override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                    onConnectionChanged(false)
                }
            }
        )
    }

    fun sendPing() {
        socket?.send("""{"event":"ping"}""")
    }

    fun disconnect() {
        socket?.close(1000, "Client closing")
        socket = null
    }
}
