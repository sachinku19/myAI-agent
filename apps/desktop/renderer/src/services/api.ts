import type {
  AgentChatRequest,
  AgentChatResponse,
  AgentTaskRecord,
  AppInfo,
  BrowserStatusResponse,
  ExecutionState,
  HealthResponse,
  SystemSnapshot,
  SystemStatusResponse,
  ToolInfo,
  VoiceSpeakRequest,
  VoiceSpeakResponse,
  VoiceStatusResponse,
  VoiceStopRequest,
  VoiceTranscribeResponse,
} from '../types/nova';

const DEFAULT_BACKEND_URL = 'http://127.0.0.1:8000';
const REQUEST_TIMEOUT_MS = 25000;

async function fetchJson<T>(
  url: string,
  options: { method?: 'GET' | 'POST'; body?: unknown } = {},
): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(url, {
      method: options.method ?? 'GET',
      headers: {
        Accept: 'application/json',
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      },
      body: options.body ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });

    const data = await response.json().catch(() => null);
    if (!response.ok) {
      const apiMsg =
        data &&
        typeof data === 'object' &&
        'error' in data &&
        data.error &&
        typeof data.error === 'object' &&
        'message' in data.error
          ? String((data.error as { message: unknown }).message)
          : `HTTP ${response.status}`;
      throw new Error(apiMsg);
    }

    return data as T;
  } finally {
    window.clearTimeout(timer);
  }
}

export const isElectronRuntime = (): boolean => Boolean(window.novaAPI);

export async function getAppInfo(): Promise<AppInfo> {
  if (window.novaAPI) {
    return window.novaAPI.getAppInfo();
  }

  return {
    name: 'NOVA AI',
    version: '0.1.0',
    platform: navigator.platform || 'browser',
    electronVersion: 'Browser preview',
    backendBaseUrl: DEFAULT_BACKEND_URL,
  };
}

export async function fetchHealth(): Promise<HealthResponse> {
  if (window.novaAPI) {
    return window.novaAPI.getHealth();
  }
  return fetchJson<HealthResponse>(`${DEFAULT_BACKEND_URL}/health`);
}

export async function fetchSystemStatus(): Promise<SystemStatusResponse> {
  if (window.novaAPI) {
    return window.novaAPI.getSystemStatus();
  }
  return fetchJson<SystemStatusResponse>(`${DEFAULT_BACKEND_URL}/api/v1/system/status`);
}

export async function sendAgentMessage(payload: AgentChatRequest): Promise<AgentChatResponse> {
  if (window.novaAPI) {
    return window.novaAPI.sendAgentMessage(payload);
  }
  return fetchJson<AgentChatResponse>(`${DEFAULT_BACKEND_URL}/api/v1/agent/chat`, {
    method: 'POST',
    body: payload,
  });
}

export async function approveAgentTask(taskId: string): Promise<AgentChatResponse> {
  if (window.novaAPI) {
    return window.novaAPI.approveAgentTask(taskId);
  }
  return fetchJson<AgentChatResponse>(
    `${DEFAULT_BACKEND_URL}/api/v1/agent/tasks/${encodeURIComponent(taskId)}/approve`,
    { method: 'POST' },
  );
}

export async function rejectAgentTask(taskId: string): Promise<AgentChatResponse> {
  if (window.novaAPI) {
    return window.novaAPI.rejectAgentTask(taskId);
  }
  return fetchJson<AgentChatResponse>(
    `${DEFAULT_BACKEND_URL}/api/v1/agent/tasks/${encodeURIComponent(taskId)}/reject`,
    { method: 'POST' },
  );
}

export async function fetchAgentTasks(): Promise<AgentTaskRecord[]> {
  if (window.novaAPI) {
    return window.novaAPI.getAgentTasks();
  }
  return fetchJson<AgentTaskRecord[]>(`${DEFAULT_BACKEND_URL}/api/v1/agent/tasks`);
}

export async function fetchAgentTools(): Promise<ToolInfo[]> {
  if (window.novaAPI) {
    return window.novaAPI.getAgentTools();
  }
  return fetchJson<ToolInfo[]>(`${DEFAULT_BACKEND_URL}/api/v1/agent/tools`);
}

export async function stopAgent(): Promise<ExecutionState> {
  if (window.novaAPI) {
    return window.novaAPI.stopAgent();
  }
  return fetchJson<ExecutionState>(`${DEFAULT_BACKEND_URL}/api/v1/agent/stop`, { method: 'POST' });
}

export async function fetchExecutionState(): Promise<ExecutionState> {
  if (window.novaAPI) {
    return window.novaAPI.getExecutionState();
  }
  return fetchJson<ExecutionState>(`${DEFAULT_BACKEND_URL}/api/v1/agent/execution/state`);
}

export async function transcribeAudioBlob(blob: Blob): Promise<VoiceTranscribeResponse> {
  const mimeType = blob.type || 'audio/webm';
  const ext = mimeType.includes('wav') ? 'wav' : mimeType.includes('ogg') ? 'ogg' : 'webm';
  const filename = `recording.${ext}`;

  if (window.novaAPI) {
    const buffer = await blob.arrayBuffer();
    return window.novaAPI.transcribeAudio({
      audioBuffer: new Uint8Array(buffer),
      mimeType,
      filename,
    });
  }

  const form = new FormData();
  form.append('audio', blob, filename);
  const response = await fetch(`${DEFAULT_BACKEND_URL}/api/v1/voice/transcribe`, {
    method: 'POST',
    body: form,
  });
  if (!response.ok) {
    throw new Error(`Transcription failed (HTTP ${response.status}).`);
  }
  return (await response.json()) as VoiceTranscribeResponse;
}

export async function speakText(payload: VoiceSpeakRequest): Promise<VoiceSpeakResponse> {
  if (window.novaAPI) {
    return window.novaAPI.speakText(payload);
  }
  return fetchJson<VoiceSpeakResponse>(`${DEFAULT_BACKEND_URL}/api/v1/voice/speak`, {
    method: 'POST',
    body: payload,
  });
}

export async function fetchVoiceStatus(): Promise<VoiceStatusResponse> {
  if (window.novaAPI) {
    return window.novaAPI.getVoiceStatus();
  }
  return fetchJson<VoiceStatusResponse>(`${DEFAULT_BACKEND_URL}/api/v1/voice/status`);
}

export async function stopVoice(payload?: VoiceStopRequest): Promise<VoiceStatusResponse> {
  if (window.novaAPI) {
    return window.novaAPI.stopVoice(payload);
  }
  return fetchJson<VoiceStatusResponse>(`${DEFAULT_BACKEND_URL}/api/v1/voice/stop`, {
    method: 'POST',
    body: payload ?? {},
  });
}

export async function fetchBrowserStatus(): Promise<BrowserStatusResponse> {
  if (window.novaAPI) {
    return window.novaAPI.getBrowserStatus();
  }
  return fetchJson<BrowserStatusResponse>(`${DEFAULT_BACKEND_URL}/api/v1/browser/status`);
}

export async function fetchSystemSnapshot(): Promise<SystemSnapshot> {
  if (window.novaAPI) {
    return window.novaAPI.getSystemSnapshot();
  }
  return fetchJson<SystemSnapshot>(`${DEFAULT_BACKEND_URL}/api/v1/system/snapshot`);
}

export async function summarizeUploadedFile(file: File) {
  if (window.novaAPI) {
    const buffer = await file.arrayBuffer();
    return window.novaAPI.summarizeFile({
      fileBuffer: new Uint8Array(buffer),
      mimeType: file.type || 'application/pdf',
      filename: file.name,
    });
  }
  const form = new FormData();
  form.append('file', file, file.name);
  const res = await fetch(`${DEFAULT_BACKEND_URL}/api/v1/files/summarize`, {
    method: 'POST',
    body: form,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(data?.error?.message || `Failed to summarize file (HTTP ${res.status}).`);
  }
  return data;
}
