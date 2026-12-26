// Synthesized JARVIS-style subtle HUD audio cues via Web Audio API (zero external audio files).

let audioCtx: AudioContext | null = null;

function getCtx(): AudioContext | null {
  try {
    if (!audioCtx) {
      const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      audioCtx = new Ctx();
    }
    if (audioCtx.state === 'suspended') {
      void audioCtx.resume();
    }
    return audioCtx;
  } catch {
    return null;
  }
}

function tone(freq: number, duration: number, type: OscillatorType, gainPeak: number, delay = 0): void {
  const ctx = getCtx();
  if (!ctx) return;

  const start = ctx.currentTime + delay;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, start);

  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(gainPeak, start + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);

  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(start);
  osc.stop(start + duration + 0.02);
}

export const hudSounds = {
  listenStart(muted: boolean) {
    if (muted) return;
    tone(520, 0.09, 'sine', 0.05, 0);
    tone(780, 0.12, 'sine', 0.045, 0.06);
  },
  commandSent(muted: boolean) {
    if (muted) return;
    tone(660, 0.07, 'triangle', 0.035, 0);
  },
  success(muted: boolean) {
    if (muted) return;
    tone(587.33, 0.09, 'sine', 0.04, 0);
    tone(880, 0.14, 'sine', 0.04, 0.07);
  },
  warning(muted: boolean) {
    if (muted) return;
    tone(440, 0.1, 'triangle', 0.04, 0);
    tone(392, 0.12, 'triangle', 0.035, 0.09);
  },
  error(muted: boolean) {
    if (muted) return;
    tone(280, 0.14, 'sawtooth', 0.025, 0);
    tone(210, 0.18, 'sawtooth', 0.02, 0.1);
  },
};
