import { AlertCircle, Inbox, Loader2 } from 'lucide-react';
import type { ReactNode } from 'react';

export function LoadingState({ message = 'Loading data…' }: { message?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 rounded-lg border border-[#25364D] bg-[#111D2E] p-8 text-sm text-[#A4B4CA]">
      <Loader2 className="h-4 w-4 animate-spin text-[#22D3EE]" />
      <span>{message}</span>
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-red-500/40 bg-red-950/30 px-4 py-3 text-sm text-red-200">
      <div className="flex items-center gap-2">
        <AlertCircle className="h-4 w-4 shrink-0 text-[#EF4444]" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded border border-red-400/40 px-2.5 py-1 text-xs font-medium text-red-100 hover:bg-red-500/20"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  actions,
}: {
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-[#25364D] bg-[#111D2E]/60 px-6 py-10 text-center">
      <div className="rounded-full bg-[#17243A] p-3 text-[#8192AA]">
        <Inbox className="h-5 w-5" />
      </div>
      <h3 className="mt-3 text-sm font-semibold text-[#F1F5F9]">{title}</h3>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-[#A4B4CA]">{description}</p>
      {actions && <div className="mt-4 flex flex-wrap justify-center gap-2">{actions}</div>}
    </div>
  );
}
