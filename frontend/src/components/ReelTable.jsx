import { Fragment, useState } from 'react';
import { Passage } from './Passage';
import { ReelStar } from './PersonalControls';
import { InstagramLink, LinkSavedBadge } from './InstagramLink';
import { ArrowUpRight, Check, Loader2, Minus, Plus } from 'lucide-react';
import { cleanActions, formatDate, isPending, STATUS_LABEL, summaryText } from '../lib/format';
import { NO_SPEECH_LINE, Thumb } from './ReelCard';
import { prefetchReel } from '../lib/reelCache';

// Category checkboxes beside the table (multi-select; none ticked = everything)
function FilterSidebar({ counts, cats, onToggleCat, onClear }) {
  return (
    <aside className="hidden min-[900px]:block w-[240px] shrink-0">
      <div className="sticky top-[calc(var(--nav-h)+16px)] bg-white rounded-lg border border-[var(--line-light)]">
        <div className="flex items-center justify-between px-4 pt-4 pb-3 border-b border-[var(--line-light)]">
          <span className="rd-label">Categories</span>
          {cats.size > 0 && (
            <button type="button" onClick={onClear} className="rd-mono bg-transparent border-0 cursor-pointer text-[var(--blue)]">clear</button>
          )}
        </div>
        <ul className="m-0 p-2 list-none max-h-[60vh] overflow-y-auto">
          {counts.map(([name, n]) => {
            const on = cats.has(name);
            return (
              <li key={name}>
                <label className="flex items-center gap-3 px-2 py-2 rounded cursor-pointer hover:bg-black/5">
                  <input type="checkbox" className="sr-only" checked={on} onChange={() => onToggleCat(name)} />
                  <span className={`w-[18px] h-[18px] rounded-[3px] border-2 flex items-center justify-center shrink-0 ${on ? 'bg-[var(--ink)] border-[var(--ink)] text-white' : 'border-black/35'}`}>
                    {on && <Check size={12} strokeWidth={3.5} />}
                  </span>
                  <span className="flex-1 text-[14px] font-medium leading-tight">{name}</span>
                  <span className="rd-mono text-black/45">{n}</span>
                </label>
              </li>
            );
          })}
        </ul>
      </div>
    </aside>
  );
}

export function ReelTable({ reels, library, counts, cats, onToggleCat, onClearCats, onOpen, selecting, selected, onToggle }) {
  const [open, setOpen] = useState(() => new Set());
  const flip = (id) => setOpen((prev) => {
    const next = new Set(prev);
    if (next.has(id)) next.delete(id); else next.add(id);
    return next;
  });

  return (
    <div className="flex gap-6 items-start">
      <FilterSidebar counts={counts} cats={cats} onToggleCat={onToggleCat} onClear={onClearCats} />

      <div className="flex-1 min-w-0 bg-white rounded-lg border border-[var(--line-light)] overflow-hidden">
        {/* Size columns from the available width, even with long titles and handles. */}
        <table className="w-full table-fixed border-collapse text-left">
          <thead>
            <tr className="border-b-2 border-[var(--ink)]">
              {/* Claim the remaining width even when an expanded row spans hidden columns. */}
              <th className="rd-label w-full px-4 py-3">Reels</th>
              <th className="rd-label px-4 py-3 hidden md:table-cell w-[190px]">Category</th>
              <th className="rd-label px-4 py-3 hidden sm:table-cell w-[110px]">Saved</th>
              {!selecting && <th className="relative w-12 sm:w-16"><span className="sr-only">Expand</span></th>}
            </tr>
          </thead>
          <tbody>
            {reels.map((r) => {
              const expanded = open.has(r.id);
              const pending = isPending(r);
              const linkOnly = r.status === 'failed' && r.link_only;
              const isSel = selected.has(r.id);
              const actions = expanded ? cleanActions(r.action_items).slice(0, 6) : [];
              return (
                <Fragment key={r.id}>
                  <tr
                    className={`border-b border-[var(--line-light)] cursor-pointer transition-colors ${isSel ? 'bg-[var(--blue-soft)]' : 'hover:bg-black/[0.03]'}`}
                    onClick={() => (selecting ? onToggle(r.id) : flip(r.id))}
                  >
                    <td className="pl-3 pr-1 sm:px-4 py-3">
                      <div className="flex items-center gap-3 min-w-0">
                        {selecting && (
                          <span className={`w-[20px] h-[20px] rounded-[3px] border-2 flex items-center justify-center shrink-0 ${isSel ? 'bg-[var(--blue)] border-[var(--blue)] text-white' : 'border-black/35'}`}>
                            {isSel && <Check size={13} strokeWidth={3.5} />}
                          </span>
                        )}
                        <Thumb reel={r} style={{ width: 34, height: 44 }} />
                        <div className="min-w-0 flex-1">
                          <div className="font-semibold text-[15px] leading-snug line-clamp-2 [overflow-wrap:anywhere]">
                            {pending ? <span className="inline-flex items-center gap-2"><Loader2 size={14} className="animate-spin" />{STATUS_LABEL[r.status]}…</span> : r.title}
                          </div>
                          <div className="rd-mono text-black/50 truncate">
                            {linkOnly ? <span className="md:hidden text-amber-800">Link saved</span> : <>
                              {r.author ? `@${r.author}` : r.status === 'failed' ? 'failed' : ''}
                              <span className="md:hidden">{r.author || r.status === 'failed' ? ' · ' : ''}{r.category}</span>
                            </>}
                          </div>
                          {r.match && <Passage match={r.match} />}
                        </div>
                        {!selecting && <ReelStar id={r.id} library={library} />}
                      </div>
                    </td>
                    <td className="px-4 py-3 hidden md:table-cell">
                      {linkOnly ? <LinkSavedBadge /> : <span className="rd-pill rd-pill-soft max-w-full h-auto min-h-7 whitespace-normal [overflow-wrap:anywhere]">{r.category}</span>}
                    </td>
                    <td className="px-4 py-3 hidden sm:table-cell rd-mono text-black/60">{formatDate(r.created_at)}</td>
                    {!selecting && (
                      <td className="pr-3 py-3 text-right">
                        <span className="inline-flex items-center justify-center w-8 h-8 rounded-full border-[1.5px] border-[var(--ink)]" aria-label={expanded ? 'Collapse' : 'Expand'}>
                          {expanded ? <Minus size={15} /> : <Plus size={15} />}
                        </span>
                      </td>
                    )}
                  </tr>
                  {expanded && !selecting && (
                    <tr className="border-b border-[var(--line-light)] bg-[#f6f6f4]">
                      <td colSpan={4} className="px-4 py-4">
                        <div className="flex flex-col gap-3 max-w-[760px] [overflow-wrap:anywhere]">
                          <p className="m-0 text-[15px] text-black/75">
                            {linkOnly ? r.error_message : r.no_speech && !r.from_caption
                              ? NO_SPEECH_LINE
                              : summaryText(r.summary) || r.preview_text || r.error_message || 'No summary yet.'}
                          </p>
                          {actions.length > 0 && (
                            <div className="flex flex-wrap gap-1.5">
                              {actions.map((a, i) => <span key={i} className="rd-pill rd-pill-soft max-w-full h-auto min-h-7 whitespace-normal">{a.text.length > 48 ? `${a.text.slice(0, 46)}…` : a.text}</span>)}
                            </div>
                          )}
                          <div className="flex flex-wrap items-center gap-2">
                            {linkOnly && <InstagramLink url={r.reel_url} light />}
                            <button type="button" className={`rd-btn rd-btn-sm ${linkOnly ? 'rd-btn-line' : 'rd-btn-ink'}`} onPointerEnter={() => prefetchReel(r)} onPointerDown={() => prefetchReel(r)} onFocus={() => prefetchReel(r)} onClick={(e) => { e.stopPropagation(); onOpen(r.id); }}>
                              {linkOnly ? 'View details' : 'Open reel'} <ArrowUpRight size={15} />
                            </button>
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
