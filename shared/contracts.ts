export type ConnectionState = 'connected' | 'disconnected' | 'degraded';

export interface HealthResponse {
  status: 'ok' | 'degraded';
  service: string;
  version: string;
  timestamp: string;
}

export interface DatabaseStatus {
  status: ConnectionState;
  engine: 'mongodb';
  database: string;
  latency_ms: number | null;
  error: string | null;
}

export interface SystemStatusResponse {
  status: 'ok' | 'degraded';
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  uptime_seconds: number;
  python_version: string;
  platform: string;
  database: DatabaseStatus;
}

export interface AppInfo {
  name: string;
  version: string;
  platform: string;
  electronVersion: string;
  backendBaseUrl: string;
}

// Phase 2 — AI Brain & Agent Orchestrator contracts

export type IntentType =
  | 'OPEN_APPLICATION'
  | 'CLOSE_APPLICATION'
  | 'SEARCH_FILES'
  | 'OPEN_FOLDER'
  | 'BROWSER_SEARCH'
  | 'SYSTEM_INFORMATION'
  | 'SYSTEM_SETTINGS'
  | 'GENERAL_QUESTION'
  | 'MULTI_STEP_TASK'
  | 'UNSUPPORTED_ACTION';

export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH';

export type TaskStatus =
  | 'pending_confirmation'
  | 'running'
  | 'completed'
  | 'failed'
  | 'rejected'
  | 'blocked'
  | 'clarification_needed'
  | 'answered';

export type ConfirmationDecision = 'approved' | 'rejected' | null;

export interface ParsedIntent {
  intent: IntentType;
  confidence: number;
  summary: string;
  application: string | null;
  target: string | null;
  parameters: Record<string, unknown>;
  required_tools: string[];
  risk_level: RiskLevel;
  requires_confirmation: boolean;
  needs_clarification: boolean;
  clarification_question: string | null;
  unsupported_reason: string | null;
}

export interface PlannedStep {
  step_number: number;
  tool: string;
  arguments: Record<string, unknown>;
  description: string;
  risk_level: RiskLevel;
  requires_confirmation: boolean;
}

export interface TaskPlan {
  intent: IntentType;
  steps: PlannedStep[];
  risk_level: RiskLevel;
  requires_confirmation: boolean;
  reasoning: string;
}

export interface StepExecutionResult {
  step_number: number;
  tool: string;
  arguments: Record<string, unknown>;
  status: 'completed' | 'failed' | 'skipped';
  placeholder: boolean;
  verified: boolean;
  message: string;
  output: Record<string, unknown>;
  error: string | null;
}

export interface AgentChatRequest {
  message: string;
  idempotency_key?: string;
  input_mode?: 'text' | 'voice';
  stt_confidence?: number;
}

export interface AgentChatResponse {
  task_id: string;
  response: string;
  intent: ParsedIntent;
  plan: TaskPlan;
  status: TaskStatus;
  requires_confirmation: boolean;
  blocked_reason: string | null;
  results: StepExecutionResult[];
  created_at: string;
  updated_at: string;
}

export interface AgentTaskRecord {
  task_id: string;
  user_message: string;
  intent: ParsedIntent;
  plan: TaskPlan;
  status: TaskStatus;
  requires_confirmation: boolean;
  confirmation_decision: ConfirmationDecision;
  blocked_reason: string | null;
  response: string;
  results: StepExecutionResult[];
  created_at: string;
  updated_at: string;
}

export interface ToolInfo {
  name: string;
  description: string;
  risk_level: RiskLevel;
  requires_confirmation: boolean;
  placeholder: boolean;
  timeout_seconds?: number;
  parameters_schema: Record<string, unknown>;
}

export interface ExecutionState {
  is_running: boolean;
  stop_requested: boolean;
  current_tool: string | null;
  current_step: number | null;
  total_steps: number;
}

// Phase 4 — Voice Interaction Engine contracts

export interface VoiceTranscribeResponse {
  success: boolean;
  status: string;
  text: string;
  language: string;
  confidence: number;
  duration_seconds: number;
  error: string | null;
}

export interface VoiceSpeakRequest {
  text: string;
  rate?: number;
  volume?: number;
}

export interface VoiceSpeakResponse {
  success: boolean;
  status: string;
  spoken_text: string;
  error: string | null;
}

export interface VoiceStopRequest {
  muted?: boolean;
  rate?: number;
  volume?: number;
}

export interface VoiceStatusResponse {
  stt: {
    available: boolean;
    model: string;
    loaded: boolean;
    language: string;
    is_processing: boolean;
    last_error: string | null;
  };
  tts: {
    available: boolean;
    engine: string;
    is_speaking: boolean;
    is_muted: boolean;
    rate: number;
    volume: number;
    last_error: string | null;
  };
}

// Phase 5 — Browser Intelligence contracts

export interface BrowserTabInfo {
  index: number;
  title: string;
  url: string;
  is_active: boolean;
}

export interface BrowserStatusResponse {
  is_open: boolean;
  tab_count: number;
  active_tab: BrowserTabInfo | null;
  tabs: BrowserTabInfo[];
}
