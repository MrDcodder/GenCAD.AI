import { useEffect, useMemo, useRef, useState } from 'react';
import { Box, Command, Download, Eye, Layers, Plus, RotateCcw, Search, X } from 'lucide-react';
import { NamedView } from '../types/cad';

export interface CommandItem {
  id: string;
  label: string;
  group: string;
  shortcut?: string;
  action: () => void;
}

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  onNewProject: () => void;
  onOpenLibraries: () => void;
  onExportStl: () => void;
  onExportKcl: () => void;
  onSetView: (view: NamedView) => void;
  onTogglePlanes: () => void;
  onToggleGrid: () => void;
  onResetBox: () => void;
}

export function CommandPalette({
  open,
  onClose,
  onNewProject,
  onOpenLibraries,
  onExportStl,
  onExportKcl,
  onSetView,
  onTogglePlanes,
  onToggleGrid,
  onResetBox,
}: CommandPaletteProps) {
  const [query, setQuery] = useState('');
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open]);

  const items = useMemo<CommandItem[]>(
    () => [
      { id: 'new', label: 'New blank design', group: 'Project', shortcut: 'N', action: onNewProject },
      { id: 'lib', label: 'Open Libraries & templates', group: 'Project', action: onOpenLibraries },
      { id: 'reset', label: 'Reset to 10 mm reference Box', group: 'Project', action: onResetBox },
      { id: 'stl', label: 'Export STL mesh', group: 'Export', action: onExportStl },
      { id: 'kcl', label: 'Export main.kcl script', group: 'Export', action: onExportKcl },
      { id: 'iso', label: 'View: Isometric', group: 'Camera', action: () => onSetView('isometric') },
      { id: 'front', label: 'View: Front', group: 'Camera', action: () => onSetView('front') },
      { id: 'back', label: 'View: Back', group: 'Camera', action: () => onSetView('back') },
      { id: 'top', label: 'View: Top', group: 'Camera', action: () => onSetView('top') },
      { id: 'right', label: 'View: Right', group: 'Camera', action: () => onSetView('right') },
      { id: 'planes', label: 'Toggle all datum planes (XZ/XY/YZ)', group: 'Display', action: onTogglePlanes },
      { id: 'grid', label: 'Toggle viewport grid', group: 'Display', action: onToggleGrid },
    ],
    [onNewProject, onOpenLibraries, onResetBox, onExportStl, onExportKcl, onSetView, onTogglePlanes, onToggleGrid]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (i) => i.label.toLowerCase().includes(q) || i.group.toLowerCase().includes(q)
    );
  }, [items, query]);

  if (!open) return null;

  const iconFor = (group: string) => {
    if (group === 'Project') return <Plus className="w-3.5 h-3.5 text-[#10b981]" />;
    if (group === 'Export') return <Download className="w-3.5 h-3.5 text-[#93c5fd]" />;
    if (group === 'Camera') return <Eye className="w-3.5 h-3.5 text-[#a1a6b0]" />;
    if (group === 'Display') return <Layers className="w-3.5 h-3.5 text-[#a1a6b0]" />;
    return <Box className="w-3.5 h-3.5 text-[#a1a6b0]" />;
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/65 flex items-start justify-center pt-24 px-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg rounded-lg border border-[#2f3238] bg-[#18191c] shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 px-4 py-3 border-b border-[#26282e]">
          <Search className="w-4 h-4 text-[#6f747e] shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') onClose();
              if (e.key === 'Enter' && filtered[0]) {
                filtered[0].action();
                onClose();
              }
            }}
            placeholder="Search CAD commands, views, and exports..."
            className="w-full bg-transparent text-sm text-[#f1f3f5] placeholder-[#6f747e] focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            className="text-[#6f747e] hover:text-[#f1f3f5] p-1 cursor-pointer"
            aria-label="Close commands"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-72 overflow-y-auto cad-scroll py-1">
          {filtered.length === 0 ? (
            <div className="px-4 py-8 text-center text-xs text-[#6f747e]">
              No matching commands found.
            </div>
          ) : (
            filtered.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  item.action();
                  onClose();
                }}
                className="w-full px-4 py-2.5 flex items-center justify-between gap-3 text-left text-xs text-[#d4d7de] hover:bg-[#23262c] transition-colors cursor-pointer"
              >
                <span className="flex items-center gap-3">
                  {iconFor(item.group)}
                  <span>{item.label}</span>
                </span>
                <span className="text-[11px] text-[#6f747e] flex items-center gap-2">
                  <span>{item.group}</span>
                  {item.shortcut && (
                    <kbd className="font-mono px-1.5 py-0.5 rounded bg-[#23262c] text-[#a1a6b0]">
                      {item.shortcut}
                    </kbd>
                  )}
                </span>
              </button>
            ))
          )}
        </div>

        <div className="px-4 py-2 border-t border-[#26282e] flex items-center justify-between text-[11px] text-[#6f747e]">
          <span className="flex items-center gap-1.5">
            <Command className="w-3 h-3" /> Press Enter to execute
          </span>
          <button
            type="button"
            onClick={() => {
              onResetBox();
              onClose();
            }}
            className="inline-flex items-center gap-1 hover:text-[#d4d7de] cursor-pointer"
          >
            <RotateCcw className="w-3 h-3" /> Reset view
          </button>
        </div>
      </div>
    </div>
  );
}
