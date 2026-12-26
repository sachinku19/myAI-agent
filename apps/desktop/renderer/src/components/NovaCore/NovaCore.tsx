import styles from './NovaCore.module.css';

export type NovaCoreMode = 'idle' | 'listening' | 'thinking' | 'speaking';

interface NovaCoreProps {
  mode?: NovaCoreMode;
  size?: 'hero' | 'avatar';
}

export function NovaCore({ mode = 'idle', size = 'hero' }: NovaCoreProps) {
  const modeClass =
    mode === 'listening'
      ? styles.listening
      : mode === 'thinking'
        ? styles.thinking
        : mode === 'speaking'
          ? styles.speaking
          : '';

  return (
    <div
      className={`${styles.coreWrap} ${size === 'avatar' ? styles.coreWrapSmall : ''} ${modeClass}`}
      aria-hidden="true"
    >
      {size === 'hero' && <div className={styles.ambientGlow} />}
      {size === 'hero' && <div className={styles.ringOuter} />}
      <svg className={styles.botSvg} viewBox="0 0 100 100" fill="none">
        <line x1="50" y1="10" x2="50" y2="23" stroke="#a3a3a3" strokeWidth="3" strokeLinecap="round" />
        <circle className={styles.antennaDot} cx="50" cy="9" r="4.5" fill="#f5f5f5" />
        <rect x="10" y="42" width="8" height="22" rx="4" fill="#1c1c1c" stroke="rgba(255,255,255,0.28)" strokeWidth="1.4" />
        <rect x="82" y="42" width="8" height="22" rx="4" fill="#1c1c1c" stroke="rgba(255,255,255,0.28)" strokeWidth="1.4" />
        <rect x="18" y="24" width="64" height="52" rx="20" fill="url(#novaMatteHead)" stroke="rgba(255,255,255,0.26)" strokeWidth="1.8" />
        <rect x="27" y="36" width="46" height="24" rx="10" fill="#050505" stroke="rgba(255,255,255,0.18)" strokeWidth="1.1" />
        <rect className={styles.eye} x="35" y="43" width="10" height="10" rx="5" fill="#f5f5f5" />
        <rect className={styles.eye} x="55" y="43" width="10" height="10" rx="5" fill="#f5f5f5" />
        <circle cx="50" cy="84" r="6.5" fill="#141414" stroke="rgba(255,255,255,0.35)" strokeWidth="1.6" />
        <circle cx="50" cy="84" r="2.5" fill="#f5f5f5" />
        <defs>
          <linearGradient id="novaMatteHead" x1="18" y1="24" x2="82" y2="76" gradientUnits="userSpaceOnUse">
            <stop stopColor="#262626" />
            <stop offset="1" stopColor="#111111" />
          </linearGradient>
        </defs>
      </svg>
    </div>
  );
}

export function VoiceWaveform() {
  return (
    <span className={styles.waveform} aria-hidden="true">
      <span className={styles.waveBar} />
      <span className={styles.waveBar} />
      <span className={styles.waveBar} />
      <span className={styles.waveBar} />
      <span className={styles.waveBar} />
    </span>
  );
}
