import { useCallback, useEffect, useState, type FormEvent } from 'react';
import styles from './MemoryPanel.module.css';

interface MemoryItem {
  memory_id: string;
  content: string;
  category: string;
  created_at: string;
  updated_at: string;
}

interface MemorySettings {
  enabled: boolean;
  auto_context: boolean;
  max_context_items: number;
}

const API_BASE = 'http://127.0.0.1:8000/api/v1/memory';

export function MemoryPanel() {
  const [items, setItems] = useState<MemoryItem[]>([]);
  const [settings, setSettings] = useState<MemorySettings>({
    enabled: true,
    auto_context: true,
    max_context_items: 5,
  });
  const [query, setQuery] = useState('');
  const [draft, setDraft] = useState('');
  const [category, setCategory] = useState('preference');
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async (searchQuery = '') => {
    try {
      const [sRes, lRes] = await Promise.all([
        fetch(`${API_BASE}/settings`),
        fetch(searchQuery.trim() ? `${API_BASE}/search?q=${encodeURIComponent(searchQuery.trim())}` : API_BASE),
      ]);
      if (sRes.ok) setSettings((await sRes.json()) as MemorySettings);
      if (lRes.ok) setItems((await lRes.json()) as MemoryItem[]);
      setError(null);
    } catch {
      setError('Unable to load memories from local backend.');
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleToggleEnabled = async () => {
    const res = await fetch(`${API_BASE}/settings`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled: !settings.enabled }),
    });
    if (res.ok) setSettings((await res.json()) as MemorySettings);
  };

  const handleAdd = async (e: FormEvent) => {
    e.preventDefault();
    if (!draft.trim()) return;
    setError(null);
    const res = await fetch(API_BASE, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content: draft.trim(), category, user_approved: true }),
    });
    if (!res.ok) {
      const data = await res.json().catch(() => null);
      setError(data?.error?.message || 'Memory save rejected by policy.');
      return;
    }
    setDraft('');
    void loadAll(query);
  };

  const handleDelete = async (id: string) => {
    await fetch(`${API_BASE}/${encodeURIComponent(id)}`, { method: 'DELETE' });
    void loadAll(query);
  };

  const handleClearAll = async () => {
    if (!window.confirm('Clear all saved NOVA AI memories? This cannot be undone.')) return;
    await fetch(`${API_BASE}?confirm=true`, { method: 'DELETE' });
    void loadAll();
  };

  return (
    <div className={styles.container}>
      <div className={styles.inner}>
        <section className={styles.card}>
          <div className={styles.headerRow}>
            <span className={styles.sectionTitle}>Memory Settings</span>
            <button
              type="button"
              className={`${styles.btn} ${settings.enabled ? styles.btnPrimary : ''}`}
              onClick={() => void handleToggleEnabled()}
            >
              {settings.enabled ? 'Memory Enabled' : 'Memory Paused'}
            </button>
          </div>
          <form className={styles.row} onSubmit={handleAdd}>
            <select
              className={styles.select}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="preference">Preference</option>
              <option value="project">Project</option>
              <option value="application">Application</option>
              <option value="instruction">Instruction</option>
              <option value="general">General</option>
            </select>
            <input
              type="text"
              className={styles.input}
              placeholder="Save an approved preference or project note..."
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
            />
            <button type="submit" className={`${styles.btn} ${styles.btnPrimary}`} disabled={!draft.trim() || !settings.enabled}>
              Save
            </button>
          </form>
          {error && <div className={styles.error}>{error}</div>}
        </section>

        <section className={styles.card}>
          <div className={styles.headerRow}>
            <span className={styles.sectionTitle}>Saved Memories ({items.length})</span>
            {items.length > 0 && (
              <button type="button" className={`${styles.btn} ${styles.btnDanger}`} onClick={() => void handleClearAll()}>
                Clear All
              </button>
            )}
          </div>
          <div className={styles.row}>
            <input
              type="text"
              className={styles.input}
              placeholder="Search memories..."
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                void loadAll(e.target.value);
              }}
            />
          </div>
          <div className={styles.memList}>
            {items.length === 0 ? (
              <div className={styles.empty}>No saved memories yet.</div>
            ) : (
              items.map((item) => (
                <div key={item.memory_id} className={styles.memItem}>
                  <div>
                    <div className={styles.memContent}>{item.content}</div>
                    <div className={styles.memMeta}>
                      <span className={styles.tag}>{item.category}</span>
                      <span>{new Date(item.created_at).toLocaleString()}</span>
                    </div>
                  </div>
                  <button type="button" className={styles.btn} onClick={() => void handleDelete(item.memory_id)}>
                    Delete
                  </button>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
