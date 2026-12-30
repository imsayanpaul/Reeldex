import { useEffect, useMemo, useState } from 'react';
import { ArrowLeft, ArrowUpRight, Bookmark, Check, Clock3, MessageCircle, Trash2, X } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { rediscover, smartGroups } from '../lib/discovery';
import { ReelCard } from './ReelCard';
import { LibraryStatus } from './PersonalControls';

export function Remember({ vault, recent, onOpen }) {
  const { reels, library } = vault;
  const [now, setNow] = useState(Date.now);
  const [hidden, setHidden] = useState([]);
  useEffect(() => {
    const tick = () => setNow(Date.now());
    document.addEventListener('visibilitychange', tick);
    return () => document.removeEventListener('visibilitychange', tick);
  }, []);
  const picks = useMemo(() => rediscover(reels, library, now, recent), [reels, library, now, recent]);
  const visible = picks.filter(p => !hidden.includes(p.reel.id));
  const hide = async (id, action) => {
    setHidden(old => [...old, id]);
    try {
      await api('/discovery/reels/' + id + '/' + action, { method: 'POST' });
      library.refresh();
      toast.success(action === 'dismiss' ? 'Dismissed' : 'Snoozed for a week', {
        action: { label: 'Undo', onClick: async () => {
          try {
            await api('/discovery/reels/' + id + '/restore', { method: 'POST' });
            setHidden(old => old.filter(x => x !== id));
            library.refresh();
          } catch (err) { toast.error(err.message); }
        } },
      });
    } catch (err) {
      setHidden(old => old.filter(x => x !== id));
      toast.error(err.message);
    }
  };
  if (!library.ready || !visible.length) return null;
  return <section className="mt-5" aria-label="Weekly rediscovery">
    <div className="flex items-baseline gap-3 mb-3">
      <h2 className="rd-label">Remember these?</h2><span className="rd-mono text-white/55">This week</span>
    </div>
    <div className="grid gap-2 md:grid-cols-3">
      {visible.map(({ reel, reason }) => <div key={reel.id} className="min-w-0 rounded-lg border border-white/15 bg-[#141826] px-3 py-2 flex items-center gap-1">
        <button className="flex-1 text-left min-w-0" onClick={() => onOpen(reel.id)}>
          <span className="block truncate text-[#a2b5ff] rd-mono">{reason}</span>
          <span className="line-clamp-2 text-sm font-semibold [overflow-wrap:anywhere]">{reel.title}</span>
        </button>
        <button className="p-2 hover:text-[#a2b5ff]" aria-label="Snooze for a week" title="Snooze for a week" onClick={() => hide(reel.id, 'snooze')}><Clock3 size={16} /></button>
        <button className="p-2 hover:text-[#a2b5ff]" aria-label="Dismiss suggestion" title="Dismiss suggestion" onClick={() => hide(reel.id, 'dismiss')}><X size={16} /></button>
      </div>)}
    </div>
  </section>;
}

export function Similar({ id, onOpen, visit }) {
  const [items, setItems] = useState([]);
  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(() => {
      visit(id).then(rows => { if (!cancelled) setItems(rows); }).catch(() => {});
    }, 100);
    return () => { clearTimeout(timer); cancelled = true; };
  }, [id, visit]);
  if (!items.length) return null;
  return <section className="py-6 border-t border-white/10">
    <h3 className="rd-label text-white/70 mb-3">Similar reels</h3>
    {items.map(item => <button key={item.id} className="w-full flex gap-2 items-center text-left p-3 rounded-lg mt-2 bg-white/5 hover:bg-white/10"
      onClick={() => onOpen(item.id)}>
      <span className="flex-1 min-w-0">
        <span className="block text-sm font-semibold truncate">{item.title}</span>
        <span className="block text-sm text-[#a2b5ff] truncate">{item.reason}</span>
      </span><ArrowUpRight size={16} />
    </button>)}
  </section>;
}

export function SaveSearch({ query, library }) {
  const [busy, setBusy] = useState(false);
  const saved = library.searches?.some(s => s.query === query.trim());
  if (!query.trim() || !library.ready) return null;
  const save = async () => {
    setBusy(true);
    try {
      await api('/discovery/searches', { method: 'POST', body: { query: query.trim() } });
      await library.refresh();
      toast.success('Keywords saved in Collections → Smart → Searches.');
    } catch (err) { toast.error(err.message); }
    finally { setBusy(false); }
  };
  return <button className="rd-btn rd-btn-sm rd-btn-ghost mt-2" onClick={save} disabled={busy || saved}>
    {saved ? <Check size={15} /> : <Bookmark size={15} />}{saved ? 'Search saved' : 'Save search keywords'}
  </button>;
}

const kinds = { topic: 'Topics', creator: 'Creators', tool: 'Tools', language: 'Languages', search: 'Searches' };

export function SmartCollections({ vault, onAsk, onOpen, onMove }) {
  const [kind, setKind] = useState('topic');
  const [selected, select] = useState(null);
  const [filter, setFilter] = useState('');
  const [result, setResult] = useState(null);
  const [attempt, retry] = useState(0);
  const { reels, library } = vault;
  const groups = useMemo(() => smartGroups(kind, reels, library), [kind, reels, library]);
  const group = groups.find(g => (g.key ?? g.id) === selected);
  const query = kind === 'search' && group?.label;
  useEffect(() => {
    if (!query) return;
    const ctrl = new AbortController();
    api('/reels/search', { method: 'POST', body: { query }, signal: ctrl.signal })
      .then(hits => { if (!ctrl.signal.aborted) setResult({ query, ids: hits.map(h => h.id) }); })
      .catch(() => { if (!ctrl.signal.aborted) setResult({ query, error: true }); });
    return () => ctrl.abort();
  }, [query, reels, library.reels, attempt]);
  const remove = async id => {
    try {
      await api('/discovery/searches/' + id, { method: 'DELETE' });
      library.refresh();
      toast.success('Removed saved search. Your reels are unchanged.');
    } catch (err) { toast.error(err.message); }
  };
  if (group) {
    const current = result?.query === query ? result : null;
    const ids = new Set(group.ids || current?.ids);
    const members = reels.filter(r => ids.has(r.id));
    return <>
      <button className="rd-btn rd-btn-sm rd-btn-line mb-5" onClick={() => select(null)}><ArrowLeft size={15} /> All {kinds[kind].toLowerCase()}</button>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <h2 className="font-bold text-2xl [overflow-wrap:anywhere]">{group.label} · {members.length}</h2>
        <button className="rd-btn rd-btn-blue rd-btn-sm" disabled={!members.length}
          onClick={() => onAsk({ kind, id: group.id, key: group.key, label: group.label })}>
          <MessageCircle size={16} /> Ask this collection
        </button>
      </div>
      {query && !current ? <p role="status">Searching your vault…</p> : current?.error ?
        <button className="underline" onClick={() => retry(n => n + 1)}>Search failed. Retry</button> :
        !members.length ? <p>No matching saves yet.</p> :
        <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
          {members.map((r, i) => <ReelCard key={r.id} reel={r} library={library} index={i} onOpen={onOpen} onMove={onMove} onRetry={vault.retryReel} />)}
        </div>}
    </>;
  }
  const visible = groups.filter(g => g.label.toLowerCase().includes(filter.trim().toLowerCase()));
  return <>
    <p className="text-sm mb-4">These groups update as you save reels. Your folders stay the same.</p>
    <div className="flex flex-wrap gap-2 mb-5">
      {Object.entries(kinds).map(([key, name]) => <button key={key} className="rd-chip" aria-pressed={kind === key}
        onClick={() => { setKind(key); select(null); setFilter(''); }}>{name}</button>)}
    </div>
    <LibraryStatus library={library} />
    {groups.length > 6 && <input className="rd-input mb-4" type="search" aria-label="Find smart collection" value={filter}
      placeholder={'Find ' + kinds[kind].toLowerCase()} onChange={e => setFilter(e.target.value)} />}
    {!visible.length && library.ready && <p>{kind === 'search' && !groups.length ? 'Search your Vault and choose “Save search keywords” to create a live group.' : 'No matching groups.'}</p>}
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {visible.map(g => <div key={g.key ?? g.id} className="rounded-lg bg-white flex items-center px-4 border border-black/15 hover:border-[var(--blue)]">
        <button className="min-w-0 flex-1 flex items-center text-left gap-2 py-5" onClick={() => { select(g.key ?? g.id); setResult(null); }}>
          <span className="flex-1 min-w-0">
            <span className="block text-lg font-bold truncate">{g.label}</span>
            <span className="rd-mono text-black/60">{g.ids ? g.ids.length + (g.ids.length === 1 ? ' reel' : ' reels') : 'Saved search'}</span>
          </span>
          <ArrowUpRight size={18} />
        </button>
        {kind === 'search' && <button className="ml-3 p-2" aria-label="Remove saved search" onClick={() => remove(g.id)}><Trash2 size={16} /></button>}
      </div>)}
    </div>
  </>;
}
