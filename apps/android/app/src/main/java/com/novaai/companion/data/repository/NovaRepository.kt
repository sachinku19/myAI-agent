package com.novaai.companion.data.repository

import com.novaai.companion.data.local.SecureTokenStore
import com.novaai.companion.data.model.AgentTaskDto
import com.novaai.companion.data.model.MobileChatRequest
import com.novaai.companion.data.model.PairRequest
import com.novaai.companion.data.model.PairResponse
import com.novaai.companion.data.remote.NovaApiService
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.UUID
import java.util.concurrent.TimeUnit

class NovaRepository(private val store: SecureTokenStore) {
    private fun api(baseUrl: String): NovaApiService {
        val normalized = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
        val client = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .build()
        return Retrofit.Builder()
            .baseUrl(normalized)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(NovaApiService::class.java)
    }

    private fun authHeader(): String {
        val token = store.getToken() ?: error("Not paired")
        return "Bearer $token"
    }

    fun hasSession(): Boolean = !store.getToken().isNullOrBlank()
    fun serverUrl(): String = store.getServerUrl()
    fun token(): String? = store.getToken()

    suspend fun pair(serverUrl: String, code: String, deviceName: String): PairResponse {
        val res = api(serverUrl).pairDevice(PairRequest(code.trim(), deviceName.trim()))
        store.saveSession(serverUrl, res.accessToken, res.deviceName)
        return res
    }

    suspend fun logout() {
        runCatching { api(store.getServerUrl()).logout(authHeader()) }
        store.clearSession()
    }

    suspend fun checkOnline(): Boolean =
        runCatching { api(store.getServerUrl()).getStatus(authHeader()).online }.getOrDefault(false)

    suspend fun sendCommand(message: String, inputMode: String = "text"): AgentTaskDto =
        api(store.getServerUrl()).sendCommand(
            authHeader(),
            MobileChatRequest(
                message = message,
                idempotencyKey = "and-${UUID.randomUUID().toString().take(12)}",
                inputMode = inputMode
            )
        )

    suspend fun getTasks(): List<AgentTaskDto> =
        api(store.getServerUrl()).getTasks(authHeader())

    suspend fun getApprovals(): List<AgentTaskDto> =
        api(store.getServerUrl()).getPendingApprovals(authHeader())

    suspend fun approve(taskId: String): AgentTaskDto =
        api(store.getServerUrl()).approveTask(authHeader(), taskId)

    suspend fun reject(taskId: String): AgentTaskDto =
        api(store.getServerUrl()).rejectTask(authHeader(), taskId)
}
