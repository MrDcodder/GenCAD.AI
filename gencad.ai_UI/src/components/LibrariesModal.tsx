import { useState } from 'react';
import { ArrowRight, Box, X } from 'lucide-react';
import { LibraryPreset } from '../types/cad';
import { LIBRARY_PRESETS } from '../utils/presets';

interface LibrariesModalProps {
  open: boolean;
  onClose: () => void;
  onSelectPreset: (preset: LibraryPreset) => void;
}

export function LibrariesModal({ open, onClose, onSelectPreset }: LibrariesModalProps) {
  const [category, setCategory] = useState<string>('All');
  const categories = ['All', 'Primitives', 'Fasteners & Mounts', 'Motion & Gears', 'Structural', 'Thermal & Electronics'];

  if (!open) return null;

  const visible =
    category === 'All' ? LIBRARY_PRESETS : LIBRARY_PRESETS.filter((p) => p.category === category);

  return (
    <div
      className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-4xl max-h-[85vh] rounded-lg border border-[#2f3238] bg-[#17181b] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-6 py-4 border-b border-[#26282e] flex items-center justify-between gap-4">
          <div>
            <h2 className="font-display text-base font-semibold text-[#f1f3f5]">
              Parametric Part Libraries
            </h2>
            <p className="text-xs text-[#a1a6b0] mt-0.5">
              Load an editable engineering template directly into your active workspace.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-[#a1a6b0] hover:text-white p-1.5 rounded hover:bg-[#23262c] cursor-pointer"
            aria-label="Close libraries"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="px-6 py-3 border-b border-[#222428] flex items-center gap-1 overflow-x-auto">
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`px-3 py-1.5 rounded-md text-xs font-medium whitespace-nowrap shrink-0 transition-colors cursor-pointer ${
                category === cat
                  ? 'bg-[#262930] text-[#f1f3f5]'
                  : 'text-[#a1a6b0] hover:text-[#f1f3f5] hover:bg-[#1f2126]'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="p-6 overflow-y-auto cad-scroll grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {visible.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => {
                onSelectPreset(preset);
                onClose();
              }}
              className="group text-left rounded-lg border border-[#2a2c31] bg-[#1c1e22] hover:border-[#10b981]/60 overflow-hidden flex flex-col transition-colors cursor-pointer"
            >
              <div className="h-32 bg-[#141517] overflow-hidden flex items-center justify-center border-b border-[#26282e]">
                {preset.image ? (
                  <img
                    src={preset.image}
                    alt={preset.title}
                    referrerPolicy="no-referrer"
                    className="w-full h-full object-cover group-hover:scale-[1.03] transition-transform duration-200"
                  />
                ) : (
                  <Box className="w-10 h-10 text-[#6f747e] group-hover:text-[#10b981] transition-colors" />
                )}
              </div>
              <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                <div className="space-y-1">
                  <div className="text-[11px] text-[#6f747e]">{preset.category}</div>
                  <h3 className="font-display text-sm font-semibold text-[#f1f3f5]">
                    {preset.title}
                  </h3>
                  <p className="text-xs text-[#a1a6b0] leading-relaxed">{preset.description}</p>
                </div>
                <div className="flex items-center justify-between text-xs text-[#10b981] font-medium">
                  <span className="font-mono text-[#6f747e] tabular-nums">
                    {preset.parameters.length} params
                  </span>
                  <span className="inline-flex items-center gap-1">
                    Load <ArrowRight className="w-3 h-3" />
                  </span>
                </div>
              </div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
