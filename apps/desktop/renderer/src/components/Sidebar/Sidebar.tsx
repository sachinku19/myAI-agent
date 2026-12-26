import { useState, type ReactNode } from 'react';
import type { AgentState, ConnectionState, NavSection } from '../../types/nova';
import { NovaCore } from '../NovaCore/NovaCore';
import styles from './Sidebar.module.css';

interface SidebarProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  onNewConversation?: () => void;
  agentState: AgentState;
  backendStatus: ConnectionState;
  databaseStatus: ConnectionState;
}

const navItems: { id: NavSection; label: string; icon: ReactNode }[] = [
  {
    id: 'assistant',
    label: 'Assistant',
    icon: (
      <svg className={styles.navIcon} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
    ),
  },
  {
    id: 'activity',
    label: 'Activity & Workflows',
    icon: (
      <svg className={styles.navIcon} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
        <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
      </svg>
    ),
  },
  {
    id: 'memory',
    label: 'Memory',
    icon: (
      <svg className={styles.navIcon} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
        <path d="M12 2a7 7 0 0 0-4 12.74V18a2 2 0 0 0 2 2h4a2 2 0 0 0 2-2v-3.26A7 7 0 0 0 12 2z" />
        <line x1="9" y1="22" x2="15" y2="22" />
      </svg>
    ),
  },
  {
    id: 'settings',
    label: 'System & Settings',
    icon: (
      <svg className={styles.navIcon} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
        <circle cx="12" cy="12" r="3" />
        <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h.01a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
      </svg>
    ),
  },
];

function dotClass(state: ConnectionState): string {
  if (state === 'connected') return styles.dotOk;
  if (state === 'degraded') return styles.dotWarn;
  return styles.dotErr;
}

function statusLabel(state: ConnectionState): string {
  if (state === 'connected') return 'Online';
  if (state === 'degraded') return 'Degraded';
  return 'Offline';
}

export function Sidebar({
  activeSection,
  onSelectSection,
  onNewConversation,
  agentState,
  backendStatus,
  databaseStatus,
}: SidebarProps) {
  const [collapsed, setCollapsed] = useState(false);

  const pillClass =
    agentState === 'standby'
      ? styles.stateStandby
      : agentState === 'degraded'
        ? styles.stateDegraded
        : styles.stateOffline;

  const pillText =
    agentState === 'standby' ? 'Ready' : agentState === 'degraded' ? 'Degraded' : 'Offline';

  return (
    <aside className={`${styles.sidebar} ${collapsed ? styles.collapsed : ''}`}>
      <div className={styles.topRow}>
        <div className={styles.brand}>
          <NovaCore size="avatar" />
          {!collapsed && (
            <div className={styles.brandText}>
              <span className={styles.brandName}>NOVA</span>
              <span className={styles.brandTag}>AI Operating Environment</span>
            </div>
          )}
        </div>
        <button
          type="button"
          className={styles.collapseBtn}
          onClick={() => setCollapsed((c) => !c)}
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            {collapsed ? <polyline points="9 18 15 12 9 6" /> : <polyline points="15 18 9 12 15 6" />}
          </svg>
        </button>
      </div>

      {onNewConversation && (
        <button
          type="button"
          className={styles.newChatBtn}
          onClick={onNewConversation}
          title="Start a new conversation"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <line x1="12" y1="5" x2="12" y2="19" />
            <line x1="5" y1="12" x2="19" y2="12" />
          </svg>
          {!collapsed && <span>New Conversation</span>}
        </button>
      )}

      {!collapsed && <div className={styles.sectionLabel}>Workspace</div>}

      <nav className={styles.nav} aria-label="Primary navigation">
        {navItems.map((item) => {
          const active = activeSection === item.id;
          return (
            <button
              key={item.id}
              type="button"
              className={`${styles.navButton} ${active ? styles.navButtonActive : ''}`}
              onClick={() => onSelectSection(item.id)}
              aria-current={active ? 'page' : undefined}
              title={collapsed ? item.label : undefined}
            >
              {item.icon}
              {!collapsed && <span>{item.label}</span>}
            </button>
          );
        })}
      </nav>

      <div className={styles.spacer} />

      {collapsed ? (
        <div className={styles.collapsedDots} title={`API: ${backendStatus} | DB: ${databaseStatus}`}>
          <span className={`${styles.dot} ${dotClass(backendStatus)}`} />
          <span className={`${styles.dot} ${dotClass(databaseStatus)}`} />
        </div>
      ) : (
        <div className={styles.statusCard}>
          <div className={styles.statusHeader}>
            <span className={styles.statusTitle}>Engine</span>
            <span className={`${styles.pill} ${pillClass}`}>{pillText}</span>
          </div>
          <div className={styles.statusRows}>
            <div className={styles.statusRow}>
              <span>FastAPI</span>
              <span className={styles.statusVal}>
                <span className={`${styles.dot} ${dotClass(backendStatus)}`} />
                {statusLabel(backendStatus)}
              </span>
            </div>
            <div className={styles.statusRow}>
              <span>MongoDB</span>
              <span className={styles.statusVal}>
                <span className={`${styles.dot} ${dotClass(databaseStatus)}`} />
                {statusLabel(databaseStatus)}
              </span>
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}
