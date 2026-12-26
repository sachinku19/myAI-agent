import { useCallback, useEffect, useState } from 'react';
import type { ActivityEntry, AgentTaskRecord } from '../../types/nova';
import styles from './ActivityHistory.module.css';

interface WorkflowStepView {
  step_id: string;
  tool: string;
  status: string;
  depends_on: string[];
  requires_confirmation: boolean;
  error: string | null;
}

interface WorkflowView {
  workflow_id: string;
  user_request: string;
  status: string;
  summary: string;
  steps: WorkflowStepView[];
  created_at: string;
}

interface ActivityHistoryProps {
  entries: ActivityEntry[];
  tasks: AgentTaskRecord[];
}

const WF_API = 'http://127.0.0.1:8000/api/v1/workflows';

function severityForTask(status: string): 'ok' | 'warn' | 'err' | 'info' {
  if (status === 'completed' || status === 'answered') return 'ok';
  if (
    status === 'pending_confirmation' ||
    status === 'waiting_approval' ||
    status === 'running' ||
    status === 'paused' ||
    status === 'clarification_needed'
  ) {
    return 'warn';
  }
  if (status === 'failed' || status === 'blocked' || status === 'rejected' || status === 'cancelled') {
    return 'err';
  }
  return 'info';
}

export function ActivityHistory({ entries, tasks }: ActivityHistoryProps) {
  const [workflows, setWorkflows] = useState<WorkflowView[]>([]);

  const loadWorkflows = useCallback(async () => {
    try {
      const res = await fetch(WF_API);
      if (res.ok) setWorkflows((await res.json()) as WorkflowView[]);
    } catch {
      // Non-fatal offline
    }
  }, []);

  useEffect(() => {
    void loadWorkflows();
  }, [loadWorkflows]);

  const act = async (path: string) => {
    await fetch(`${WF_API}${path}`, { method: 'POST' });
    void loadWorkflows();
  };

  return (
    <div className={styles.container}>
      <div className={styles.inner}>
        {workflows.map((wf) => (
          <div key={wf.workflow_id} className={styles.row}>
            <span className={`${styles.indicator} ${styles[severityForTask(wf.status)]}`} />
            <div className={styles.content}>
              <div className={styles.titleRow}>
                <span className={styles.title}>{wf.user_request}</span>
                <span className={styles.tag}>workflow</span>
                <span className={styles.tag}>{wf.status}</span>
              </div>
              <span className={styles.detail}>{wf.summary}</span>
              <div style={{ marginTop: 6, display: 'flex', flexDirection: 'column', gap: 3 }}>
                {wf.steps.map((s) => (
                  <div key={s.step_id} style={{ fontSize: 11.5, color: 'var(--text-secondary)', display: 'flex', gap: 8, alignItems: 'center' }}>
                    <span>
                      {s.step_id}: {s.tool} [{s.status}]
                    </span>
                    {s.status === 'waiting_approval' && (
                      <button
                        type="button"
                        onClick={() => void act(`/${wf.workflow_id}/approve/${s.step_id}`)}
                        style={{ fontSize: 11, padding: '1px 7px', cursor: 'pointer' }}
                      >
                        Approve Step
                      </button>
                    )}
                  </div>
                ))}
              </div>
              {(wf.status === 'running' || wf.status === 'waiting_approval' || wf.status === 'paused') && (
                <div style={{ marginTop: 6, display: 'flex', gap: 6 }}>
                  {wf.status === 'paused' ? (
                    <button type="button" onClick={() => void act(`/${wf.workflow_id}/resume`)}>
                      Resume
                    </button>
                  ) : (
                    <button type="button" onClick={() => void act(`/${wf.workflow_id}/pause`)}>
                      Pause
                    </button>
                  )}
                  <button type="button" onClick={() => void act(`/${wf.workflow_id}/cancel`)}>
                    Cancel
                  </button>
                </div>
              )}
            </div>
            <time className={styles.time}>
              {new Date(wf.created_at).toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit',
              })}
            </time>
          </div>
        ))}

        {tasks.map((task) => (
          <div key={task.task_id} className={styles.row}>
            <span className={`${styles.indicator} ${styles[severityForTask(task.status)]}`} />
            <div className={styles.content}>
              <div className={styles.titleRow}>
                <span className={styles.title}>{task.user_message}</span>
                <span className={styles.tag}>{task.intent.intent}</span>
                <span className={styles.tag}>{task.status}</span>
              </div>
              <span className={styles.detail}>
                {task.response}
                {task.plan.steps.length > 0 ? ` · ${task.plan.steps.length} step(s)` : ''}
              </span>
            </div>
            <time className={styles.time}>
              {new Date(task.created_at).toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit',
              })}
            </time>
          </div>
        ))}

        {entries.length === 0 && tasks.length === 0 && workflows.length === 0 ? (
          <div className={styles.empty}>No activity recorded yet.</div>
        ) : (
          entries.map((entry) => (
            <div key={entry.id} className={styles.row}>
              <span className={`${styles.indicator} ${styles[entry.severity]}`} />
              <div className={styles.content}>
                <div className={styles.titleRow}>
                  <span className={styles.title}>{entry.title}</span>
                  <span className={styles.tag}>{entry.category}</span>
                </div>
                <span className={styles.detail}>{entry.detail}</span>
              </div>
              <time className={styles.time}>{entry.timestamp}</time>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
