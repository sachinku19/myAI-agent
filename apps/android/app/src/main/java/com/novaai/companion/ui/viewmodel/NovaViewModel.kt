package com.novaai.companion.ui.viewmodel

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.novaai.companion.data.local.SecureTokenStore
import com.novaai.companion.data.model.AgentTaskDto
import com.novaai.companion.data.remote.NovaWebSocketClient
import com.novaai.companion.data.repository.NovaRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class NovaUiState(
    val isPaired: Boolean = false,
    val isOnline: Boolean = false,
    val isBusy: Boolean = false,
    val serverUrl: String = "http://10.0.2.2:8000",
    val tasks: List<AgentTaskDto> = emptyList(),
    val approvals: List<AgentTaskDto> = emptyList(),
    val lastSpokenReply: String? = null,
    val error: String? = null
)

class NovaViewModel(application: Application) : AndroidViewModel(application) {
    private val store = SecureTokenStore(application)
    private val repo = NovaRepository(store)

    private val _state = MutableStateFlow(
        NovaUiState(
            isPaired = repo.hasSession(),
            serverUrl = repo.serverUrl()
        )
    )
    val state: StateFlow<NovaUiState> = _state.asStateFlow()

    private val ws = NovaWebSocketClient(
        onConnectionChanged = { online ->
            _state.value = _state.value.copy(isOnline = online)
        },
        onEventMessage = { refresh() }
    )

    init {
        if (repo.hasSession()) {
            connectSocket()
            refresh()
        }
    }

    private fun connectSocket() {
        val tok = repo.token() ?: return
        ws.connect(repo.serverUrl(), tok)
    }

    fun pair(serverUrl: String, code: String, deviceName: String) {
        viewModelScope.launch {
            _state.value = _state.value.copy(isBusy = true, error = null)
            runCatching { repo.pair(serverUrl, code, deviceName) }
                .onSuccess {
                    _state.value = _state.value.copy(isPaired = true, isBusy = false, serverUrl = serverUrl)
                    connectSocket()
                    refresh()
                }
                .onFailure { ex ->
                    _state.value = _state.value.copy(isBusy = false, error = ex.message ?: "Pairing failed")
                }
        }
    }

    fun logout() {
        viewModelScope.launch {
            ws.disconnect()
            repo.logout()
            _state.value = NovaUiState(isPaired = false, serverUrl = repo.serverUrl())
        }
    }

    fun refresh() {
        if (!repo.hasSession()) return
        viewModelScope.launch {
            val online = repo.checkOnline()
            val tasks = runCatching { repo.getTasks() }.getOrDefault(_state.value.tasks)
            val approvals = runCatching { repo.getApprovals() }.getOrDefault(_state.value.approvals)
            _state.value = _state.value.copy(
                isOnline = online,
                tasks = tasks,
                approvals = approvals
            )
        }
    }

    fun sendCommand(message: String, inputMode: String = "text") {
        if (message.isBlank()) return
        viewModelScope.launch {
            _state.value = _state.value.copy(isBusy = true, error = null)
            runCatching { repo.sendCommand(message.trim(), inputMode) }
                .onSuccess { res ->
                    _state.value = _state.value.copy(
                        isBusy = false,
                        lastSpokenReply = res.response
                    )
                    refresh()
                }
                .onFailure { ex ->
                    _state.value = _state.value.copy(isBusy = false, error = ex.message ?: "Request failed")
                }
        }
    }

    fun approve(taskId: String) {
        viewModelScope.launch {
            runCatching { repo.approve(taskId) }
                .onSuccess { refresh() }
                .onFailure { ex -> _state.value = _state.value.copy(error = ex.message) }
        }
    }

    fun reject(taskId: String) {
        viewModelScope.launch {
            runCatching { repo.reject(taskId) }
                .onSuccess { refresh() }
                .onFailure { ex -> _state.value = _state.value.copy(error = ex.message) }
        }
    }

    override fun onCleared() {
        ws.disconnect()
        super.onCleared()
    }
}
