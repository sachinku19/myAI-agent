import { app, ipcMain, type IpcMainInvokeEvent } from 'electron';

export const BACKEND_BASE_URL = 'http://127.0.0.1:8000';
const REQUEST_TIMEOUT_MS = 25000;
const TASK_ID_PATTERN = /^task_[a-f0-9]{12}$/;

export const ALLOWED_CHANNELS = {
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
} as const;

const APPROVED_GET_ENDPOINTS = new Set([
  '/health',
  '/api/v1/system/status',
  '/api/v1/agent/tasks',
  '/api/v1/agent/tools',
]);

function assertTrustedSender(event: IpcMainInvokeEvent): void {
  const senderUrl = event.senderFrame?.url ?? '';
  const isLocalFile = senderUrl.startsWith('file://');
  const isLocalDev =
    senderUrl.startsWith('http://127.0.0.1:5173') || senderUrl.startsWith('http://localhost:5173');

  if (!isLocalFile && !isLocalDev) {
    throw new Error('Blocked IPC call from untrusted renderer origin.');
  }
}

function assertNoUnexpectedArgs(args: unknown[]): void {
  if (args.length > 0) {
    throw new Error('Unexpected IPC arguments rejected.');
  }
}

function validateTaskId(taskId: unknown): string {
  if (typeof taskId !== 'string' || !TASK_ID_PATTERN.test(taskId)) {
    throw new Error('Invalid task identifier.');
  }
  return taskId;
}

async function requestBackend(
  endpointPath: string,
  method: 'GET' | 'POST',
  body?: Record<string, unknown>,
): Promise<unknown> {
  const targetUrl = new URL(endpointPath, BACKEND_BASE_URL);
  if (targetUrl.origin !== BACKEND_BASE_URL) {
    throw new Error('Blocked non-local backend request.');
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(targetUrl.toString(), {
      method,
      headers: {
        Accept: 'application/json',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    const data = await response.json().catch(() => null);
    if (!response.ok) {
      const errMsg =
        data && typeof data === 'object' && 'error' in data && data.error && typeof data.error === 'object' && 'message' in data.error
          ? String((data.error as { message: unknown }).message)
          : `Backend responded with HTTP ${response.status}`;
      throw new Error(errMsg);
    }

    return data;
  } finally {
    clearTimeout(timer);
  }
}

export function registerIpcHandlers(): void {
  ipcMain.handle(ALLOWED_CHANNELS.GET_APP_INFO, (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);

    return {
      name: 'NOVA AI',
      version: app.getVersion(),
      platform: process.platform,
      electronVersion: `Electron ${process.versions.electron}`,
      backendBaseUrl: BACKEND_BASE_URL,
    };
  });

  ipcMain.handle(ALLOWED_CHANNELS.GET_HEALTH, async (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);
    if (!APPROVED_GET_ENDPOINTS.has('/health')) throw new Error('Unapproved endpoint.');
    return requestBackend('/health', 'GET');
  });

  ipcMain.handle(ALLOWED_CHANNELS.GET_SYSTEM_STATUS, async (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);
    return requestBackend('/api/v1/system/status', 'GET');
  });

  ipcMain.handle(ALLOWED_CHANNELS.AGENT_CHAT, async (event, payload: unknown) => {
    assertTrustedSender(event);
    if (!payload || typeof payload !== 'object') {
      throw new Error('Invalid chat payload.');
    }
    const { message, idempotency_key, input_mode, stt_confidence } = payload as {
      message?: unknown;
      idempotency_key?: unknown;
      input_mode?: unknown;
      stt_confidence?: unknown;
    };
    if (typeof message !== 'string' || !message.trim() || message.length > 1000) {
      throw new Error('Message must be a non-empty string up to 1000 characters.');
    }
    const cleanBody: Record<string, unknown> = { message: message.trim() };
    if (typeof idempotency_key === 'string' && idempotency_key.length >= 4 && idempotency_key.length <= 128) {
      cleanBody.idempotency_key = idempotency_key;
    }
    if (input_mode === 'voice' || input_mode === 'text') {
      cleanBody.input_mode = input_mode;
    }
    if (typeof stt_confidence === 'number' && stt_confidence >= 0 && stt_confidence <= 1) {
      cleanBody.stt_confidence = stt_confidence;
    }
    return requestBackend('/api/v1/agent/chat', 'POST', cleanBody);
  });

  ipcMain.handle(ALLOWED_CHANNELS.AGENT_APPROVE, async (event, taskId: unknown) => {
    assertTrustedSender(event);
    const validId = validateTaskId(taskId);
    return requestBackend(`/api/v1/agent/tasks/${validId}/approve`, 'POST');
  });

  ipcMain.handle(ALLOWED_CHANNELS.AGENT_REJECT, async (event, taskId: unknown) => {
    assertTrustedSender(event);
    const validId = validateTaskId(taskId);
    return requestBackend(`/api/v1/agent/tasks/${validId}/reject`, 'POST');
  });

  ipcMain.handle(ALLOWED_CHANNELS.AGENT_TASKS, async (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);
    return requestBackend('/api/v1/agent/tasks', 'GET');
  });

  ipcMain.handle(ALLOWED_CHANNELS.AGENT_TOOLS, async (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);
    return requestBackend('/api/v1/agent/tools', 'GET');
  });

  ipcMain.handle(ALLOWED_CHANNELS.AGENT_STOP, async (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);
    return requestBackend('/api/v1/agent/stop', 'POST');
  });

  ipcMain.handle(ALLOWED_CHANNELS.AGENT_EXECUTION_STATE, async (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);
    return requestBackend('/api/v1/agent/execution/state', 'GET');
  });

  ipcMain.handle(ALLOWED_CHANNELS.VOICE_TRANSCRIBE, async (event, payload: unknown) => {
    assertTrustedSender(event);
    if (!payload || typeof payload !== 'object') {
      throw new Error('Invalid audio payload.');
    }
    const { audioBuffer, mimeType, filename } = payload as {
      audioBuffer?: unknown;
      mimeType?: unknown;
      filename?: unknown;
    };
    if (!(audioBuffer instanceof Uint8Array) && !(audioBuffer instanceof ArrayBuffer)) {
      throw new Error('Audio buffer must be binary data.');
    }
    const bytes = audioBuffer instanceof Uint8Array ? audioBuffer : new Uint8Array(audioBuffer);
    if (bytes.byteLength > 15 * 1024 * 1024) {
      throw new Error('Audio recording exceeds 15 MB limit.');
    }

    const form = new FormData();
    const safeType = typeof mimeType === 'string' && mimeType.startsWith('audio/') ? mimeType : 'audio/webm';
    const safeName = typeof filename === 'string' && filename.length < 80 ? filename : 'recording.webm';
    const blob = new Blob([Buffer.from(bytes)], { type: safeType });
    form.append('audio', blob, safeName);

    const targetUrl = new URL('/api/v1/voice/transcribe', BACKEND_BASE_URL);
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 60000);
    try {
      const response = await fetch(targetUrl.toString(), {
        method: 'POST',
        body: form,
        signal: controller.signal,
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) {
        throw new Error(`Transcription failed (HTTP ${response.status}).`);
      }
      return data;
    } finally {
      clearTimeout(timer);
    }
  });

  ipcMain.handle(ALLOWED_CHANNELS.VOICE_SPEAK, async (event, payload: unknown) => {
    assertTrustedSender(event);
    if (!payload || typeof payload !== 'object') {
      throw new Error('Invalid speak payload.');
    }
    const { text, rate, volume } = payload as {
      text?: unknown;
      rate?: unknown;
      volume?: unknown;
    };
    if (typeof text !== 'string' || !text.trim() || text.length > 2000) {
      throw new Error('Speak text must be a non-empty string up to 2000 characters.');
    }
    const body: Record<string, unknown> = { text: text.trim() };
    if (typeof rate === 'number') body.rate = Math.max(-10, Math.min(10, Math.round(rate)));
    if (typeof volume === 'number') body.volume = Math.max(0, Math.min(100, Math.round(volume)));
    return requestBackend('/api/v1/voice/speak', 'POST', body);
  });

  ipcMain.handle(ALLOWED_CHANNELS.VOICE_STATUS, async (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);
    return requestBackend('/api/v1/voice/status', 'GET');
  });

  ipcMain.handle(ALLOWED_CHANNELS.VOICE_STOP, async (event, payload?: unknown) => {
    assertTrustedSender(event);
    const body: Record<string, unknown> = {};
    if (payload && typeof payload === 'object') {
      const { muted, rate, volume } = payload as {
        muted?: unknown;
        rate?: unknown;
        volume?: unknown;
      };
      if (typeof muted === 'boolean') body.muted = muted;
      if (typeof rate === 'number') body.rate = Math.max(-10, Math.min(10, Math.round(rate)));
      if (typeof volume === 'number') body.volume = Math.max(0, Math.min(100, Math.round(volume)));
    }
    return requestBackend('/api/v1/voice/stop', 'POST', body);
  });

  ipcMain.handle(ALLOWED_CHANNELS.BROWSER_STATUS, async (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);
    return requestBackend('/api/v1/browser/status', 'GET');
  });

  ipcMain.handle(ALLOWED_CHANNELS.SYSTEM_SNAPSHOT, async (event, ...args: unknown[]) => {
    assertTrustedSender(event);
    assertNoUnexpectedArgs(args);
    return requestBackend('/api/v1/system/snapshot', 'GET');
  });

  ipcMain.handle(ALLOWED_CHANNELS.FILE_SUMMARIZE, async (event, payload: unknown) => {
    assertTrustedSender(event);
    if (!payload || typeof payload !== 'object') {
      throw new Error('Invalid file payload.');
    }
    const { fileBuffer, mimeType, filename } = payload as {
      fileBuffer?: unknown;
      mimeType?: unknown;
      filename?: unknown;
    };
    if (!(fileBuffer instanceof Uint8Array) && !(fileBuffer instanceof ArrayBuffer)) {
      throw new Error('File buffer must be binary data.');
    }
    const bytes = fileBuffer instanceof Uint8Array ? fileBuffer : new Uint8Array(fileBuffer);
    if (bytes.byteLength > 15 * 1024 * 1024) {
      throw new Error('File exceeds 15 MB limit.');
    }

    const form = new FormData();
    const safeName = typeof filename === 'string' && filename.length < 160 ? filename : 'document.pdf';
    const safeType = typeof mimeType === 'string' && mimeType ? mimeType : 'application/pdf';
    form.append('file', new Blob([Buffer.from(bytes)], { type: safeType }), safeName);

    const targetUrl = new URL('/api/v1/files/summarize', BACKEND_BASE_URL);
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 45000);
    try {
      const response = await fetch(targetUrl.toString(), {
        method: 'POST',
        body: form,
        signal: controller.signal,
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) {
        const msg =
          data && typeof data === 'object' && 'error' in data && data.error && typeof data.error === 'object' && 'message' in data.error
            ? String((data.error as { message: unknown }).message)
            : `Document summarization failed (HTTP ${response.status}).`;
        throw new Error(msg);
      }
      return data;
    } finally {
      clearTimeout(timer);
    }
  });
}
