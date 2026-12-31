import { useMemo, useState } from 'react';
import {
  ArrowDownWideNarrow, BookmarkCheck, Check, ChevronDown, CircleCheck, CircleDashed, Clapperboard,
  Globe, Layers, Moon, Play, Star, Sun, UsersRound, Wrench,
} from 'lucide-react';
import { creatorsFor } from '../lib/vaultSearch';
import { formatDate } from '../lib/format';
import { Favourite, LibraryStatus, StepRow } from './PersonalControls';
import './Directory.css';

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

const themeKey = 'reeldex:directory-theme';
function readTheme() {
  try {
    return localStorage.getItem(themeKey) === 'light' ? 'light' : 'dark';
  } catch {
    return 'dark';
  }
}

const known = ['linkedin', 'claude', 'chatgpt', 'impeccablestyle', 'skipperui', '21stdev'];
const filterIcon = { All: Layers, Favourites: Star, Tried: CircleCheck, Untried: CircleDashed, Unfinished: CircleDashed };
function palette(name) {
  const key = name.toLowerCase().replace(/[^a-z0-9]/g, '');
  const brand = known.indexOf(key);
  const hash = Array.from(name).reduce((a, c) => (Math.imul(a, 31) + c.codePointAt(0)) >>> 0, 0);
  return { brand, tone: brand < 0 ? hash % 6 : brand };
}

function initials(name) {
  const text = name.replace(/^[@_]+/, '');
  const words = text.split(/[._ -]+/).filter(Boolean);
  const letters = words.length > 1
    ? Array.from(words[0])[0] + Array.from(words[1])[0]
    : Array.from(text).slice(0, 2).join('');
  return (letters || '?').toUpperCase();
}

function Mark({ brand, name, creator }) {
  let mark = initials(name);
  if (!creator) {
    if (brand === 0) mark = <b className="dx-in">in</b>;
    if (brand === 1) mark = <svg viewBox="0 0 40 40" fill="currentColor">
      {Array.from({ length: 13 }, (_, i) => <path key={i} transform={'rotate(' + (i * 360 / 13) + ' 20 20)'}
        d={i % 2 ? 'M18 21 17.1 4 21 2 21.4 21Z' : 'M18 21 17 1 21 1.4 21.7 21Z'} />)}
    </svg>;
    if (brand === 2) mark = <svg viewBox="0 0 40 40" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinejoin="round">
      {Array.from({ length: 6 }, (_, i) => <path key={i} transform={'rotate(' + i * 60 + ' 20 20)'}
        d="M15 23V8.8L22 4.8C28.5 1 35.1 7.8 33 14.6" />)}
    </svg>;
    if (brand === 3) mark = <svg viewBox="0 0 40 40" fill="currentColor">
      <path d="M18.5 3c1 11 4 15 16 17-12 1-15 5-16 17-1.5-12-5-16-16-17 11-2 14.5-6 16-17Z" />
      <path d="m32 2 1.6 5.4L39 9l-5.4 1.6L32 16l-1.6-5.4L25 9l5.4-1.6Z" />
    </svg>;
    if (brand === 4) mark = <svg viewBox="0 0 40 40" fill="currentColor">
      <path d="m2 8 17 12L2 32V8Zm15 0 17 12-17 12V8Z" />
      <path d="M36 8h3v24h-3z" />
    </svg>;
    if (brand === 5) mark = <b className="dx-21">21</b>;
  }
  return <span className="dx-mark" aria-hidden="true">{mark}</span>;
}

function Source({ reel, open }) {
  if (!reel) return null;
  return <button type="button" onClick={() => open(reel.id)} className="dx-source">
    <span>{reel.title || 'Open reel'}{reel.author && <small>@{reel.author}</small>}</span>
    <Play size={15} aria-hidden="true" />
  </button>;
}

function ToolCard({ item, library, byId, open }) {
  const update = body => library.editTool(item, body);
  const sources = item.sources.map(id => byId.get(id)).filter(Boolean);
  const { tone, brand } = palette(item.name);
  const category = item.category || 'Other';
  const website = /^https?:\/\//i.test(item.website || '') ? item.website : null;
  return <article className="dx-card dx-tool" data-tone={tone}>
    <div className="dx-art" aria-hidden="true" />
    <div className="dx-top">
      <Mark brand={brand} name={item.name} />
      <div className="dx-fav"><Favourite noun="tool" active={item.favourite} onChange={favourite => update({ favourite })} /></div>
    </div>
    <h3>{item.name}</h3>
    <p className="dx-category">{category}</p>
    <p className="dx-desc">{item.purpose || (item.context ? 'Featured in “' + item.context + '”' : 'See the source reel for details.')}</p>
    <div className="dx-actions">
      <button type="button" className="dx-action" aria-pressed={item.tried} onClick={() => update({ tried: !item.tried })}>
        {item.tried ? <Check size={16} /> : <CircleCheck size={16} />} {item.tried ? 'Tried' : 'Mark tried'}
      </button>
      {website && <a className="dx-link" href={website} target="_blank" rel="noopener noreferrer">
        <Globe size={16} /> Website
      </a>}
    </div>
    <details className="dx-details">
      <summary><Clapperboard size={17} />{sources.length} source {sources.length === 1 ? 'reel' : 'reels'}<ChevronDown size={17} /></summary>
      {sources.map(r => <Source key={r.id} reel={r} open={open} />)}
    </details>
  </article>;
}

function CreatorCard({ item, byId, open, showCreator }) {
  const { tone } = palette(item.name);
  return <article className="dx-card dx-creator" data-tone={tone}>
    <div className="dx-art" aria-hidden="true" />
    <div className="dx-top"><Mark creator name={item.name} />
      <span className="dx-saved"><Clapperboard size={15} />{item.sources.length} {item.sources.length === 1 ? 'save' : 'saves'}</span>
    </div>
    <h3>{item.name}</h3>
    <div className="dx-topics">{[...item.topics].map(topic => <span key={topic}>{topic}</span>)}</div>
    <div className="dx-bottom">
      <span className="dx-date">Latest {formatDate(item.latest)}</span>
      {item.handle ? <button type="button" className="dx-action" onClick={() => showCreator(item.handle)}>
        <Play size={15} />View reels
      </button> : <Source reel={byId.get(item.sources[0])} open={open} />}
    </div>
  </article>;
}

export function Directory({ view, vault, query = '', open, showCreator }) {
  const { reels, library } = vault;
  const [theme, setTheme] = useState(readTheme);
  const nextTheme = theme === 'light' ? 'dark' : 'light';
  function toggleTheme() {
    setTheme(nextTheme);
    try {
      localStorage.setItem(themeKey, nextTheme);
    } catch {
      // Keep the current selection in memory when storage is disabled.
    }
  }
  const [filter, setFilter] = useState('All');
  const [sort, setSort] = useState('count');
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

  const q = query.toLowerCase().trim();
  const visible = items.filter(item => {
    if (filter === 'Favourites' && !item.favourite) return false;
    if (filter === 'Tried' && !item.tried) return false;
    if (filter === 'Untried' && item.tried) return false;
    if (filter === 'Unfinished' && item.step.done) return false;
    return !q || [item.name, item.purpose, item.context, item.category, item.website, ...(item.topics || []),
      item.step?.text, item.reel?.title, item.reel?.author].join(' ').toLowerCase().includes(q);
  });
  if (tools || creators) {
    if (sort === 'name') visible.sort((a, b) => a.name.localeCompare(b.name));
    else if (sort === 'least') visible.sort((a, b) => a.sources.length - b.sources.length);
    else if (creators) visible.sort((a, b) => b.sources.length - a.sources.length);
  }
  const filters = tools ? ['All', 'Favourites', 'Tried', 'Untried'] : ['All', 'Unfinished'];
  return (
    <section className="dx-directory" aria-label={view} data-dx-theme={theme}>
      <div className="dx-wrap">
        <div className="dx-head">
          <div className="dx-title">
            <h2>{view} <span aria-live="polite">{visible.length}</span></h2>
            <button type="button" className="dx-theme" onClick={toggleTheme}
              title={'Use ' + nextTheme + ' directory theme'} aria-label={'Use ' + nextTheme + ' directory theme'}>
              {theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}
            </button>
          </div>
          <div className="dx-controls">
            {!creators && <div className="dx-filters" role="group" aria-label="Filter">
              {filters.map(label => {
                const Icon = filterIcon[label];
                return <button type="button" key={label} aria-pressed={filter === label} onClick={() => setFilter(label)}>
                  <Icon size={16} aria-hidden="true" />{label}
                </button>;
              })}
            </div>}
            {(tools || creators) && <label className="dx-sort">
              <ArrowDownWideNarrow size={17} />
              <select aria-label="Sort by" value={sort} onChange={e => setSort(e.target.value)}>
                <option value="count">{tools ? 'Most reels' : 'Most saves'}</option>
                <option value="least">{tools ? 'Fewest reels' : 'Fewest saves'}</option>
                <option value="name">Name A–Z</option>
              </select>
              <ChevronDown size={15} />
            </label>}
          </div>
        </div>
        {!creators && <LibraryStatus library={library} />}
        {(creators || library.ready) && (visible.length === 0 ?
          <div className="dx-empty"><p>{q || filter !== 'All' ? 'No matches. Try a different search or filter.' :
            tools ? 'Tools mentioned in your saved reels will appear here.' : creators ? 'Creators will appear here when you save reels.' : 'Bookmark a step in a reel’s checklist to keep it here.'}</p>
            {filter !== 'All' && <button type="button" className="dx-action" onClick={() => setFilter('All')}>Show all</button>}
          </div> :
          <div className="dx-grid">
            {visible.map(item => tools ?
              <ToolCard key={item.key} item={item} library={library} byId={byId} open={open} /> : creators ?
              <CreatorCard key={item.key} item={item} byId={byId} open={open} showCreator={showCreator} /> :
              <article key={item.key} className="dx-card dx-step">
                <StepRow library={library} id={item.reel.id} step={item.step} />
                <Source reel={item.reel} open={open} />
              </article>)}
          </div>)}
      </div>
    </section>
  );
}
