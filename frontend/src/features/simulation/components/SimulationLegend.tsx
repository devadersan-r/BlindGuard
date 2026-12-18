export function SimulationLegend() {
  const items = [
    { swatch: 'bg-[#b91c1c] ring-1 ring-amber-400', label: 'City Bus (obstruction)' },
    { swatch: 'bg-[#22D3EE]', label: 'Motorcycle & rider' },
    { swatch: 'bg-[#14B8A6]', label: 'Pedestrian' },
    { swatch: 'bg-amber-500/40 ring-1 ring-amber-400', label: 'Estimated rider blind spot' },
    { swatch: 'border-t-2 border-dashed border-amber-400 h-0', label: 'Obstructed sightline' },
    { swatch: 'border-t-2 border-dashed border-slate-100 h-0', label: 'Predicted trajectory' },
    { swatch: 'rounded-full ring-2 ring-red-500 bg-red-500/20', label: 'Predicted conflict zone' },
  ];

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 rounded-lg border border-slate-800 bg-[#101B2D]/70 px-3 py-2 text-[11px] text-[#A4B4CA]">
      {items.map((it) => (
        <span key={it.label} className="inline-flex items-center gap-1.5">
          <span className={`inline-block h-2.5 w-4 ${it.swatch}`} />
          {it.label}
        </span>
      ))}
    </div>
  );
}
