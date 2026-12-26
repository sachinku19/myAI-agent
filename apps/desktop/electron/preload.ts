import { contextBridge, ipcRenderer } from 'electron';

const ALLOWED_CHANNELS = {
  GET_APP_INFO: 'nova:get-app-info',
  GET_HEALTH: 'nova:get-health',
  GET_SYSTEM_STATUS: 'nova:get-system-status',
  AGENT_CHAT: 'nova:agent-chat',
  AGENT_APPROVE: 'nova:agent-approve',
  AGENT_REJECT: 'nova:agent-reject',
  AGENT_TASKS: 'nova:agent-tasks',
  AGENT_TOOLS: 'nova:agent-tools',
  AGENT_STOP: 'nova:agent-stop',
  AGENT_EXECUTION_STATE: 'nova:agent-execution-state',
  VOICE_TRANSCRIBE: 'nova:voice-transcribe',
  VOICE_SPEAK: 'nova:voice-speak',
  VOICE_STATUS: 'nova:voice-status',
  VOICE_STOP: 'nova:voice-stop',
  BROWSER_STATUS: 'nova:browser-status',
  SYSTEM_SNAPSHOT: 'nova:system-snapshot',
  FILE_SUMMARIZE: 'nova:file-summarize',
  RESTORE_MAIN: 'nova:restore-main',
  ENTER_MINI: 'nova:enter-mini',
} as const;

contextBridge.exposeInMainWorld('novaAPI', {
  getAppInfo: () => ipcRenderer.invoke(ALLOWED_CHANNELS.GET_APP_INFO),
  getHealth: () => ipcRenderer.invoke(ALLOWED_CHANNELS.GET_HEALTH),
  getSystemStatus: () => ipcRenderer.invoke(ALLOWED_CHANNELS.GET_SYSTEM_STATUS),
  sendAgentMessage: (payload: {
    message: string;
    idempotency_key?: string;
    input_mode?: 'text' | 'voice';
    stt_confidence?: number;
  }) => ipcRenderer.invoke(ALLOWED_CHANNELS.AGENT_CHAT, payload),
  approveAgentTask: (taskId: string) => ipcRenderer.invoke(ALLOWED_CHANNELS.AGENT_APPROVE, taskId),
  rejectAgentTask: (taskId: string) => ipcRenderer.invoke(ALLOWED_CHANNELS.AGENT_REJECT, taskId),
  getAgentTasks: () => ipcRenderer.invoke(ALLOWED_CHANNELS.AGENT_TASKS),
  getAgentTools: () => ipcRenderer.invoke(ALLOWED_CHANNELS.AGENT_TOOLS),
  stopAgent: () => ipcRenderer.invoke(ALLOWED_CHANNELS.AGENT_STOP),
  getExecutionState: () => ipcRenderer.invoke(ALLOWED_CHANNELS.AGENT_EXECUTION_STATE),
  transcribeAudio: (payload: { audioBuffer: ArrayBuffer | Uint8Array; mimeType: string; filename: string }) =>
    ipcRenderer.invoke(ALLOWED_CHANNELS.VOICE_TRANSCRIBE, payload),
  speakText: (payload: { text: string; rate?: number; volume?: number }) =>
    ipcRenderer.invoke(ALLOWED_CHANNELS.VOICE_SPEAK, payload),
  getVoiceStatus: () => ipcRenderer.invoke(ALLOWED_CHANNELS.VOICE_STATUS),
  stopVoice: (payload?: { muted?: boolean; rate?: number; volume?: number }) =>
    ipcRenderer.invoke(ALLOWED_CHANNELS.VOICE_STOP, payload),
  getBrowserStatus: () => ipcRenderer.invoke(ALLOWED_CHANNELS.BROWSER_STATUS),
  getSystemSnapshot: () => ipcRenderer.invoke(ALLOWED_CHANNELS.SYSTEM_SNAPSHOT),
  summarizeFile: (payload: { fileBuffer: ArrayBuffer | Uint8Array; mimeType: string; filename: string }) =>
    ipcRenderer.invoke(ALLOWED_CHANNELS.FILE_SUMMARIZE, payload),
  restoreMainWindow: () => ipcRenderer.invoke(ALLOWED_CHANNELS.RESTORE_MAIN),
  enterMiniMode: () => ipcRenderer.invoke(ALLOWED_CHANNELS.ENTER_MINI),
});
