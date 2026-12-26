import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityHistory } from './components/ActivityHistory/ActivityHistory';
import { ConversationArea } from './components/ConversationArea/ConversationArea';
import { MemoryPanel } from './components/MemoryPanel/MemoryPanel';
import { SettingsPanel } from './components/SettingsPanel/SettingsPanel';
import { Sidebar } from './components/Sidebar/Sidebar';
import { StatusBar } from './components/StatusBar/StatusBar';
import {
  approveAgentTask,
  fetchAgentTasks,
  fetchBrowserStatus,
  fetchExecutionState,
  fetchHealth,
  fetchSystemStatus,
  fetchVoiceStatus,
  getAppInfo,
  rejectAgentTask,
  sendAgentMessage,
  speakText,
  stopAgent,
  stopVoice,
  summarizeUploadedFile,
  transcribeAudioBlob,
} from './services/api';
import { hudSounds } from './services/sounds';
import type {
  ActivityEntry,
  AgentState,
  AgentTaskRecord,
  AppInfo,
  BrowserStatusResponse,
  ChatMessage,
  ConnectionState,
  ExecutionState,
  NavSection,
  SystemStatusResponse,
} from './types/nova';
import styles from './App.module.css';

const POLL_INTERVAL_MS = 10_000;

function formatTime(date: Date = new Date()): string {
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function makeId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

const SECTION_META: Record<NavSection, { title: string; subtitle: string }> = {
  assistant: { title: 'Assistant', subtitle: 'Voice & text AI agent' },
  activity: { title: 'Activity History', subtitle: 'Persisted tasks & connection checks' },
  memory: { title: 'Memory', subtitle: 'Approved personal context & preferences' },
  settings: { title: 'Settings', subtitle: 'Runtime, endpoints & security' },
};

export function App() {
  const [activeSection, setActiveSection] = useState<NavSection>('assistant');
  const [appInfo, setAppInfo] = useState<AppInfo | null>(null);
  const [systemStatus, setSystemStatus] = useState<SystemStatusResponse | null>(null);
  const [backendStatus, setBackendStatus] = useState<ConnectionState>('disconnected');
  const [databaseStatus, setDatabaseStatus] = useState<ConnectionState>('disconnected');
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [actingTaskId, setActingTaskId] = useState<string | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [lastChecked, setLastChecked] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [persistedTasks, setPersistedTasks] = useState<AgentTaskRecord[]>([]);
  const [executionState, setExecutionState] = useState<ExecutionState | null>(null);
  const [browserStatus, setBrowserStatus] = useState<BrowserStatusResponse | null>(null);

  // Phase 4 — Voice state
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const cancelRecordingRef = useRef(false);
  const lastStateRef = useRef<{ api: ConnectionState; db: ConnectionState } | null>(null);

  const [activity, setActivity] = useState<ActivityEntry[]>([
    {
      id: makeId('init'),
      category: 'system',
      title: 'Workspace initialized',
      detail: 'NOVA AI Phase 4 desktop shell loaded.',
      severity: 'info',
      timestamp: formatTime(),
    },
  ]);

  const pushActivity = useCallback((entry: Omit<ActivityEntry, 'id' | 'timestamp'>) => {
    setActivity((prev) => [{ ...entry, id: makeId('act'), timestamp: formatTime() }, ...prev].slice(0, 80));
  }, []);

  const refreshTaskHistory = useCallback(async () => {
    try {
      const items = await fetchAgentTasks();
      setPersistedTasks(items);
    } catch {
      // Non-fatal while offline
    }
  }, []);

  const checkConnections = useCallback(
    async (manual = false) => {
      setIsRefreshing(true);
      try {
        await fetchHealth();
        const status = await fetchSystemStatus();

        const nextApi: ConnectionState = 'connected';
        const nextDb: ConnectionState = status.database.status;

        setBackendStatus(nextApi);
        setDatabaseStatus(nextDb);
        setSystemStatus(status);
        setLastChecked(formatTime());

        if (nextDb === 'connected') {
          void refreshTaskHistory();
          void fetchVoiceStatus()
            .then((vs) => {
              setIsMuted(vs.tts.is_muted);
              setIsSpeaking(vs.tts.is_speaking);
            })
            .catch(() => undefined);
          void fetchBrowserStatus()
            .then(setBrowserStatus)
            .catch(() => undefined);
        }

        const prev = lastStateRef.current;
        if (manual || !prev || prev.api !== nextApi || prev.db !== nextDb) {
          pushActivity({
            category: nextDb === 'connected' ? 'database' : 'system',
            title:
              nextDb === 'connected'
                ? 'Backend and MongoDB connected'
                : 'Backend online — MongoDB unreachable',
            detail:
              nextDb === 'connected'
                ? `Connected to '${status.database.database}' (${status.database.latency_ms ?? 0}ms).`
                : status.database.error ?? 'Check that local MongoDB service is running.',
            severity: nextDb === 'connected' ? 'ok' : 'warn',
          });
        }
        lastStateRef.current = { api: nextApi, db: nextDb };
      } catch {
        setBackendStatus('disconnected');
        setDatabaseStatus('disconnected');
        setSystemStatus(null);
      } finally {
        setIsRefreshing(false);
      }
    },
    [pushActivity, refreshTaskHistory],
  );

  useEffect(() => {
    void getAppInfo().then(setAppInfo);
    void checkConnections(false);
  }, [checkConnections]);

  useEffect(() => {
    if (!autoRefresh) return;
    const timer = window.setInterval(() => {
      void checkConnections(false);
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [autoRefresh, checkConnections]);

  useEffect(() => {
    if (!isSending && !actingTaskId) return;
    const poller = window.setInterval(() => {
      void fetchExecutionState()
        .then(setExecutionState)
        .catch(() => undefined);
    }, 500);
    return () => window.clearInterval(poller);
  }, [isSending, actingTaskId]);

  useEffect(() => {
    if (!isSpeaking) return;
    const poller = window.setInterval(() => {
      void fetchVoiceStatus()
        .then((vs) => setIsSpeaking(vs.tts.is_speaking))
        .catch(() => setIsSpeaking(false));
    }, 600);
    return () => window.clearInterval(poller);
  }, [isSpeaking]);

  useEffect(() => {
    if (!isRecording) {
      setRecordingSeconds(0);
      return;
    }
    const timer = window.setInterval(() => {
      setRecordingSeconds((s) => s + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [isRecording]);

  const maybeSpeak = useCallback(
    async (text: string) => {
      if (isMuted || !text.trim()) return;
      try {
        const res = await speakText({ text });
        if (res.success && res.status === 'speaking') {
          setIsSpeaking(true);
        }
      } catch {
        // Non-fatal if audio output device is unavailable
      }
    },
    [isMuted],
  );

  const handleStopSpeaking = useCallback(async () => {
    try {
      await stopVoice();
      setIsSpeaking(false);
    } catch {
      setIsSpeaking(false);
    }
  }, []);

  const handleToggleMute = useCallback(async () => {
    const nextMuted = !isMuted;
    setIsMuted(nextMuted);
    if (nextMuted) {
      setIsSpeaking(false);
    }
    try {
      await stopVoice({ muted: nextMuted });
      pushActivity({
        category: 'settings',
        title: nextMuted ? 'Speech muted' : 'Speech unmuted',
        detail: nextMuted ? 'NOVA will reply in text only.' : 'NOVA will speak responses.',
        severity: 'info',
      });
    } catch {
      // Keep local toggle
    }
  }, [isMuted, pushActivity]);

  const handleSendMessage = useCallback(
    async (content: string, options?: { inputMode?: 'text' | 'voice'; confidence?: number }) => {
      const normalized = content.trim().toLowerCase().replace(/[.,!?]/g, '');
      if (normalized === 'stop speaking' || normalized === 'quiet' || normalized === 'be quiet') {
        await handleStopSpeaking();
        setMessages((prev) => [
          ...prev,
          {
            id: makeId('msg'),
            role: 'user',
            content,
            timestamp: formatTime(),
            inputMode: options?.inputMode ?? 'text',
            confidence: options?.confidence,
          },
          {
            id: makeId('msg'),
            role: 'assistant',
            content: 'Stopped speaking.',
            timestamp: formatTime(),
          },
        ]);
        return;
      }

      const userMsg: ChatMessage = {
        id: makeId('msg'),
        role: 'user',
        content,
        timestamp: formatTime(),
        inputMode: options?.inputMode ?? 'text',
        confidence: options?.confidence,
      };
      setMessages((prev) => [...prev, userMsg]);
      setIsSending(true);

      const idempotencyKey = makeId('req');
      hudSounds.commandSent(isMuted);
      try {
        const task = await sendAgentMessage({
          message: content,
          idempotency_key: idempotencyKey,
          input_mode: options?.inputMode ?? 'text',
          stt_confidence: options?.confidence,
        });
        const replyMsg: ChatMessage = {
          id: makeId('msg'),
          role: 'assistant',
          content: task.response,
          timestamp: formatTime(),
          task,
        };
        setMessages((prev) => [...prev, replyMsg]);
        if (task.status === 'completed' || task.status === 'answered') hudSounds.success(isMuted);
        else if (task.status === 'pending_confirmation') hudSounds.warning(isMuted);
        else hudSounds.error(isMuted);
        pushActivity({
          category: 'command',
          title: `${task.intent.intent} (${task.status})`,
          detail: content,
          severity:
            task.status === 'blocked' || task.status === 'failed'
              ? 'err'
              : task.status === 'pending_confirmation'
                ? 'warn'
                : 'ok',
        });
        void refreshTaskHistory();
        void maybeSpeak(task.response);
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Unable to reach NOVA AI backend.';
        setMessages((prev) => [
          ...prev,
          {
            id: makeId('msg'),
            role: 'assistant',
            content: message,
            timestamp: formatTime(),
            error: true,
          },
        ]);
        pushActivity({
          category: 'command',
          title: 'Command request failed',
          detail: message,
          severity: 'err',
        });
      } finally {
        setIsSending(false);
      }
    },
    [handleStopSpeaking, maybeSpeak, pushActivity, refreshTaskHistory],
  );

  const cleanupMedia = useCallback(() => {
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    mediaStreamRef.current = null;
    mediaRecorderRef.current = null;
    audioChunksRef.current = [];
  }, []);

  const handleStartRecording = useCallback(async () => {
    setVoiceError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setVoiceError('Microphone API is unavailable in this environment.');
      return;
    }
    try {
      await handleStopSpeaking();
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      mediaStreamRef.current = stream;
      audioChunksRef.current = [];
      cancelRecordingRef.current = false;

      const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : 'audio/webm';
      const recorder = new MediaRecorder(stream, { mimeType });
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) {
          audioChunksRef.current.push(ev.data);
        }
      };

      recorder.onstop = async () => {
        const cancelled = cancelRecordingRef.current;
        const chunks = [...audioChunksRef.current];
        const type = recorder.mimeType || 'audio/webm';
        cleanupMedia();
        setIsRecording(false);

        if (cancelled || chunks.length === 0) {
          return;
        }

        const blob = new Blob(chunks, { type });
        setIsTranscribing(true);
        try {
          const stt = await transcribeAudioBlob(blob);
          if (!stt.success || !stt.text.trim()) {
            setVoiceError(stt.error || 'No speech detected. Try again.');
            return;
          }
          setVoiceError(null);
          await handleSendMessage(stt.text.trim(), {
            inputMode: 'voice',
            confidence: stt.confidence,
          });
        } catch (err) {
          setVoiceError(err instanceof Error ? err.message : 'Transcription failed.');
        } finally {
          setIsTranscribing(false);
        }
      };

      recorder.start();
      hudSounds.listenStart(isMuted);
      setIsRecording(true);
    } catch {
      cleanupMedia();
      setIsRecording(false);
      setVoiceError('Microphone access denied or no microphone device found.');
    }
  }, [cleanupMedia, handleSendMessage, handleStopSpeaking]);

  const handleStopRecording = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      cancelRecordingRef.current = false;
      mediaRecorderRef.current.stop();
    }
  }, []);

  const handleCancelRecording = useCallback(() => {
    cancelRecordingRef.current = true;
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    } else {
      cleanupMedia();
      setIsRecording(false);
    }
  }, [cleanupMedia]);

  const handleUploadFile = useCallback(
    async (file: File) => {
      setMessages((prev) => [
        ...prev,
        {
          id: makeId('msg'),
          role: 'user',
          content: `Summarize ${file.name} (${(file.size / 1024).toFixed(0)} KB)`,
          timestamp: formatTime(),
        },
      ]);
      setIsSending(true);
      hudSounds.commandSent(isMuted);
      try {
        const res = await summarizeUploadedFile(file);
        const bullets =
          Array.isArray(res.key_points) && res.key_points.length > 0
            ? `\n\nKey points:\n${res.key_points.map((pt: string) => `• ${pt}`).join('\n')}`
            : '';
        const text = `${res.summary}${bullets}`;
        setMessages((prev) => [
          ...prev,
          {
            id: makeId('msg'),
            role: 'assistant',
            content: text,
            timestamp: formatTime(),
          },
        ]);
        hudSounds.success(isMuted);
        pushActivity({
          category: 'command',
          title: 'Document summarized',
          detail: `${res.filename} (${res.text_length} chars extracted)`,
          severity: 'ok',
        });
        void maybeSpeak(res.summary);
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Unable to summarize file.';
        setMessages((prev) => [
          ...prev,
          {
            id: makeId('msg'),
            role: 'assistant',
            content: msg,
            timestamp: formatTime(),
            error: true,
          },
        ]);
        hudSounds.error(isMuted);
      } finally {
        setIsSending(false);
      }
    },
    [isMuted, maybeSpeak, pushActivity],
  );

  const handleApproveTask = useCallback(
    async (taskId: string) => {
      setActingTaskId(taskId);
      try {
        const updated = await approveAgentTask(taskId);
        setMessages((prev) =>
          prev.map((m) =>
            m.task?.task_id === taskId ? { ...m, content: updated.response, task: updated } : m,
          ),
        );
        void refreshTaskHistory();
        void maybeSpeak(updated.response);
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Approval failed.';
        pushActivity({ category: 'command', title: 'Approval error', detail: message, severity: 'err' });
      } finally {
        setActingTaskId(null);
      }
    },
    [maybeSpeak, pushActivity, refreshTaskHistory],
  );

  const handleRejectTask = useCallback(
    async (taskId: string) => {
      setActingTaskId(taskId);
      try {
        const updated = await rejectAgentTask(taskId);
        setMessages((prev) =>
          prev.map((m) =>
            m.task?.task_id === taskId ? { ...m, content: updated.response, task: updated } : m,
          ),
        );
        void refreshTaskHistory();
        void maybeSpeak('Task cancelled.');
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Rejection failed.';
        pushActivity({ category: 'command', title: 'Rejection error', detail: message, severity: 'err' });
      } finally {
        setActingTaskId(null);
      }
    },
    [maybeSpeak, pushActivity, refreshTaskHistory],
  );

  const handleStopAgent = useCallback(async () => {
    try {
      const next = await stopAgent();
      setExecutionState(next);
      pushActivity({
        category: 'system',
        title: 'Emergency Stop Agent triggered',
        detail: 'Upcoming tool steps will be cancelled.',
        severity: 'warn',
      });
    } catch {
      // Non-fatal
    }
  }, [pushActivity]);

  const handleToggleAutoRefresh = useCallback(() => {
    setAutoRefresh((prev) => {
      const next = !prev;
      pushActivity({
        category: 'settings',
        title: next ? 'Auto-refresh enabled' : 'Auto-refresh paused',
        detail: next ? 'Polling every 10 seconds.' : 'Use Refresh to check status manually.',
        severity: 'info',
      });
      return next;
    });
  }, [pushActivity]);

  const agentState: AgentState =
    backendStatus === 'connected' && databaseStatus === 'connected'
      ? 'standby'
      : backendStatus === 'connected'
        ? 'degraded'
        : 'offline';

  const meta = SECTION_META[activeSection];

  return (
    <div className={styles.shell}>
      <Sidebar
        activeSection={activeSection}
        onSelectSection={setActiveSection}
        onNewConversation={() => {
          setMessages([]);
          setActiveSection('assistant');
        }}
        agentState={agentState}
        backendStatus={backendStatus}
        databaseStatus={databaseStatus}
      />

      <main className={styles.workspace}>
        <StatusBar
          title={meta.title}
          subtitle={meta.subtitle}
          backendStatus={backendStatus}
          databaseStatus={databaseStatus}
          latencyMs={systemStatus?.database.latency_ms ?? null}
          executionState={executionState}
          isRefreshing={isRefreshing}
          onRefresh={() => void checkConnections(true)}
          onStopAgent={() => void handleStopAgent()}
        />

        <div className={styles.content}>
          {activeSection === 'assistant' && (
            <ConversationArea
              messages={messages}
              onSendMessage={(msg) => void handleSendMessage(msg)}
              onUploadFile={(file) => void handleUploadFile(file)}
              onApproveTask={(id) => void handleApproveTask(id)}
              onRejectTask={(id) => void handleRejectTask(id)}
              onStartRecording={() => void handleStartRecording()}
              onStopRecording={handleStopRecording}
              onCancelRecording={handleCancelRecording}
              onToggleMute={() => void handleToggleMute()}
              onStopSpeaking={() => void handleStopSpeaking()}
              isSending={isSending}
              isRecording={isRecording}
              isTranscribing={isTranscribing}
              isSpeaking={isSpeaking}
              isMuted={isMuted}
              recordingSeconds={recordingSeconds}
              voiceError={voiceError}
              actingTaskId={actingTaskId}
              browserStatus={browserStatus}
              backendStatus={backendStatus}
              databaseStatus={databaseStatus}
            />
          )}
          {activeSection === 'activity' && (
            <ActivityHistory entries={activity} tasks={persistedTasks} />
          )}
          {activeSection === 'memory' && <MemoryPanel />}
          {activeSection === 'settings' && (
            <SettingsPanel
              appInfo={appInfo}
              systemStatus={systemStatus}
              autoRefresh={autoRefresh}
              onToggleAutoRefresh={handleToggleAutoRefresh}
              lastChecked={lastChecked}
            />
          )}
        </div>
      </main>
    </div>
  );
}
