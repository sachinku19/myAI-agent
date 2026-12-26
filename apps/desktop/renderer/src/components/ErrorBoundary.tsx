import { Component, type ErrorInfo, type ReactNode } from 'react';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, message: '' };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || 'Unexpected UI error' };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('NOVA UI ErrorBoundary caught:', error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          style={{
            height: '100vh',
            display: 'grid',
            placeItems: 'center',
            backgroundColor: '#0f1012',
            color: '#f2efe9',
            fontFamily: "'Segoe UI', system-ui, sans-serif",
            padding: 24,
            textAlign: 'center',
          }}
        >
          <div>
            <h2 style={{ color: '#d4af6a', marginBottom: 8 }}>NOVA AI recovered from a UI error</h2>
            <p style={{ color: '#a4a9b3', marginBottom: 16 }}>{this.state.message}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              style={{
                padding: '8px 16px',
                borderRadius: 6,
                border: '1px solid rgba(212,175,106,0.45)',
                background: 'rgba(212,175,106,0.14)',
                color: '#e6c98e',
                cursor: 'pointer',
              }}
            >
              Reload Workspace
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
