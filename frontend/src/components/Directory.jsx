import { useMemo, useState } from 'react';
import { ArrowUpRight, Check, ExternalLink, Search } from 'lucide-react';
import { creatorsFor } from '../lib/vaultSearch';
import { formatDate } from '../lib/format';
import { Favourite, LibraryStatus, StepRow } from './PersonalControls';

export function VaultTabs({ view, change }) {
  return (
    <div role="group" aria-label="Vault sections" className="mb-4 flex flex-wrap gap-x-5 gap-y-1 border-b border-white/15">
      {['Reels', 'Tools', 'Creators', 'Saved steps'].map(tab => (
        <button type="button" key={tab} aria-pressed={view === tab} onClick={() => change(tab)}
          className={'pb-3 pt-1 text-sm font-semibold border-b-[3px] ' +
            (view === tab ? 'text-white border-[var(--blue)]' : 'text-white/60 border-transparent hover:text-white')}>
          {tab}
        </button>
      ))}
    </div>
  );
}

function Source({ reel, open }) {
  return <button type="button" onClick={() => open(reel.id)}
    className="text-left flex gap-2 items-center w-full py-2.5 border-t border-black/10 text-sm hover:underline">
    <span className="flex-1 min-w-0">{reel.title}{reel.author && <span className="block opacity-65">@{reel.author}</span>}</span>
    <ArrowUpRight size={15} className="shrink-0" />
  </button>;
}

function ToolCard({ item, library, byId, open }) {
  const busy = library.busy[item.key];
  const update = body => library.editTool(item, body);
  const sources = item.sources.map(id => byId.get(id)).filter(Boolean);
  return <>
    <div className="flex items-center gap-2 justify-between">
      <span className="rd-label text-black/60">{item.category || 'Other'}</span>
      <Favourite noun="tool" active={item.favourite} disabled={busy} onChange={favourite => update({ favourite })} />
    </div>
    <h3 className="font-bold text-2xl leading-tight">{item.name}</h3>
    <p className="mt-2 mb-5 text-[15px] text-black/70">{item.purpose || (item.context ? 'Featured in “' + item.context + '”' : 'See the source reel for details.')}</p>
    <div className="mt-auto flex flex-wrap items-center gap-3 mb-4">
      <button type="button" className={'rd-btn rd-btn-sm ' + (item.tried ? 'rd-btn-blue' : 'rd-btn-line')}
        aria-pressed={item.tried} onClick={() => update({ tried: !item.tried })} disabled={busy}>
        {item.tried ? <><Check size={15} /> Tried</> : 'Mark tried'}
      </button>
      {item.website && <a className="inline-flex items-center gap-1 text-[var(--blue)] font-semibold text-sm hover:underline"
        href={item.website} target="_blank" rel="noopener noreferrer">Website <ExternalLink size={14} /></a>}
    </div>
    <details>
      <summary className="cursor-pointer py-2 border-t border-black/15 font-semibold text-sm">{sources.length} source {sources.length === 1 ? 'reel' : 'reels'}</summary>
      {sources.map(r => <Source key={r.id} reel={r} open={open} />)}
    </details>
  </>;
}

export function Directory({ view, vault, query, open, showCreator }) {
  const { reels, library } = vault;
  const [filter, setFilter] = useState('All');
  const byId = useMemo(() => new Map(reels.map(r => [r.id, r])), [reels]);
  const tools = view === 'Tools';
  const creators = view === 'Creators';
  const items = useMemo(() => {
    if (creators) return creatorsFor(reels);
    if (tools) return (library.tools || []).filter(t => t.sources.some(id => byId.has(id)))
      .sort((a, b) => b.sources.length - a.sources.length || a.name.localeCompare(b.name));
    return reels.flatMap(r => (library.reels?.[r.id]?.steps || []).filter(step => step.kept)
      .map(step => ({ key: r.id + '-' + step.key, step, reel: r })));
  }, [creators, tools, reels, byId, library.tools, library.reels]);

  const visible = items.filter(item => {
    if (filter === 'Favourites' && !item.favourite) return false;
    if (filter === 'Tried' && !item.tried) return false;
    if (filter === 'Untried' && item.tried) return false;
    if (filter === 'Unfinished' && item.step.done) return false;
    const text = [item.name, item.purpose, item.category, item.website, ...(item.topics || []),
      item.step?.text, item.reel?.title, item.reel?.author].join(' ').toLowerCase();
    return text.includes(query.toLowerCase().trim());
  });
  const filters = tools ? ['All', 'Favourites', 'Tried', 'Untried'] : ['All', 'Unfinished'];
  return (
    <section className="rd-paper min-h-[70vh]">
      <div className="rd-wrap pt-7 md:pt-10 pb-32">
        <div className="flex flex-wrap items-center justify-between gap-5 mb-6">
          <h2 className="rd-display text-[clamp(38px,6vw,70px)]">{view} <span className="text-[var(--blue)]">{visible.length}</span></h2>
          {!creators && <div className="flex flex-wrap gap-2">
            {filters.map(label => <button key={label} className="rd-chip" aria-pressed={filter === label} onClick={() => setFilter(label)}>{label}</button>)}
          </div>}
        </div>
        {!creators && <LibraryStatus library={library} />}
        {(creators || library.ready) && (visible.length === 0 ?
          <p className="rounded-lg bg-white p-6">{query || filter !== 'All' ? 'No matches. Try a different search or filter.' :
            tools ? 'Tools mentioned in your saved reels will appear here.' : 'Bookmark a step in a reel’s checklist to keep it here.'}</p> :
          <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 items-start">
            {visible.map(item => <article key={item.key} className="min-w-0 flex flex-col rounded-lg bg-white p-5 border border-black/10 [overflow-wrap:anywhere]">
              {tools ? <ToolCard item={item} library={library} byId={byId} open={open} /> : creators ? <>
                <h3 className="font-bold text-xl">{item.name}</h3>
                <div className="rd-mono mt-2 text-black/60">{item.sources.length} {item.sources.length === 1 ? 'save' : 'saves'} · Latest {formatDate(item.latest)}</div>
                <div className="mt-4 mb-5 text-sm">{[...item.topics].join(' · ')}</div>
                {item.handle ? <button className="rd-btn rd-btn-sm rd-btn-ink self-start" onClick={() => showCreator(item.handle)}>View reels <Search size={14} /></button>
                  : <Source reel={byId.get(item.sources[0])} open={open} />}
              </> : <>
                <StepRow library={library} id={item.reel.id} step={item.step} />
                <div className="mt-3"><Source reel={item.reel} open={open} /></div>
              </>}
            </article>)}
          </div>)}
      </div>
    </section>
  );
}
