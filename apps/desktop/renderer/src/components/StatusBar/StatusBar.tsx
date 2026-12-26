import type { ConnectionState, ExecutionState } from '../../types/nova';
import styles from './StatusBar.module.css';

interface StatusBarProps {
  title: string;
  subtitle: string;
  backendStatus: ConnectionState;
  databaseStatus: ConnectionState;
  latencyMs: number | null;
  executionState: ExecutionState | null;
  isRefreshing: boolean;
  onRefresh: () => void;
  onStopAgent: () => void;
}

function dotClass(state: ConnectionState): string {
  if (state === 'connected') return styles.dotOk;
  if (state === 'degraded') return styles.dotWarn;
  return styles.dotErr;
}

export function StatusBar({
  title,
  subtitle,
  backendStatus,
  databaseStatus,
  latencyMs,
  executionState,
  isRefreshing,
  onRefresh,
  onStopAgent,
}: StatusBarProps) {
  return (
    <header className={styles.bar}>
      <div className={styles.left}>
        <h1 className={styles.title}>{title}</h1>
        <span className={styles.subtitle}>{subtitle}</span>
      </div>

      <div className={styles.right}>
        {executionState?.is_running && (
          <>
            <span className={styles.runningBadge} title="Currently executing tool">
              {executionState.current_tool ?? 'running'}
              {executionState.current_step ? ` (${executionState.current_step}/${executionState.total_steps})` : ''}
            </span>
            <button
              type="button"
              className={styles.stopBtn}
              onClick={onStopAgent}
              title="Emergency stop — halt remaining steps"
            >
              Stop Agent
            </button>
          </>
        )}

        <span className={styles.badge} title="FastAPI Backend Status">
          <span className={`${styles.dot} ${dotClass(backendStatus)}`} />
          API: {backendStatus}
        </span>

        <span className={styles.badge} title="Local MongoDB Status">
          <span className={`${styles.dot} ${dotClass(databaseStatus)}`} />
          DB: {databaseStatus}
          {databaseStatus === 'connected' && latencyMs !== null ? ` · ${latencyMs}ms` : ''}
        </span>

        <button
          type="button"
          className={styles.refreshBtn}
          onClick={() => void window.novaAPI?.enterMiniMode()}
          title="Minimize to floating animated robot"
        >
          Mini Bot
        </button>

        <button
          type="button"
          className={styles.refreshBtn}
          onClick={onRefresh}
          disabled={isRefreshing}
          aria-label="Refresh connection status"
        >
          <svg
            className={isRefreshing ? styles.spin : ''}
            width="13"
            height="13"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <path d="M21 12a9 9 0 1 1-3-6.7L21 8" />
            <polyline points="21 3 21 8 16 8" />
          </svg>
          Refresh
        </button>
      </div>
    </header>
  );
}
