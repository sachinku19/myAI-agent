import { useEffect, useState } from 'react';
import { fetchSystemSnapshot } from '../../services/api';
import type { AppInfo, SystemSnapshot, SystemStatusResponse } from '../../types/nova';
import styles from './SettingsPanel.module.css';

interface SettingsPanelProps {
  appInfo: AppInfo | null;
  systemStatus: SystemStatusResponse | null;
  autoRefresh: boolean;
  onToggleAutoRefresh: () => void;
  lastChecked: string | null;
}

export function SettingsPanel({
  appInfo,
  systemStatus,
  autoRefresh,
  onToggleAutoRefresh,
  lastChecked,
}: SettingsPanelProps) {
  const [snapshot, setSnapshot] = useState<SystemSnapshot | null>(null);

  useEffect(() => {
    void fetchSystemSnapshot()
      .then(setSnapshot)
      .catch(() => undefined);
  }, [lastChecked]);

  return (
    <div className={styles.container}>
      <div className={styles.inner}>
        <section className={styles.section}>
          <div className={styles.sectionHeader}>Local Endpoints & Storage</div>
          <div className={styles.row}>
            <span className={styles.label}>Backend API URL</span>
            <span className={styles.value}>{appInfo?.backendBaseUrl ?? 'http://127.0.0.1:8000'}</span>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>MongoDB Database</span>
            <span className={styles.value}>{systemStatus?.database.database ?? 'nova_ai'}</span>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>Database Engine</span>
            <span className={styles.value}>{systemStatus?.database.engine ?? 'mongodb'} (local)</span>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>Environment</span>
            <span className={styles.value}>{systemStatus?.environment ?? 'unknown'}</span>
          </div>
        </section>

        <section className={styles.section}>
          <div className={styles.sectionHeader}>Runtime & Security</div>
          <div className={styles.row}>
            <span className={styles.label}>Desktop Shell</span>
            <span className={styles.value}>{appInfo?.electronVersion ?? 'Detecting...'}</span>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>Platform</span>
            <span className={styles.value}>{systemStatus?.platform ?? appInfo?.platform ?? 'Windows'}</span>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>Python Version</span>
            <span className={styles.value}>{systemStatus?.python_version ?? '—'}</span>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>Context Isolation / Node Integration</span>
            <span className={styles.value}>Enabled / Disabled</span>
          </div>
        </section>

        {snapshot && (
          <section className={styles.section}>
            <div className={styles.sectionHeader}>Windows System Intelligence</div>
            <div className={styles.row}>
              <span className={styles.label}>CPU</span>
              <span className={styles.value}>
                {snapshot.metrics.cpu_percent}% ({snapshot.metrics.cpu_count} threads)
              </span>
            </div>
            <div className={styles.row}>
              <span className={styles.label}>Memory (RAM)</span>
              <span className={styles.value}>
                {snapshot.metrics.memory_used_gb} / {snapshot.metrics.memory_total_gb} GB (
                {snapshot.metrics.memory_percent}%)
              </span>
            </div>
            <div className={styles.row}>
              <span className={styles.label}>Disk Free Space</span>
              <span className={styles.value}>
                {snapshot.metrics.disk_free_gb} GB free / {snapshot.metrics.disk_total_gb} GB
              </span>
            </div>
            <div className={styles.row}>
              <span className={styles.label}>Battery</span>
              <span className={styles.value}>
                {snapshot.metrics.battery_percent !== null
                  ? `${snapshot.metrics.battery_percent}%${snapshot.metrics.power_plugged ? ' (plugged in)' : ''}`
                  : 'N/A'}
              </span>
            </div>
            <div className={styles.row}>
              <span className={styles.label}>Network</span>
              <span className={styles.value}>
                {snapshot.metrics.network_connected ? 'Connected' : 'Disconnected'}
              </span>
            </div>
            <div className={styles.row}>
              <span className={styles.label}>Visible Windows</span>
              <span className={styles.value}>{snapshot.active_windows.length} active</span>
            </div>
          </section>
        )}

        <section className={styles.section}>
          <div className={styles.sectionHeader}>Polling Preferences</div>
          <div className={styles.row}>
            <span className={styles.label}>Auto-refresh status (every 10s)</span>
            <button
              type="button"
              className={`${styles.toggleButton} ${autoRefresh ? styles.toggleActive : ''}`}
              onClick={onToggleAutoRefresh}
            >
              {autoRefresh ? 'Enabled' : 'Paused'}
            </button>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>Last successful check</span>
            <span className={styles.value}>{lastChecked ?? 'Not yet'}</span>
          </div>
        </section>
      </div>
    </div>
  );
}
