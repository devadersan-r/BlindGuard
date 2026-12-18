import { Columns2, Eye, Radar, Video } from 'lucide-react';
import type { PerspectiveMode } from '../types/simulation';

interface PerspectiveSelectorProps {
  mode: PerspectiveMode;
  onChange: (mode: PerspectiveMode) => void;
}

const OPTIONS: Array<{ id: PerspectiveMode; label: string; icon: typeof Video }> = [
  { id: 'roadside', label: 'Roadside Overview', icon: Video },
  { id: 'rider', label: 'Estimated Rider Visibility', icon: Eye },
  { id: 'analysis', label: 'BlindGuard Analysis', icon: Radar },
  { id: 'compare', label: 'Compare Perspectives', icon: Columns2 },
];

export function PerspectiveSelector({ mode, onChange }: PerspectiveSelectorProps) {
  return (
    <div className="flex flex-wrap gap-1.5 rounded-lg border border-slate-700/80 bg-[#101B2D] p-1">
      {OPTIONS.map((opt) => {
        const Icon = opt.icon;
        const active = mode === opt.id;
        return (
          <button
            key={opt.id}
            type="button"
            onClick={() => onChange(opt.id)}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
              active
                ? 'bg-[#22D3EE]/15 text-[#22D3EE] ring-1 ring-[#22D3EE]/50'
                : 'text-[#A4B4CA] hover:bg-[#17243A] hover:text-[#F1F5F9]'
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}
