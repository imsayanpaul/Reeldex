import { useMemo, useState } from 'react';
import { ArrowUpRight, Bookmark, CalendarDays, Check, Clock3, Search, SlidersHorizontal, X } from 'lucide-react';
import { creatorHandle, defaults } from '../lib/vaultSearch';
import { Thumb } from './ReelCard';
import { Device } from './Device';
import { formatDate } from '../lib/format';

function Filter({ label, value, options, change, type }) {
  const style = "min-w-0 w-full h-10 rounded px-2 text-sm bg-white text-black border border-black/20";
  return (
    <label className="flex flex-col min-w-0 gap-1">
      <span className="rd-label">{label}</span>
      {type ? <input type={type} aria-label={label} value={value} onChange={e => change(e.target.value)} className={style} />
        : <select aria-label={label} value={value} onChange={e => change(e.target.value)} className={style}>
          {options.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
        </select>}
    </label>
  );
}

export function SearchBar({ query, change, reels, collections, filters, setFilters, clear, active }) {
  const [show, toggle] = useState(false);
  const choices = useMemo(() => {
    const values = key => [...new Set(reels.map(r => r[key]).filter(Boolean))].sort();
    const display = Intl.DisplayNames && new Intl.DisplayNames(['en'], { type: 'language' });
    return {
      creator: [...new Set(reels.map(creatorHandle).filter(Boolean))].sort().map(v => [v, '@' + v]),
      language: values('language').map(v => [v, v === 'no-audio' ? 'No audio' : v === 'und' ? 'Unknown' : /^[a-z]{2,3}$/i.test(v) ? display?.of(v) || v : v]),
    };
  }, [reels]);
  const field = key => ({ value: filters[key], change: v => setFilters(prev => ({ ...prev, [key]: v })) });
  return (
    <div>
      <div className="flex items-stretch gap-2 text-[var(--ink)]">
        <div className="relative flex-1 min-w-0">
          <Search size={19} className="absolute left-4 top-1/2 -translate-y-1/2 text-black/50 pointer-events-none" />
          <input className="rd-input [&::-webkit-search-cancel-button]:hidden" style={{ paddingLeft: 46, paddingRight: 40 }} type="search" maxLength={200}
            placeholder="Search reels and notes" aria-label="Search reels"
            value={query} onChange={e => change(e.target.value)} />
          {query && <button type="button" onClick={() => change('')} className="absolute right-1 top-1/2 -translate-y-1/2 w-9 h-9 grid place-items-center bg-white rounded" aria-label="Clear search"><X size={16} /></button>}
        </div>
        <button type="button" aria-label="Filters" aria-expanded={show} className="rd-btn rd-btn-white !border-black/30 !px-4" onClick={() => toggle(!show)}>
          <SlidersHorizontal size={18} /><span className="hidden sm:inline">Filters</span>
          {active > 0 && <span className="text-[var(--blue)] font-bold">{active}</span>}
        </button>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {[['favourites', 'Favourites'], ['unfinished', 'Unfinished'], ['notes', 'With notes']].map(([key, label]) => (
          <button key={key} type="button" className={'px-3 py-2 text-sm font-semibold rounded-full border ' +
            (filters[key] ? 'bg-[var(--blue)] text-white border-transparent' : 'border-current/25 hover:underline')}
            aria-pressed={filters[key]} onClick={() => field(key).change(!filters[key])}>
            {filters[key] && '✓ '}{label}
          </button>
        ))}
        {filters.creator && <button className="rd-btn rd-btn-sm rd-btn-blue max-w-full" onClick={() => field('creator').change('')}>
          <span className="truncate">@{filters.creator}</span><X size={14} />
        </button>}
      </div>
      {show && (
        <div className="mt-3 rounded-lg p-4 bg-white text-black grid grid-cols-2 md:grid-cols-3 gap-3">
          <Filter label="Creator" options={[[ '', 'All creators'], ...choices.creator]} {...field('creator')} />
          <Filter label="Language" options={[[ '', 'All languages'], ...choices.language]} {...field('language')} />
          <Filter label="Collection" options={[[ '', 'All collections'], ...collections.map(c => [String(c.id), c.name])]} {...field('collection')} />
          <Filter label="Saved from" type="date" {...field('from')} />
          <Filter label="Saved through" type="date" {...field('to')} />
          <Filter label="Sort by" options={[['relevance', query ? 'Most relevant' : 'Default'], ['newest', 'Newest first'], ['oldest', 'Oldest first']]} {...field('sort')} />
          {filters.from && filters.to && filters.from > filters.to && <span role="alert" className="col-span-2 text-sm text-red-700">Choose an end date after the start date.</span>}
          <div className="col-span-full flex items-center justify-end gap-3">
            <button type="button" className="rd-btn rd-btn-line rd-btn-sm" onClick={clear}>Reset filters</button>
            <button type="button" className="rd-btn rd-btn-ink rd-btn-sm" onClick={() => toggle(false)}>Done</button>
          </div>
        </div>
      )}
      {!show && active > 0 && <button type="button" className="flex items-center gap-2 mt-3 rd-label underline" onClick={clear}>
        <X size={14} /> Clear {active} {active === 1 ? 'filter' : 'filters'}
      </button>}
    </div>
  );
}

export function VaultHome({ vault, onRecap, children, rediscovery, fresh, filters, setFilters, recent, onOpen, saveBar, onLink, browsing }) {
  const [saving, setSaving] = useState(false);
  const [resume, setResume] = useState(false);
  const { reels, session, stats } = vault;
  const opened = recent.map(id => reels.find(r => r.id === id)).filter(Boolean);
  const continuing = resume && opened.length > 0;
  const latest = continuing ? opened : reels;
  return (
    <section className="rd-ink-grid">
      <div className="rd-wrap pt-7 pb-7 md:pt-10 md:pb-9">
        <div className="flex items-center gap-3 justify-between mb-3">
          <h1 className="rd-display text-[clamp(34px,6vw,76px)]">Your vault<span className="text-[var(--blue)]">.</span></h1>
          <button type="button" className="rd-btn rd-btn-blue shrink-0 !px-3" aria-expanded={saving} onClick={() => setSaving(!saving)}>
            {saving ? <X size={16} /> : <Bookmark size={16} />}{saving ? 'Close' : 'Save reel'}
          </button>
        </div>
        <div className="mb-5 flex items-center flex-wrap gap-x-5 gap-y-3">
          <button className="inline-flex gap-2 items-center rounded-md border border-[#778eff]/50 bg-[#1b254b] py-2 px-3 text-white font-bold text-sm hover:bg-[var(--blue)]"
            onClick={onRecap}><CalendarDays size={17} /> Your month <ArrowUpRight size={15} /></button>
          <Device vault={vault} />
          <div className="rd-mono text-white/65 flex flex-wrap gap-x-3 gap-y-1">
          <span>{stats.reels} saved</span><span className="hidden sm:inline">· {stats.tools} tools & steps</span><span>· {stats.topics} {stats.topics === 1 ? 'topic' : 'topics'}</span><span>· {stats.collections} {stats.collections === 1 ? 'collection' : 'collections'}</span>
          {!session?.is_instagram_linked && <button type="button" className="underline text-white" onClick={onLink}>Link Instagram</button>}
          </div>
        </div>
        {saving && <div className="rd-paper p-3 rounded-lg mb-4">{saveBar}</div>}
        {children}
        {fresh.size > 0 && (browsing || filters.fresh) && (
          <button type="button" aria-pressed={filters.fresh} className="rd-btn rd-btn-sm mt-4 rd-btn-blue" onClick={() => setFilters({ ...defaults, fresh: !filters.fresh })}>
            {filters.fresh ? <Check size={15} /> : <Clock3 size={15} />}
            {filters.fresh ? 'Show all reels' : fresh.size + ' new since your last visit'}
          </button>
        )}
        {browsing && <>
          <div className="flex items-center gap-5 mt-6 mb-3">
            <button type="button" className={'rd-label ' + (continuing ? 'text-white/55' : 'text-white')} aria-pressed={!continuing} onClick={() => setResume(false)}>Recently saved</button>
            {opened.length > 0 && <button type="button" className={'rd-label ' + (continuing ? 'text-white' : 'text-white/55')} aria-pressed={continuing} onClick={() => setResume(true)}>Continue where you left off</button>}
          </div>
          <div className="grid gap-2 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
            {latest.slice(0, 4).map((r, i) => (
              <button type="button" key={r.id} onClick={() => onOpen(r.id)}
                className={'items-center gap-3 text-left rounded-lg border border-white/15 bg-[var(--ink-2)] hover:border-white/55 p-3 min-w-0 ' + (i > 1 ? 'hidden lg:flex' : 'flex')}>
                <Thumb reel={r} style={{ width: 34, height: 46 }} />
                <span className="flex-1 min-w-0">
                  <span className="block truncate font-semibold text-[14px]">{r.title}</span>
                  <span className="block truncate rd-mono text-white/60">{r.author && '@' + r.author + ' · '}{formatDate(r.created_at)}</span>
                </span>
                <ArrowUpRight size={16} className="shrink-0" />
              </button>
            ))}
          </div>
          {rediscovery}
        </>}
      </div>
    </section>
  );
}
