import { useMemo, useState } from 'react';
import {
  ArrowDownWideNarrow, ArrowUpRight, BookmarkCheck, Check, ChevronDown, Clapperboard,
  ExternalLink, UsersRound, Wrench,
} from 'lucide-react';
import { creatorsFor } from '../lib/vaultSearch';
import { cardTone, formatDate } from '../lib/format';
import { Favourite, LibraryStatus, StepRow } from './PersonalControls';

export function VaultTabs({ view, change, vault }) {
  const { reels, library } = vault;
  const creators = useMemo(() => creatorsFor(reels).length, [reels]);
  const kept = useMemo(() => library.reels && reels.reduce((count, reel) =>
    count + (library.reels[reel.id]?.steps.filter(step => step.kept).length ?? 0), 0), [reels, library.reels]);
  const tabs = [
    ['Reels', Clapperboard, reels.length], ['Tools', Wrench, library.tools?.length],
    ['Creators', UsersRound, creators], ['Saved steps', BookmarkCheck, kept],
  ];
  return (
    <div role="group" aria-label="Vault sections" className="mb-4 grid grid-cols-2 min-[720px]:grid-cols-4 gap-2 md:gap-3">
      {tabs.map(([tab, Icon, count]) => (
        <button type="button" key={tab} aria-pressed={view === tab} onClick={() => change(tab)}
          aria-label={tab} className={'flex items-center gap-1.5 min-[420px]:gap-2 lg:gap-3 px-2 min-[420px]:px-3 lg:px-5 ' +
            'min-h-12 md:min-h-16 rounded-lg border font-bold text-sm lg:text-lg transition-colors ' +
            'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white ' +
            (view === tab ? 'bg-[var(--blue)] border-[var(--blue)] text-white' :
              'bg-[#191919] text-white border-white/25 hover:border-white/70 hover:bg-white/15')}>
          <Icon className="shrink-0 size-4 md:size-5 lg:size-6" aria-hidden="true" />
          <span className="whitespace-nowrap">{tab}</span>
          <span aria-hidden="true" className={'ml-auto hidden min-[360px]:inline-block min-w-5 rounded-full px-1 min-[420px]:px-2 py-0.5 text-[11px] lg:text-sm tabular-nums ' +
            (view === tab ? 'bg-white text-[var(--blue)]' : 'bg-white/10 text-white/80')}>
            {count ?? '–'}
          </span>
        </button>
      ))}
    </div>
  );
}

function Source({ reel, open }) {
  if (!reel) return null;
  return (
    <button type="button" onClick={() => open(reel.id)}
      className="flex w-full items-center justify-between gap-3 border-t border-current/20 py-3 text-left text-sm hover:underline">
      <span className="min-w-0">{reel.title || 'Open reel'}
        {reel.author && <span className="block opacity-90">@{reel.author.replace(/^@/, '')}</span>}
      </span>
      <ArrowUpRight size={16} className="shrink-0" aria-hidden="true" />
    </button>
  );
}

function ToolCard({ item, library, byId, open, tone }) {
  const update = body => library.editTool(item, body);
  const website = /^https?:\/\//i.test(item.website || '') ? item.website : null;
  return <>
    <div className="flex items-center justify-between gap-3 mb-4">
      <span className="rd-pill h-auto min-h-7 whitespace-normal">{item.category || 'Other'}</span>
      <Favourite noun="tool" active={item.favourite} onChange={favourite => update({ favourite })} />
    </div>
    <h3 className="rd-title text-2xl">{item.name}</h3>
    <p className="mt-2 mb-5 text-[15px] opacity-90">
      {item.purpose || (item.context ? 'Featured in “' + item.context + '”' : 'See the source reel for details.')}
    </p>
    <div className="mt-auto flex items-center flex-wrap gap-4">
      <button type="button" aria-pressed={item.tried} onClick={() => update({ tried: !item.tried })}
        className={`rd-btn rd-btn-sm ${!item.tried ? 'rd-btn-line' : tone === 'is-white' ? 'rd-btn-blue' : 'rd-btn-white'}`}>
        {item.tried && <Check size={16} aria-hidden="true" />}{item.tried ? 'Tried' : 'Mark tried'}
      </button>
      {website && <a className="inline-flex items-center gap-1 text-sm font-semibold hover:underline py-2"
        href={website} target="_blank" rel="noopener noreferrer">
        Website <ExternalLink size={15} aria-hidden="true" />
      </a>}
    </div>
    <details className="group mt-4 border-t border-current/20 -mb-2">
      <summary className="flex items-center cursor-pointer gap-2 min-h-11 list-none text-sm font-semibold [&::-webkit-details-marker]:hidden">
        <Clapperboard size={16} aria-hidden="true" />
        {item.sources.length} source {item.sources.length === 1 ? 'reel' : 'reels'}
        <ChevronDown size={17} className="ml-auto group-open:rotate-180" aria-hidden="true" />
      </summary>
      {item.sources.map(id => <Source key={id} reel={byId.get(id)} open={open} />)}
    </details>
  </>;
}

function CreatorCard({ item, byId, open, showCreator, tone }) {
  const { name, handle, sources, topics, latest } = item;
  return <>
    <div className="flex items-center justify-between gap-2 mb-5">
      <span className="rd-pill">
        <Clapperboard size={15} aria-hidden="true" />{sources.length} {sources.length === 1 ? 'save' : 'saves'}
      </span>
      {latest && <span className="rd-mono opacity-90">Latest {formatDate(latest)}</span>}
    </div>
    <h3 className="rd-title text-[22px]">{name}</h3>
    <p className="mt-2 mb-5 text-[15px] opacity-90">{[...topics].join(' · ')}</p>
    {handle ? <button type="button" onClick={() => showCreator(handle)}
      className={`rd-btn rd-btn-sm mt-auto self-start ${tone === 'is-white' ? 'rd-btn-ink' : 'rd-btn-white'}`}>
      View reels <ArrowUpRight size={16} aria-hidden="true" />
    </button> : <Source reel={byId.get(sources[0])} open={open} />}
  </>;
}

export function Directory({ view, vault, query = '', open, showCreator }) {
  const { reels, library } = vault;
  const [filter, setFilter] = useState('All');
  const [sort, setSort] = useState('count');
  const byId = useMemo(() => new Map(reels.map(r => [r.id, r])), [reels]);
  const tools = view === 'Tools';
  const creators = view === 'Creators';
  const items = useMemo(() => {
    if (creators) return creatorsFor(reels);
    if (tools) return library.tools || [];
    return reels.flatMap(r => (library.reels?.[r.id]?.steps || []).filter(step => step.kept)
      .map(step => ({ key: r.id + '-' + step.key, step, reel: r })));
  }, [creators, tools, reels, library.tools, library.reels]);

  const q = query.toLowerCase().trim();
  const visible = items.filter(item => {
    if (filter === 'Favourites' && !item.favourite) return false;
    if (filter === 'Tried' && !item.tried) return false;
    if (filter === 'Untried' && item.tried) return false;
    if (filter === 'Unfinished' && item.step.done) return false;
    return !q || [item.name, item.purpose, item.context, item.category, item.website, ...(item.topics || []),
      item.step?.text, item.reel?.title, item.reel?.author].join(' ').toLowerCase().includes(q);
  });
  if (sort === 'name') visible.sort((a, b) => a.name.localeCompare(b.name));
  else if (tools || (creators && sort === 'least')) {
    const direction = sort === 'least' ? 1 : -1;
    visible.sort((a, b) => direction * (a.sources.length - b.sources.length) ||
      (tools ? a.name.localeCompare(b.name) : b.latest.localeCompare(a.latest)));
  }
  const filters = tools ? ['All', 'Favourites', 'Tried', 'Untried'] : ['All', 'Unfinished'];
  return (
    <section className="rd-paper min-h-[70vh]" aria-label={view}>
      <div className="rd-wrap pt-7 md:pt-10 pb-32">
        <div className="flex flex-wrap items-center lg:items-end gap-x-4 gap-y-4 mb-6 md:mb-8">
          <h2 className="rd-display text-[clamp(36px,6vw,76px)] mr-auto">
            {view}<span className="ml-2 md:ml-3 text-[var(--blue)]" aria-live="polite">{visible.length}</span>
          </h2>
          {!creators && <div className={`flex flex-wrap gap-2 ${tools ? 'max-lg:order-last max-lg:w-full' : ''}`} role="group" aria-label="Filter">
            {filters.map(label => <button type="button" key={label} className="rd-chip max-sm:px-2 max-sm:text-[13px]"
              aria-pressed={filter === label} onClick={() => setFilter(label)}>{label}</button>)}
          </div>}
          {(tools || creators) && <label className="relative flex items-center">
            <ArrowDownWideNarrow className="absolute left-3 pointer-events-none hidden sm:block" size={17} aria-hidden="true" />
            <select aria-label="Sort by" className="h-10 rounded border border-current pl-3 sm:pl-9 pr-8 text-sm font-semibold appearance-none cursor-pointer bg-white"
              value={sort} onChange={e => setSort(e.target.value)}>
              <option value="count">{tools ? 'Most reels' : 'Most saves'}</option>
              <option value="least">{tools ? 'Fewest reels' : 'Fewest saves'}</option>
              <option value="name">Name A–Z</option>
            </select>
            <ChevronDown className="absolute right-2 pointer-events-none" size={16} aria-hidden="true" />
          </label>}
        </div>
        {!creators && <LibraryStatus library={library} />}
        {(creators || library.ready) && (visible.length === 0 ?
          <div className="rounded-lg bg-white p-6">
            <p>{q || filter !== 'All' ? 'No matches. Try a different search or filter.' :
              tools ? 'Tools mentioned in your saved reels will appear here.' : creators ? 'Creators will appear here when you save reels.' : 'Bookmark a step in a reel’s checklist to keep it here.'}</p>
            {filter !== 'All' && <button type="button" className="rd-btn rd-btn-sm rd-btn-ink mt-4" onClick={() => setFilter('All')}>Show all</button>}
          </div> :
          <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 has-[details[open]]:items-start">
            {visible.map((item, i) => {
              const tone = cardTone(i);
              if (!tools && !creators) return (
                <article key={item.key} className="min-w-0 flex flex-col gap-4 rounded-lg bg-white px-5 pt-4 pb-1 [overflow-wrap:anywhere] self-start">
                  <StepRow library={library} id={item.reel.id} step={item.step} />
                  <Source reel={item.reel} open={open} />
                </article>
              );
              return (
                <article key={item.key} className={`rd-card ${tone} min-w-0 min-h-0 cursor-default [overflow-wrap:anywhere] [&.is-blue_:focus-visible]:outline-white`}>
                  {tools ? <ToolCard item={item} tone={tone} library={library} byId={byId} open={open} /> :
                    <CreatorCard item={item} tone={tone} byId={byId} open={open} showCreator={showCreator} />}
                </article>
              );
            })}
          </div>)}
      </div>
    </section>
  );
}
