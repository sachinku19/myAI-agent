package com.novaai.companion.data.model

import com.google.gson.annotations.SerializedName

data class PairRequest(
    @SerializedName("pairing_code") val pairingCode: String,
    @SerializedName("device_name") val deviceName: String,
    val platform: String = "android"
)

data class PairResponse(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("device_name") val deviceName: String,
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String,
    @SerializedName("expires_at") val expiresAt: String
)

data class MobileChatRequest(
    val message: String,
    @SerializedName("idempotency_key") val idempotencyKey: String? = null,
    @SerializedName("input_mode") val inputMode: String = "text"
)

data class PlannedStepDto(
    @SerializedName("step_number") val stepNumber: Int,
    val tool: String,
    val arguments: Map<String, Any?> = emptyMap(),
    val description: String = ""
)

data class TaskPlanDto(
    val intent: String,
    val steps: List<PlannedStepDto> = emptyList(),
    @SerializedName("risk_level") val riskLevel: String = "LOW",
    @SerializedName("requires_confirmation") val requiresConfirmation: Boolean = false
)

data class ParsedIntentDto(
    val intent: String,
    val summary: String = ""
)

data class AgentTaskDto(
    @SerializedName("task_id") val taskId: String,
    @SerializedName("user_message") val userMessage: String = "",
    val response: String = "",
    val status: String = "",
    @SerializedName("requires_confirmation") val requiresConfirmation: Boolean = false,
    val intent: ParsedIntentDto? = null,
    val plan: TaskPlanDto? = null,
    @SerializedName("created_at") val createdAt: String = ""
)

data class MobileStatusDto(
    val online: Boolean,
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("device_name") val deviceName: String,
    val timestamp: String
)
