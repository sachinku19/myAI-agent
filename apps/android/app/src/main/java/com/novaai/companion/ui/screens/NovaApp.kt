package com.novaai.companion.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.novaai.companion.ui.viewmodel.NovaUiState

enum class NovaTab(val label: String) {
    CHAT("Chat"),
    APPROVALS("Approvals"),
    HISTORY("History"),
    SETTINGS("Settings")
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NovaApp(
    state: NovaUiState,
    onPair: (String, String, String) -> Unit,
    onSend: (String) -> Unit,
    onVoiceClick: () -> Unit,
    onApprove: (String) -> Unit,
    onReject: (String) -> Unit,
    onRefresh: () -> Unit,
    onLogout: () -> Unit
) {
    if (!state.isPaired) {
        PairingScreen(state = state, onPair = onPair)
        return
    }

    var currentTab by remember { mutableStateOf(NovaTab.CHAT) }
    var draft by remember { mutableStateOf("") }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("NOVA AI") },
                actions = {
                    Text(
                        text = if (state.isOnline) "Online" else "Offline",
                        modifier = Modifier.padding(end = 12.dp),
                        color = if (state.isOnline) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error
                    )
                    TextButton(onClick = onRefresh) { Text("Sync") }
                }
            )
        },
        bottomBar = {
            NavigationBar {
                NovaTab.entries.forEach { tab ->
                    NavigationBarItem(
                        selected = currentTab == tab,
                        onClick = { currentTab = tab },
                        label = {
                            Text(
                                if (tab == NovaTab.APPROVALS && state.approvals.isNotEmpty())
                                    "${tab.label} (${state.approvals.size})"
                                else tab.label
                            )
                        },
                        icon = {}
                    )
                }
            }
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp)
        ) {
            state.error?.let {
                Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(bottom = 8.dp))
            }

            when (currentTab) {
                NovaTab.CHAT -> {
                    LazyColumn(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(state.tasks) { task ->
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(modifier = Modifier.padding(12.dp)) {
                                    Text(task.userMessage, style = MaterialTheme.typography.titleSmall)
                                    Spacer(Modifier.height(4.dp))
                                    Text(task.response, style = MaterialTheme.typography.bodyMedium)
                                    Text(
                                        "${task.intent?.intent ?: "TASK"} · ${task.status}",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.primary
                                    )
                                }
                            }
                        }
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        OutlinedTextField(
                            value = draft,
                            onValueChange = { draft = it },
                            placeholder = { Text("Command NOVA...") },
                            modifier = Modifier.weight(1f),
                            singleLine = true
                        )
                        Button(onClick = onVoiceClick) { Text("Mic") }
                        Button(
                            onClick = {
                                onSend(draft)
                                draft = ""
                            },
                            enabled = draft.isNotBlank() && !state.isBusy
                        ) { Text("Send") }
                    }
                }

                NovaTab.APPROVALS -> {
                    if (state.approvals.isEmpty()) {
                        Text("No pending approvals.")
                    } else {
                        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            items(state.approvals) { task ->
                                Card(modifier = Modifier.fillMaxWidth()) {
                                    Column(modifier = Modifier.padding(12.dp)) {
                                        Text(task.userMessage, style = MaterialTheme.typography.titleSmall)
                                        task.plan?.steps?.forEach { s ->
                                            Text("${s.stepNumber}. ${s.tool}: ${s.arguments}")
                                        }
                                        Row(
                                            modifier = Modifier.padding(top = 8.dp),
                                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                                        ) {
                                            Button(onClick = { onApprove(task.taskId) }) { Text("Approve") }
                                            OutlinedButton(onClick = { onReject(task.taskId) }) { Text("Reject") }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                NovaTab.HISTORY -> {
                    LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(state.tasks) { task ->
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(modifier = Modifier.padding(12.dp)) {
                                    Text(task.userMessage, style = MaterialTheme.typography.titleSmall)
                                    Text("${task.status} · ${task.createdAt}", style = MaterialTheme.typography.labelSmall)
                                }
                            }
                        }
                    }
                }

                NovaTab.SETTINGS -> {
                    Text("Connected backend: ${state.serverUrl}")
                    Spacer(Modifier.height(12.dp))
                    Button(onClick = onLogout) { Text("Disconnect & Revoke Token") }
                }
            }
        }
    }
}

@Composable
private fun PairingScreen(state: NovaUiState, onPair: (String, String, String) -> Unit) {
    var serverUrl by remember { mutableStateOf(state.serverUrl) }
    var code by remember { mutableStateOf("") }
    var deviceName by remember { mutableStateOf("My Android Phone") }

    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text("NOVA AI Companion", style = MaterialTheme.typography.headlineMedium, color = MaterialTheme.colorScheme.primary)
        Spacer(Modifier.height(8.dp))
        Text("Pair with your Windows NOVA AI desktop agent.")
        Spacer(Modifier.height(20.dp))
        OutlinedTextField(value = serverUrl, onValueChange = { serverUrl = it }, label = { Text("Desktop Backend URL") }, modifier = Modifier.fillMaxWidth())
        Spacer(Modifier.height(10.dp))
        OutlinedTextField(value = code, onValueChange = { code = it }, label = { Text("6-Digit Pairing Code") }, modifier = Modifier.fillMaxWidth())
        Spacer(Modifier.height(10.dp))
        OutlinedTextField(value = deviceName, onValueChange = { deviceName = it }, label = { Text("Device Name") }, modifier = Modifier.fillMaxWidth())
        state.error?.let {
            Spacer(Modifier.height(8.dp))
            Text(it, color = MaterialTheme.colorScheme.error)
        }
        Spacer(Modifier.height(16.dp))
        Button(
            onClick = { onPair(serverUrl, code, deviceName) },
            enabled = code.length == 6 && !state.isBusy,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(if (state.isBusy) "Pairing..." else "Pair Device")
        }
    }
}
