package com.novaai.companion

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import android.speech.RecognizerIntent
import android.speech.tts.TextToSpeech
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.core.content.ContextCompat
import com.novaai.companion.ui.screens.NovaApp
import com.novaai.companion.ui.theme.NovaTheme
import com.novaai.companion.ui.viewmodel.NovaViewModel
import java.util.Locale

class MainActivity : ComponentActivity() {
    private val viewModel: NovaViewModel by viewModels()
    private var tts: TextToSpeech? = null

    private val speechLauncher =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val spoken = result.data
                ?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                ?.firstOrNull()
            if (!spoken.isNullOrBlank()) {
                viewModel.sendCommand(spoken, inputMode = "voice")
            }
        }

    private val micPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) launchSpeechInput()
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        tts = TextToSpeech(this) { status ->
            if (status == TextToSpeech.SUCCESS) {
                tts?.language = Locale.US
            }
        }

        setContent {
            NovaTheme {
                val state by viewModel.state.collectAsState()
                LaunchedEffect(state.lastSpokenReply) {
                    val reply = state.lastSpokenReply
                    if (!reply.isNullOrBlank()) {
                        tts?.speak(reply, TextToSpeech.QUEUE_FLUSH, null, "nova_reply")
                    }
                }
                NovaApp(
                    state = state,
                    onPair = viewModel::pair,
                    onSend = { viewModel.sendCommand(it, "text") },
                    onVoiceClick = ::requestOrLaunchVoice,
                    onApprove = viewModel::approve,
                    onReject = viewModel::reject,
                    onRefresh = viewModel::refresh,
                    onLogout = viewModel::logout
                )
            }
        }
    }

    private fun requestOrLaunchVoice() {
        val granted = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.RECORD_AUDIO
        ) == PackageManager.PERMISSION_GRANTED
        if (granted) {
            launchSpeechInput()
        } else {
            micPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
        }
    }

    private fun launchSpeechInput() {
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, Locale.US)
            putExtra(RecognizerIntent.EXTRA_PROMPT, "Speak a command for NOVA AI")
        }
        speechLauncher.launch(intent)
    }

    override fun onDestroy() {
        tts?.stop()
        tts?.shutdown()
        super.onDestroy()
    }
}
