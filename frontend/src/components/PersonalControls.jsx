import { useState } from 'react';
import { Bookmark, LockKeyhole, Pencil, Star } from 'lucide-react';
import { Highlight } from './Passage';
import { linkify } from '../lib/format';

export function Favourite({ active, disabled, onChange, noun = 'reel' }) {
  const label = (active ? 'Remove ' : 'Add ') + noun + (active ? ' from favourites' : ' to favourites');
  return (
    <button type="button" title={label} aria-label={label} aria-pressed={active} disabled={disabled}
      className="shrink-0 w-9 h-9 grid place-items-center rounded-full hover:bg-current/10 disabled:opacity-50"
      onClick={e => { e.stopPropagation(); onChange(!active); }}>
      <Star size={19} fill={active ? 'currentColor' : 'none'} />
    </button>
  );
}

export function ReelStar({ library, id }) {
  const row = library?.reels?.[id];
  return row && <Favourite active={row.favourite} disabled={library.busy[id]}
    onChange={favourite => library.edit(id, { favourite })} />;
}

export function LibraryStatus({ library }) {
  if (library.error) return (
    <p role="alert" className="text-sm my-3">Couldn’t sync your library.{' '}
      <button type="button" className="font-semibold underline" onClick={library.refresh}>Retry</button>
    </p>
  );
  return !library.ready && <p role="status" className="rd-mono my-3">Loading notes, tools and steps…</p>;
}

export function PersonalControls({ id, library, match }) {
  const [draft, setDraft] = useState(null);
  const row = library.reels?.[id];
  if (!row) return <LibraryStatus library={library} />;
  const busy = library.busy[id];
  const matched = match?.field === 'note';
  return (
    <section className="my-6 border border-white/15 rounded-lg p-4 bg-white/[.035]" id={matched ? 'matched-passage' : undefined}>
      <div className="flex gap-2 items-center">
        <LockKeyhole size={14} className="shrink-0 text-white/60" />
        <h3 className="rd-label flex-1">Why I saved this</h3>
        <ReelStar id={id} library={library} />
      </div>
      {draft === null ? <>
        {row.note && <p className="mt-2 whitespace-pre-wrap [overflow-wrap:anywhere] text-[15px]">
          <Highlight text={row.note} terms={matched ? match.terms : []} />
        </p>}
        <button type="button" className="inline-flex items-center gap-2 text-sm font-semibold text-white/80 hover:text-white py-2"
          onClick={() => setDraft(row.note)}><Pencil size={14} />{row.note ? 'Edit note' : 'Add private note'}</button>
      </> : <form onSubmit={async e => {
        e.preventDefault();
        if (await library.edit(id, { note: draft })) setDraft(null);
      }}>
        <textarea autoFocus aria-label="Why I saved this" maxLength={2000} rows={4} value={draft} disabled={busy}
          className="mt-2 w-full rounded bg-black/50 border border-white/25 p-3 text-base" placeholder="What do you want to remember?"
          onChange={e => setDraft(e.target.value)} />
        <div className="flex items-center flex-wrap gap-2 mt-2">
          <button className="rd-btn rd-btn-sm rd-btn-blue" disabled={busy || draft.trim() === row.note}>
            {draft.trim() || !row.note ? 'Save note' : 'Delete note'}
          </button>
          <button type="button" className="rd-btn rd-btn-sm rd-btn-ghost" disabled={busy} onClick={() => setDraft(null)}>Cancel</button>
          <span className="rd-mono text-white/60 ml-auto">{draft.length}/2000</span>
        </div>
      </form>}
    </section>
  );
}

export function StepRow({ id, step, library }) {
  const update = body => library.edit(id, { step_key: step.key, ...body });
  const label = step.kept ? 'Remove from saved steps' : 'Save step';
  return (
    <div className="flex items-start gap-3">
      <input type="checkbox" className="shrink-0 w-5 h-5 mt-2 accent-[var(--blue)] cursor-pointer"
        checked={step.done} aria-label={step.text} disabled={library.busy[id]} onChange={e => update({ done: e.target.checked })} />
      <div className="flex-1 min-w-0 py-1.5 text-[15px] [overflow-wrap:anywhere]">
        <span className={step.done ? 'line-through opacity-60' : ''}>{linkify(step.text)}</span>
        {step.previous && <span className="rd-mono block opacity-65">From an earlier version</span>}
      </div>
      <button type="button" className="grid place-items-center shrink-0 w-9 h-9 rounded-full hover:bg-current/10"
        disabled={library.busy[id]} title={label} aria-label={label} aria-pressed={step.kept} onClick={() => update({ kept: !step.kept })}>
        <Bookmark size={18} fill={step.kept ? 'currentColor' : 'none'} />
      </button>
    </div>
  );
}
