import { useRef, useCallback } from 'react';

/**
 * Hook mô phỏng tiếng còi Buzzer của thiết bị phần cứng thật
 * sử dụng Web Audio API tích hợp sẵn trong trình duyệt (không cần file âm thanh mp3 bên ngoài).
 */
export function useBuzzer() {
  const audioCtxRef = useRef(null);

  const getAudioContext = useCallback(() => {
    if (!audioCtxRef.current) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      audioCtxRef.current = new AudioCtx();
    }
    if (audioCtxRef.current.state === 'suspended') {
      audioCtxRef.current.resume();
    }
    return audioCtxRef.current;
  }, []);

  const playTone = useCallback((frequency, durationMs, type = 'sine') => {
    try {
      const ctx = getAudioContext();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = type;
      osc.frequency.setValueAtTime(frequency, ctx.currentTime);

      gain.gain.setValueAtTime(0.15, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + durationMs / 1000);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start();
      osc.stop(ctx.currentTime + durationMs / 1000);
    } catch (e) {
      console.warn('Audio playback not permitted yet or failed:', e);
    }
  }, [getAudioContext]);

  // Tiếng bíp ngắn dứt khoát khi thành công (880Hz, 150ms)
  const playSuccessBeep = useCallback(() => {
    playTone(880, 150, 'square');
  }, [playTone]);

  // Tiếng bíp trầm cảnh báo lỗi (300Hz, 250ms x 2)
  const playErrorBeep = useCallback(() => {
    playTone(320, 200, 'sawtooth');
    setTimeout(() => {
      playTone(280, 250, 'sawtooth');
    }, 250);
  }, [playTone]);

  return {
    playSuccessBeep,
    playErrorBeep,
    playTone
  };
}
