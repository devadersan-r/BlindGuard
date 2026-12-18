import { useCallback, useEffect, useRef, useState } from 'react';

export const PLAYBACK_SPEEDS = [0.25, 0.5, 1, 1.5, 2] as const;
export type PlaybackSpeed = (typeof PLAYBACK_SPEEDS)[number];

interface UseSimulationPlaybackOptions {
  durationS: number;
  fps: number;
  defaultSpeed?: PlaybackSpeed;
}

export function useSimulationPlayback({
  durationS,
  fps,
  defaultSpeed = 0.5,
}: UseSimulationPlaybackOptions) {
  const [currentTimeS, setCurrentTimeS] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState<PlaybackSpeed>(defaultSpeed);
  const lastFrameRef = useRef<number | null>(null);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    if (!isPlaying || durationS <= 0) {
      lastFrameRef.current = null;
      return;
    }

    const tick = (now: number) => {
      if (lastFrameRef.current === null) {
        lastFrameRef.current = now;
      }
      const deltaS = Math.min(0.1, (now - lastFrameRef.current) / 1000) * speed;
      lastFrameRef.current = now;

      setCurrentTimeS((prev) => {
        const next = prev + deltaS;
        if (next >= durationS) {
          setIsPlaying(false);
          return durationS;
        }
        return next;
      });
      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
      lastFrameRef.current = null;
    };
  }, [isPlaying, speed, durationS]);

  const play = useCallback(() => {
    setCurrentTimeS((t) => (t >= durationS - 0.01 ? 0 : t));
    setIsPlaying(true);
  }, [durationS]);

  const pause = useCallback(() => setIsPlaying(false), []);

  const togglePlay = useCallback(() => {
    if (isPlaying) {
      setIsPlaying(false);
    } else {
      play();
    }
  }, [isPlaying, play]);

  const restart = useCallback(() => {
    setIsPlaying(false);
    setCurrentTimeS(0);
  }, []);

  const replay = useCallback(() => {
    setCurrentTimeS(0);
    setIsPlaying(true);
  }, []);

  const seek = useCallback(
    (timeS: number) => {
      const clamped = Math.max(0, Math.min(durationS, timeS));
      setCurrentTimeS(clamped);
    },
    [durationS],
  );

  const stepFrames = useCallback(
    (deltaFrames: number) => {
      setIsPlaying(false);
      const dt = fps > 0 ? 1 / fps : 0.1;
      setCurrentTimeS((prev) => Math.max(0, Math.min(durationS, prev + deltaFrames * dt)));
    },
    [fps, durationS],
  );

  const frameIndex = Math.max(0, Math.round(currentTimeS * (fps || 10)));

  return {
    currentTimeS,
    frameIndex,
    isPlaying,
    speed,
    setSpeed,
    play,
    pause,
    togglePlay,
    restart,
    replay,
    seek,
    stepFrames,
  };
}
