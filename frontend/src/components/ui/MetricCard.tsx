import type { LucideIcon } from 'lucide-react';

interface MetricCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  icon: LucideIcon;
  tone?: 'default' | 'cyan' | 'teal' | 'amber' | 'red';
}

const TONE_ICON: Record<NonNullable<MetricCardProps['tone']>, string> = {
  default: 'text-[#A4B4CA] bg-slate-800/70',
  cyan: 'text-[#22D3EE] bg-cyan-500/10',
  teal: 'text-[#14B8A6] bg-teal-500/10',
  amber: 'text-[#F59E0B] bg-amber-500/10',
  red: 'text-[#EF4444] bg-red-500/10',
};

export function MetricCard({
  label,
  value,
  sublabel,
  icon: Icon,
  tone = 'default',
}: MetricCardProps) {
  const unavailable = value === 'Unavailable' || value === '—';
  return (
    <div className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-[#A4B4CA]">{label}</span>
        <span className={`rounded-md p-1.5 ${TONE_ICON[tone]}`}>
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <div
        className={`mt-2 tabular-nums text-2xl font-bold tracking-tight ${
          unavailable ? 'text-[#8192AA] text-lg' : 'text-[#F1F5F9]'
        }`}
      >
        {value}
      </div>
      {sublabel && <p className="mt-1 text-[11px] text-[#8192AA]">{sublabel}</p>}
    </div>
  );
}
