import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import type {
  BrowserStatusResponse,
  ChatMessage,
  ConnectionState,
  TaskStatus,
} from '../../types/nova';
import { NovaCore, VoiceWaveform, type NovaCoreMode } from '../NovaCore/NovaCore';
import styles from './ConversationArea.module.css';

interface ConversationAreaProps {
  messages: ChatMessage[];
  onSendMessage: (content: string) => void;
  onUploadFile: (file: File) => void;
  onApproveTask: (taskId: string) => void;
  onRejectTask: (taskId: string) => void;
  onStartRecording: () => void;
  onStopRecording: () => void;
  onCancelRecording: () => void;
  onToggleMute: () => void;
  onStopSpeaking: () => void;
  isSending: boolean;
  isRecording: boolean;
  isTranscribing: boolean;
  isSpeaking: boolean;
  isMuted: boolean;
  recordingSeconds: number;
  voiceError: string | null;
  actingTaskId: string | null;
  browserStatus: BrowserStatusResponse | null;
  backendStatus: ConnectionState;
  databaseStatus: ConnectionState;
}

const QUICK_PROMPTS = [
  'Open Chrome',
  'System status',
  'Find the latest PDF in Downloads',
  'List open windows',
];

function statusPillClass(status: TaskStatus): string {
  if (status === 'completed' || status === 'answered') return styles.pillOk;
  if (status === 'pending_confirmation' || status === 'running' || status === 'clarification_needed') {
    return styles.pillWarn;
  }
  return styles.pillErr;
}

export function ConversationArea({
  messages,
  onSendMessage,
  onUploadFile,
  onApproveTask,
  onRejectTask,
  onStartRecording,
  onStopRecording,
  onCancelRecording,
  onToggleMute,
  onStopSpeaking,
  isSending,
  isRecording,
  isTranscribing,
  isSpeaking,
  isMuted,
  recordingSeconds,
  voiceError,
  actingTaskId,
  browserStatus,
}: ConversationAreaProps) {
  const [draft, setDraft] = useState('');
  const endRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, isSending]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 150)}px`;
  }, [draft]);

  const submit = () => {
    const trimmed = draft.trim();
    if (!trimmed || isSending) return;
    onSendMessage(trimmed);
    setDraft('');
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  };

  const coreMode: NovaCoreMode = isRecording
    ? 'listening'
    : isSending || isTranscribing
      ? 'thinking'
      : isSpeaking
        ? 'speaking'
        : 'idle';

  return (
    <div className={styles.container}>
      <div className={styles.messages}>
        {messages.length === 0 ? (
          <div className={styles.emptyState}>
            <NovaCore mode={coreMode} />
            <h2 className={styles.emptyTitle}>How can I help today?</h2>
            <p className={styles.emptyCopy}>
              Ask naturally by text or voice. Fast local commands execute instantly; external
              actions always pause for your explicit approval.
            </p>
            <div className={styles.quickGrid}>
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className={styles.quickChip}
                  onClick={() => onSendMessage(prompt)}
                >
                  <span>{prompt}</span>
                  <span className={styles.quickArrow}>→</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className={styles.messageList}>
            {messages.map((message) => {
              if (message.role === 'user') {
                return (
                  <div key={message.id} className={styles.userRow}>
                    <div className={styles.userBubble}>
                      {message.inputMode === 'voice' && (
                        <div className={styles.voiceMeta}>
                          Voice
                          {typeof message.confidence === 'number'
                            ? ` · ${Math.round(message.confidence * 100)}%`
                            : ''}
                        </div>
                      )}
                      {message.content}
                    </div>
                  </div>
                );
              }

              const task = message.task;
              const busy = Boolean(task && actingTaskId === task.task_id);
              return (
                <article key={message.id} className={styles.assistantRow}>
                  <NovaCore size="avatar" />
                  <div className={styles.assistantBody}>
                    <div className={styles.assistantHeader}>
                      <span className={styles.assistantName}>NOVA</span>
                      <time className={styles.msgTime}>{message.timestamp}</time>
                    </div>

                    <p className={`${styles.assistantText} ${message.error ? styles.errorText : ''}`}>
                      {message.content}
                    </p>

                    {task && (
                      <>
                        <div className={styles.metaRow}>
                          <span className={`${styles.pill} ${styles.pillIntent}`}>
                            {task.intent.intent.replace(/_/g, ' ')}
                          </span>
                          <span className={`${styles.pill} ${statusPillClass(task.status)}`}>
                            {task.status.replace(/_/g, ' ')}
                          </span>
                          <span className={styles.pill}>Risk {task.plan.risk_level}</span>
                        </div>

                        {task.plan.steps.length > 0 && (
                          <ul className={styles.timeline}>
                            {task.plan.steps.map((step) => {
                              const result = task.results.find(
                                (r) => r.step_number === step.step_number,
                              );
                              return (
                                <li key={step.step_number} className={styles.stepItem}>
                                  <div className={styles.stepTop}>
                                    <span className={styles.stepTool}>
                                      {step.step_number}. {step.tool}
                                    </span>
                                    <span>
                                      {result
                                        ? result.status
                                        : task.status === 'pending_confirmation'
                                          ? 'awaiting approval'
                                          : 'planned'}
                                    </span>
                                  </div>
                                  <div className={styles.stepArgs}>
                                    {JSON.stringify(step.arguments)}
                                  </div>
                                  {result && (
                                    <div className={styles.stepMsg}>{result.message}</div>
                                  )}
                                  {result &&
                                    Array.isArray(result.output?.sources) &&
                                    result.output.sources.length > 0 && (
                                      <div className={styles.sourcesList}>
                                        {(
                                          result.output.sources as { title?: string; url?: string }[]
                                        )
                                          .slice(0, 6)
                                          .map((src, i) => (
                                            <span key={`${src.url}-${i}`} className={styles.sourceRow}>
                                              ↗ {src.title || src.url}
                                            </span>
                                          ))}
                                      </div>
                                    )}
                                  {result &&
                                    Array.isArray(result.output?.files) &&
                                    result.output.files.length > 0 && (
                                      <div className={styles.fileList}>
                                        {(
                                          result.output.files as {
                                            name?: string;
                                            extension?: string;
                                            size_bytes?: number;
                                          }[]
                                        )
                                          .slice(0, 6)
                                          .map((file, i) => (
                                            <div key={`${file.name}-${i}`} className={styles.fileRow}>
                                              <span className={styles.fileName}>{file.name}</span>
                                              <span className={styles.fileMeta}>
                                                {(file.extension || '').toUpperCase().replace('.', '') || 'FILE'}
                                                {typeof file.size_bytes === 'number'
                                                  ? ` · ${(file.size_bytes / 1024).toFixed(0)} KB`
                                                  : ''}
                                              </span>
                                            </div>
                                          ))}
                                      </div>
                                    )}
                                  {result && typeof result.output?.preview_data_url === 'string' && (
                                    <img
                                      src={result.output.preview_data_url}
                                      alt="Browser screenshot preview"
                                      className={styles.screenshotPreview}
                                    />
                                  )}
                                </li>
                              );
                            })}
                          </ul>
                        )}

                        {task.requires_confirmation && task.status === 'pending_confirmation' && (
                          <div className={styles.confirmBox}>
                            <span className={styles.confirmText}>
                              {task.plan.steps.some((s) =>
                                ['whatsapp_send_message', 'send_email', 'make_call'].includes(s.tool),
                              )
                                ? 'Verify the exact recipient and message above before approving.'
                                : 'Confirm executing the exact action(s) and arguments above?'}
                            </span>
                            <div className={styles.confirmActions}>
                              <button
                                type="button"
                                className={styles.rejectBtn}
                                disabled={busy}
                                onClick={() => onRejectTask(task.task_id)}
                              >
                                Reject
                              </button>
                              <button
                                type="button"
                                className={styles.approveBtn}
                                disabled={busy}
                                onClick={() => onApproveTask(task.task_id)}
                              >
                                {busy ? 'Running…' : 'Approve & Execute'}
                              </button>
                            </div>
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </article>
              );
            })}

            {isSending && (
              <div className={styles.assistantRow}>
                <NovaCore size="avatar" mode="thinking" />
                <div className={styles.thinkingRow}>
                  <span>NOVA is thinking</span>
                  <span className={styles.thinkingDots}>
                    <span />
                    <span />
                    <span />
                  </span>
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
        )}
      </div>

      <div className={styles.composerWrap}>
        {browserStatus?.is_open && browserStatus.active_tab && (
          <div className={styles.strip}>
            <span>
              Browser · {browserStatus.tab_count} tab{browserStatus.tab_count === 1 ? '' : 's'}
            </span>
            <span className={styles.stripUrl} title={browserStatus.active_tab.url}>
              {browserStatus.active_tab.title || browserStatus.active_tab.url}
            </span>
          </div>
        )}

        {(isRecording || isTranscribing || isSpeaking || voiceError) && (
          <div className={`${styles.strip} ${voiceError ? '' : styles.voiceStrip}`}>
            <div className={styles.stripLeft}>
              {(isRecording || isSpeaking) && <VoiceWaveform />}
              <span>
                {isRecording
                  ? `Listening… ${recordingSeconds}s`
                  : isTranscribing
                    ? 'Transcribing speech…'
                    : isSpeaking
                      ? 'NOVA is speaking…'
                      : voiceError}
              </span>
            </div>
            <div style={{ display: 'flex', gap: 6 }}>
              {isRecording && (
                <>
                  <button type="button" className={styles.stripBtn} onClick={onCancelRecording}>
                    Cancel
                  </button>
                  <button type="button" className={styles.stripBtn} onClick={onStopRecording}>
                    Stop &amp; Send
                  </button>
                </>
              )}
              {isSpeaking && (
                <button type="button" className={styles.stripBtn} onClick={onStopSpeaking}>
                  Stop
                </button>
              )}
            </div>
          </div>
        )}

        <div className={styles.composer}>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.csv,.xlsx"
            style={{ display: 'none' }}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) onUploadFile(f);
              e.target.value = '';
            }}
          />

          <button
            type="button"
            className={styles.iconBtn}
            onClick={() => fileInputRef.current?.click()}
            disabled={isSending || isRecording}
            title="Attach a PDF, DOCX, TXT, CSV, or XLSX to summarize"
            aria-label="Attach document"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9">
              <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" />
            </svg>
          </button>

          <textarea
            ref={textareaRef}
            rows={1}
            className={styles.textarea}
            placeholder="Ask NOVA to open apps, search, read files, or run a workflow…"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isSending || isRecording}
            aria-label="Command input"
          />

          <button
            type="button"
            className={`${styles.iconBtn} ${isMuted ? styles.iconBtnMuted : ''}`}
            onClick={onToggleMute}
            title={isMuted ? 'Unmute speech & sounds' : 'Mute speech & sounds'}
            aria-label={isMuted ? 'Unmute speech' : 'Mute speech'}
          >
            {isMuted ? (
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9">
                <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
                <line x1="23" y1="9" x2="17" y2="15" />
                <line x1="17" y1="9" x2="23" y2="15" />
              </svg>
            ) : (
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9">
                <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
                <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
              </svg>
            )}
          </button>

          <button
            type="button"
            className={`${styles.iconBtn} ${isRecording ? styles.iconBtnRecording : ''}`}
            onClick={isRecording ? onStopRecording : onStartRecording}
            disabled={isSending || isTranscribing}
            title={isRecording ? 'Stop recording and send' : 'Speak a command'}
            aria-label={isRecording ? 'Stop recording' : 'Start voice recording'}
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9">
              <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
              <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
              <line x1="12" y1="19" x2="12" y2="23" />
            </svg>
          </button>

          <button
            type="button"
            className={styles.sendBtn}
            onClick={submit}
            disabled={!draft.trim() || isSending || isRecording}
            title="Send (Enter)"
            aria-label="Send message"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
              <line x1="12" y1="19" x2="12" y2="5" />
              <polyline points="5 12 12 5 19 12" />
            </svg>
          </button>
        </div>

        <div className={styles.hintRow}>
          <span>Enter to send · Shift+Enter for new line</span>
          <span>{isMuted ? 'Audio muted' : 'Fast-path + Gemini + Whisper ready'}</span>
        </div>
      </div>
    </div>
  );
}
