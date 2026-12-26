import type {
  AgentChatRequest,
  AgentChatResponse,
  AgentTaskRecord,
  AppInfo,
  BrowserStatusResponse,
  BrowserTabInfo,
  ConnectionState,
  DatabaseStatus,
  ExecutionState,
  HealthResponse,
  IntentType,
  ParsedIntent,
  PlannedStep,
  RiskLevel,
  StepExecutionResult,
  SystemStatusResponse,
  TaskPlan,
  TaskStatus,
  ToolInfo,
  VoiceSpeakRequest,
  VoiceSpeakResponse,
  VoiceStatusResponse,
  VoiceStopRequest,
  VoiceTranscribeResponse,
} from '../../../../../shared/contracts';

export type {
  AgentChatRequest,
  AgentChatResponse,
  AgentTaskRecord,
  AppInfo,
  BrowserStatusResponse,
  BrowserTabInfo,
  ConnectionState,
  DatabaseStatus,
  ExecutionState,
  HealthResponse,
  IntentType,
  ParsedIntent,
  PlannedStep,
  RiskLevel,
  StepExecutionResult,
  SystemStatusResponse,
  TaskPlan,
  TaskStatus,
  ToolInfo,
  VoiceSpeakRequest,
  VoiceSpeakResponse,
  VoiceStatusResponse,
  VoiceStopRequest,
  VoiceTranscribeResponse,
};

export type NavSection = 'assistant' | 'activity' | 'memory' | 'settings';

export type AgentState = 'standby' | 'degraded' | 'offline';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  task?: AgentChatResponse;
  error?: boolean;
  inputMode?: 'text' | 'voice';
  confidence?: number;
}

export interface ActivityEntry {
  id: string;
  category: 'system' | 'database' | 'command' | 'settings';
  title: string;
  detail: string;
  severity: 'ok' | 'warn' | 'err' | 'info';
  timestamp: string;
}

export interface SystemSnapshot {
  metrics: {
    os: string;
    windows_version: string;
    processor: string;
    cpu_percent: number;
    cpu_count: number;
    memory_percent: number;
    memory_used_gb: number;
    memory_total_gb: number;
    disk_percent: number;
    disk_free_gb: number;
    disk_total_gb: number;
    battery_percent: number | null;
    power_plugged: boolean | null;
    network_connected: boolean;
    local_datetime: string;
  };
  active_windows: { title: string; is_minimized: boolean; is_maximized: boolean; is_active: boolean }[];
  settings_pages: string[];
}

export interface NovaBridgeAPI {
  getAppInfo: () => Promise<AppInfo>;
  getHealth: () => Promise<HealthResponse>;
  getSystemStatus: () => Promise<SystemStatusResponse>;
  sendAgentMessage: (payload: AgentChatRequest) => Promise<AgentChatResponse>;
  approveAgentTask: (taskId: string) => Promise<AgentChatResponse>;
  rejectAgentTask: (taskId: string) => Promise<AgentChatResponse>;
  getAgentTasks: () => Promise<AgentTaskRecord[]>;
  getAgentTools: () => Promise<ToolInfo[]>;
  stopAgent: () => Promise<ExecutionState>;
  getExecutionState: () => Promise<ExecutionState>;
  transcribeAudio: (payload: {
    audioBuffer: ArrayBuffer | Uint8Array;
    mimeType: string;
    filename: string;
  }) => Promise<VoiceTranscribeResponse>;
  speakText: (payload: VoiceSpeakRequest) => Promise<VoiceSpeakResponse>;
  getVoiceStatus: () => Promise<VoiceStatusResponse>;
  stopVoice: (payload?: VoiceStopRequest) => Promise<VoiceStatusResponse>;
  getBrowserStatus: () => Promise<BrowserStatusResponse>;
  getSystemSnapshot: () => Promise<SystemSnapshot>;
  summarizeFile: (payload: {
    fileBuffer: ArrayBuffer | Uint8Array;
    mimeType: string;
    filename: string;
  }) => Promise<{
    success: boolean;
    filename: string;
    extension: string;
    size_bytes: number;
    text_length: number;
    truncated: boolean;
    meta: Record<string, unknown>;
    summary: string;
    key_points: string[];
  }>;
  restoreMainWindow: () => Promise<{ restored: boolean }>;
  enterMiniMode: () => Promise<{ mini: boolean }>;
}

declare global {
  interface Window {
    novaAPI?: NovaBridgeAPI;
  }
}
