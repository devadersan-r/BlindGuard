import { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Download } from 'lucide-react';

interface VideoPlayerProps {
  src: string;
  title?: string;
  seekTimeS?: number | null;
  browserCompatibleH264?: boolean;
  downloadUrl?: string;
  className?: string;
}

export function VideoPlayer({
  src,
  title,
  seekTimeS,
  browserCompatibleH264 = true,
  downloadUrl,
  className = 'max-h-[460px]',
}: VideoPlayerProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [errorSrc, setErrorSrc] = useState<string | null>(null);
  const playbackError = errorSrc === src;

  useEffect(() => {
    if (seekTimeS !== null && seekTimeS !== undefined && videoRef.current) {
      videoRef.current.currentTime = Math.max(0, seekTimeS);
    }
  }, [seekTimeS]);

  return (
    <div className="space-y-2">
      <div className="relative overflow-hidden rounded-lg border border-[#25364D] bg-black">
        {playbackError ? (
          <div className="flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
            <AlertTriangle className="h-6 w-6 text-[#F59E0B]" />
            <p className="text-sm font-medium text-[#F1F5F9]">
              Browser could not decode this video stream inline.
            </p>
            <p className="max-w-md text-xs text-[#A4B4CA]">
              {browserCompatibleH264
                ? 'Check that the backend is running and serving HTTP Range requests.'
                : 'This file uses MPEG-4 Part 2 (mp4v). Download it to play in VLC / Windows Media Player, or re-run analysis with imageio-ffmpeg H.264 enabled.'}
            </p>
            {downloadUrl && (
              <a
                href={downloadUrl}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#22D3EE] px-3 py-1.5 text-xs font-semibold text-[#080F1C] hover:bg-cyan-300"
              >
                <Download className="h-3.5 w-3.5" />
                Download Video
              </a>
            )}
          </div>
        ) : (
          <video
            ref={videoRef}
            src={src}
            title={title}
            controls
            playsInline
            preload="metadata"
            onError={() => setErrorSrc(src)}
            className={`w-full bg-black object-contain ${className}`}
          />
        )}
      </div>
      {!browserCompatibleH264 && !playbackError && (
        <p className="flex items-center gap-1.5 text-[11px] text-[#F59E0B]">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          Encoded as mp4v (legacy container). If playback fails in your browser, use Download Video.
        </p>
      )}
    </div>
  );
}
