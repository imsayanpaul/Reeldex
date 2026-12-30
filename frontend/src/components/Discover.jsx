import { lazy, Suspense, useEffect, useState } from 'react';
import { ArrowUpRight, BookmarkPlus, CalendarDays, Check, Clapperboard, Compass, Loader2, LockKeyhole, RefreshCw, Users, Wrench } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { monthLabel, stepMonth } from '../lib/monthCard';
import { getToken } from '../lib/session';
import { Dialog } from './Dialog';

const Review = lazy(() => import('./DiscoverReview'));

function Participation({ data, onLink, close, reload }) {
  const [busy, setBusy] = useState(false);
  const change = async () => {
    if (!data.linked && !data.joined) { close(); onLink(); return; }
    setBusy(true);
    try {
      await api('/discover/participation', { method: 'PUT', body: { enabled: !data.joined } });
      toast.success(data.joined ? 'Your saves no longer count in any month.' : 'Future eligible saves will count.');
      reload();
      close();
    } catch (e) { toast.error(e.message); }
    finally { setBusy(false); }
  };
  return <Dialog open onClose={close} title="Community rankings" kicker={data.joined ? 'Participating' : 'Optional · Off by default'}
    footer={<>
      <button className="rd-btn rd-btn-line" onClick={close}>Cancel</button>
      <button className="rd-btn rd-btn-blue" onClick={change} disabled={busy}>
        {busy && <Loader2 size={15} className="animate-spin" />}
        {data.joined ? 'Stop participating' : data.linked ? 'Count my future saves' : 'Link Instagram'}
      </button>
    </>}>
    <div className="space-y-4 text-white/80">
      <p>Only new saves after joining can count. This includes public reels you send by DM or save on the web. A linked Instagram account counts once per reel and tool each month.</p>
      <p>Moderators can review popular public links. Charts show counts and public creator credits. Your identity as a saver, messages, notes, transcripts and personal recap stay private.</p>
      <p>Leave whenever you like to remove your contributions from all months. Rejoining starts fresh.</p>
      {!data.linked && <p>After linking Instagram, come back here to opt in.</p>}
    </div>
  </Dialog>;
}

function Save({ item, vault, onOpen }) {
  const [busy, setBusy] = useState(false);
  const [savedId, setSavedId] = useState(null);
  const saved = vault.reels.find(r => r.shortcode === item.code);
  const id = saved?.id || (vault.syncState !== 'ready' && savedId);
  const save = async () => {
    if (id) { onOpen(id); return; }
    setBusy(true);
    try { setSavedId(await vault.saveLink(item.url)); }
    catch (err) { toast.error(err.message); }
    finally { setBusy(false); }
  };
  const pending = saved && !['completed', 'failed'].includes(saved.status);
  return <button className={'rd-btn rd-btn-sm shrink-0 ' + (id ? 'rd-btn-line' : 'rd-btn-blue')} disabled={busy} onClick={save}>
    {busy || pending ? <Loader2 className="animate-spin" size={15} /> : id ? <Check size={15} /> : <BookmarkPlus size={15} />}
    {busy ? 'Saving…' : pending ? 'Processing' : id ? 'Open in vault' : 'Save to vault'}
  </button>;
}

function Ranking({ items, tools, vault, onOpen }) {
  const Icon = tools ? Wrench : Clapperboard;
  return <section className="min-w-0">
    <h2 className="flex items-center gap-3 rd-display text-[clamp(34px,4vw,54px)] mb-4">
      <Icon size={26} /> Top {tools ? 'tools' : 'reels'}
    </h2>
    {!items.length ? <div className="p-5 border border-black/10 bg-white rounded-lg">No {tools ? 'tools' : 'reels'} qualify for this selection yet.</div> :
      <ol className="grid gap-3">{items.map((item, index) =>
        <li key={item.url} className="flex items-start gap-3 sm:gap-5 rounded-lg bg-white border border-black/10 p-4 sm:p-5">
          <span className="rd-display text-[32px] sm:text-[42px] text-[var(--blue)]">0{index + 1}</span>
          <div className="flex-1 min-w-0">
            <a className="rd-title text-lg sm:text-xl hover:underline [overflow-wrap:anywhere]" href={item.url} target="_blank" rel="noopener noreferrer">
              {item.name || item.title} <ArrowUpRight className="inline" size={17} />
            </a>
            <p className="text-sm text-black/65 mt-1 [overflow-wrap:anywhere]">{tools ? item.purpose : '@' + item.author + ' · ' + item.category}</p>
            <div className="flex items-center justify-between flex-wrap mt-4 gap-3">
              <span className="inline-flex gap-1.5 items-center text-sm font-semibold"><Users size={15} /> {item.count} savers</span>
              {!tools && <Save item={item} vault={vault} onOpen={onOpen} />}
            </div>
          </div>
        </li>)}</ol>}
  </section>;
}

export default function Discover({ vault, onOpen, onRecap, onLink, onFeedback }) {
  const [month, setMonth] = useState('');
  const [category, setCategory] = useState('All');
  const [dialog, setDialog] = useState('');
  const [epoch, setEpoch] = useState(0);
  const [result, setResult] = useState(null);
  const reload = () => setEpoch(n => n + 1);
  const token = vault.session?.auth_token;
  const linked = vault.session?.is_instagram_linked;
  const key = JSON.stringify([month, category, linked, epoch]);
  const current = result?.key === key && result.token === token && token === getToken() ? result : null;
  const data = current?.data;
  useEffect(() => {
    if (!token || token !== getToken()) return;
    const ctrl = new AbortController();
    const params = new URLSearchParams({ category });
    if (month) params.set('month', month);
    let timer;
    api('/discover?' + params, { signal: ctrl.signal }).then(data => {
      if (ctrl.signal.aborted || token !== getToken()) return;
      setResult({ data, key, token });
      timer = setTimeout(reload, data.checking ? 5000 : 120000);
    }).catch(err => {
      if (!ctrl.signal.aborted) setResult({ error: err.message, key, token });
    });
    const restore = () => { if (!document.hidden) reload(); };
    document.addEventListener('visibilitychange', restore);
    return () => {
      clearTimeout(timer);
      ctrl.abort();
      document.removeEventListener('visibilitychange', restore);
    };
  }, [token, month, category, key]);

  const months = [];
  const options = result?.data;
  if (options) for (let m = options.current; m >= options.first; m = stepMonth(m, -1)) months.push(m);
  const close = () => setDialog('');
  const select = 'bg-[var(--ink-2)] border border-white/25 rounded-md h-12 px-3 text-white min-w-0 max-w-full text-base font-semibold';
  return <>
    <section className="rd-ink-grid">
      <div className="rd-wrap pt-8 sm:pt-12 pb-7 sm:pb-10">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div className="rd-label flex items-center gap-2 text-[#afc0ff]"><Compass size={18} /> Community charts</div>
          {options && <button onClick={() => setDialog('join')} className="rd-btn rd-btn-sm rd-btn-line">
            <Users size={16} />{options.joined ? 'Participating · Manage' : 'Join rankings'}
          </button>}
        </div>
        <h1 className="rd-display text-[clamp(48px,10vw,116px)] mt-6">Discover<span className="text-[var(--blue)]">.</span></h1>
        <p className="text-white/75 mt-4 max-w-xl">The top five public reels and tools saved by the ReelDex community each month.</p>
        <div className="flex flex-col sm:flex-row gap-3 mt-6">
          <select className={select} aria-label="Chart month" value={month} onChange={e => setMonth(e.target.value)}>
            <option value="">This month{options && ' · ' + monthLabel(options.current, true)}</option>
            {months.slice(1).map(m => <option key={m} value={m}>{monthLabel(m)}</option>)}
          </select>
          <select className={select} aria-label="Chart category" value={category} onChange={e => setCategory(e.target.value)}>
            <option value="All">All categories</option>
            {options?.categories.map(c => <option key={c}>{c}</option>)}
          </select>
        </div>
      </div>
    </section>
    <section className="rd-paper min-h-[60vh]">
      <div className="rd-wrap pt-7 md:pt-10 pb-24">
        {!data ? current?.error || (!token && vault.ready) ?
          <p role="alert">{current?.error || 'Couldn’t start your session.'} <button className="underline" onClick={() => { reload(); if (!token) vault.refreshSession(); }}>Retry</button></p> :
          <p role="status" className="flex gap-2 items-center"><Loader2 className="animate-spin" size={17} /> Loading charts…</p> :
          <>
            <div className="flex items-center justify-between gap-3 mb-6 flex-wrap">
              <span className="flex items-center gap-2 rd-mono"><CalendarDays size={16} />{monthLabel(data.month)} · UTC{data.current === data.month && ' · In progress'}</span>
              <button className="inline-flex gap-1.5 items-center font-semibold text-sm" onClick={reload}><RefreshCw size={15} /> Refresh</button>
            </div>
            {data.checking && <p role="status" className="mb-4 flex items-center gap-2"><Loader2 className="animate-spin shrink-0" size={17} /> Checking which reels are still public…</p>}
            {data.reels.length + data.tools.length ? <div className="grid gap-8 lg:grid-cols-2">
              <Ranking items={data.reels} vault={vault} onOpen={onOpen} />
              <Ranking items={data.tools} tools />
            </div> : !data.checking &&
              <div className="bg-white border border-black/10 rounded-lg p-6 sm:p-9">
                <div className="flex gap-3 items-center text-[var(--blue)] mb-4"><Clapperboard size={24} /><Wrench size={22} /></div>
                <h2 className="rd-title text-2xl sm:text-3xl">No rankings yet{category !== 'All' ? ' in this category' : ''}</h2>
                <p className="max-w-xl mt-2 text-black/70">A reel or tool needs at least {data.minimum} different participating accounts to qualify. Only reviewed public reels count.</p>
                <div className="flex gap-3 mt-5 flex-wrap">
                  {category !== 'All' && <button className="rd-btn rd-btn-ink" onClick={() => setCategory('All')}>All categories</button>}
                  <button className="rd-btn rd-btn-blue" onClick={onRecap}><LockKeyhole size={16} /> My private recap</button>
                </div>
              </div>}
            <p className="text-sm text-black/65 mt-6 max-w-3xl">Each participating account counts once per item. At least {data.minimum} savers are required even within a category. Ties use the reel code or tool domain. Charts began in {monthLabel(data.first)}. To request removal, include the Instagram link in your feedback.</p>
            <div className="flex gap-5 mt-4 text-sm font-semibold flex-wrap">
              <button onClick={onFeedback} className="underline">Request removal via Feedback</button>
              {data.admin && <button onClick={() => setDialog('review')} className="underline">Review listings</button>}
            </div>
          </>}
      </div>
    </section>
    {dialog === 'join' && options && <Participation data={options} close={close} reload={reload} onLink={onLink} />}
    {dialog === 'review' && options?.admin && <Suspense fallback={<p role="status">Loading reviews…</p>}>
      <Review categories={options.categories} close={() => { close(); reload(); }} />
    </Suspense>}
  </>;
}
