package com.novaai.companion.data.remote

import com.novaai.companion.data.model.AgentTaskDto
import com.novaai.companion.data.model.MobileChatRequest
import com.novaai.companion.data.model.MobileStatusDto
import com.novaai.companion.data.model.PairRequest
import com.novaai.companion.data.model.PairResponse
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Path

interface NovaApiService {
    @POST("api/v1/mobile/pair")
    suspend fun pairDevice(@Body request: PairRequest): PairResponse

    @POST("api/v1/mobile/logout")
    suspend fun logout(@Header("Authorization") auth: String): Map<String, Any>

    @GET("api/v1/mobile/status")
    suspend fun getStatus(@Header("Authorization") auth: String): MobileStatusDto

    @GET("api/v1/mobile/tasks")
    suspend fun getTasks(@Header("Authorization") auth: String): List<AgentTaskDto>

    @GET("api/v1/mobile/approvals")
    suspend fun getPendingApprovals(@Header("Authorization") auth: String): List<AgentTaskDto>

    @POST("api/v1/mobile/chat")
    suspend fun sendCommand(
        @Header("Authorization") auth: String,
        @Body request: MobileChatRequest
    ): AgentTaskDto

    @POST("api/v1/mobile/tasks/{taskId}/approve")
    suspend fun approveTask(
        @Header("Authorization") auth: String,
        @Path("taskId") taskId: String
    ): AgentTaskDto

    @POST("api/v1/mobile/tasks/{taskId}/reject")
    suspend fun rejectTask(
        @Header("Authorization") auth: String,
        @Path("taskId") taskId: String
    ): AgentTaskDto
}
