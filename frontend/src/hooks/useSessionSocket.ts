import { useEffect, useRef, useState } from 'react';
import { api, buildWsUrl } from '../services/apiClient';
import type { SessionProgress, WsMessage } from '../types/api';

interface UseSessionSocketResult {
  progress: SessionProgress | null;
  lastMessage: WsMessage | null;
  transport: 'websocket' | 'polling' | 'idle';
  liveCounts: Record<string, number> | null;
  riskState: string | null;
}

const TERMINAL = new Set(['COMPLETED', 'FAILED', 'CANCELLED']);

export function useSessionSocket(sessionId: string | null): UseSessionSocketResult {
  const [progress, setProgress] = useState<SessionProgress | null>(null);
  const [lastMessage, setLastMessage] = useState<WsMessage | null>(null);
  const [transport, setTransport] = useState<'websocket' | 'polling' | 'idle'>('idle');
  const [liveCounts, setLiveCounts] = useState<Record<string, number> | null>(null);
  const [riskState, setRiskState] = useState<string | null>(null);
  const pollRef = useRef<number | null>(null);

  useEffect(() => {
    if (!sessionId) {
      return;
    }

    let closed = false;
    let terminalReached = false;
    let ws: WebSocket | null = null;

    const stopPolling = () => {
      if (pollRef.current !== null) {
        window.clearInterval(pollRef.current);
        pollRef.current = null;
      }
    };

    const startPolling = () => {
      if (closed || pollRef.current !== null) return;
      setTransport('polling');
      const tick = async () => {
        try {
          const p = await api.getSessionProgress(sessionId);
          if (closed) return;
          setProgress(p);
          if (TERMINAL.has(p.processing_status)) {
            terminalReached = true;
            stopPolling();
          }
        } catch {
          // Keep retrying on transient errors
        }
      };
      void tick();
      pollRef.current = window.setInterval(() => void tick(), 1500);
    };

    try {
      ws = new WebSocket(buildWsUrl(`/ws/sessions/${encodeURIComponent(sessionId)}`));
      ws.onopen = () => {
        if (!closed) {
          setTransport('websocket');
          stopPolling();
        }
      };
      ws.onmessage = (ev) => {
        if (closed) return;
        try {
          const msg = JSON.parse(String(ev.data)) as WsMessage;
          setLastMessage(msg);
          const pl = msg.payload ?? {};
          if (msg.type === 'PROCESSING_PROGRESS' || msg.type.startsWith('SESSION_')) {
            const st =
              msg.type === 'SESSION_COMPLETED'
                ? 'COMPLETED'
                : msg.type === 'SESSION_FAILED'
                  ? 'FAILED'
                  : msg.type === 'SESSION_CANCELLED'
                    ? 'CANCELLED'
                    : (String(pl.processing_status ?? 'PROCESSING') as SessionProgress['processing_status']);
            setProgress({
              session_id: sessionId,
              processing_status: st,
              processed_frames: Number(pl.processed_frames ?? 0),
              total_frames: pl.total_frames != null ? Number(pl.total_frames) : null,
              progress_percentage:
                st === 'COMPLETED' ? 100 : Number(pl.progress_percentage ?? 0),
              processing_fps:
                pl.processing_fps != null
                  ? Number(pl.processing_fps)
                  : pl.average_processing_fps != null
                    ? Number(pl.average_processing_fps)
                    : null,
              eta_seconds: pl.eta_seconds != null ? Number(pl.eta_seconds) : null,
              failure_reason:
                pl.failure_reason != null
                  ? String(pl.failure_reason)
                  : pl.reason != null
                    ? String(pl.reason)
                    : null,
            });
            if (TERMINAL.has(st)) {
              terminalReached = true;
              stopPolling();
              ws?.close();
            }
          }
          if (msg.type === 'DETECTION_UPDATE' && pl.object_counts) {
            setLiveCounts(pl.object_counts as Record<string, number>);
          }
          if (msg.type === 'WARNING_STATE_CHANGED' && pl.state) {
            setRiskState(String(pl.state));
          }
        } catch {
          // Ignore malformed WS frame
        }
      };
      ws.onerror = () => {
        if (!closed) startPolling();
      };
      ws.onclose = () => {
        if (!closed && !terminalReached) {
          startPolling();
        }
      };
    } catch {
      startPolling();
    }

    return () => {
      closed = true;
      stopPolling();
      ws?.close();
    };
  }, [sessionId]);

  if (!sessionId) {
    return { progress: null, lastMessage: null, transport: 'idle', liveCounts: null, riskState: null };
  }
  return { progress, lastMessage, transport, liveCounts, riskState };
}
