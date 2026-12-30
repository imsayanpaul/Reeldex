import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, ArrowUpRight, ChevronLeft, ChevronRight, ChevronDown, Download, Globe, Image, Loader2, LockKeyhole, RotateCcw, Star, Wrench } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { getToken } from '../lib/session';
import { cardData, monthLabel, paintStory, stats, stepMonth } from '../lib/monthCard';
import { Dialog } from './Dialog';
import { Thumb } from './ReelCard';
import { LibraryStatus, ReelStar } from './PersonalControls';

const deviceZone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
const zones = [...new Set([deviceZone, 'UTC', ...(Intl.supportedValuesOf?.('timeZone') || [])])];
const headline = stats.slice(0, 4);

function StoryPreview({ month, ongoing, counts, close }) {
  const canvas = useRef(null);
  const [selected, setSelected] = useState(() => headline.map(([key]) => key));
  const [ready, setReady] = useState(false);
  const design = useMemo(() => cardData(month, ongoing, counts, selected), [month, ongoing, counts, selected]);
  useEffect(() => {
    let active = true;
    const draw = () => {
      if (!active || !canvas.current) return;
      try {
        paintStory(canvas.current, design);
        setReady(true);
      } catch {
        toast.error('Preview unavailable. Try opening ReelDex in your browser.');
      }
    };
    draw();
    document.fonts?.ready.then(draw);
    return () => { active = false; };
  }, [design]);
  const download = () => {
    if (!ready || !design.rows.length) return;
    canvas.current.toBlob(blob => {
      if (!blob) { toast.error('Couldn’t create the image.'); return; }
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.download = 'ReelDex-' + month + '.png';
      link.href = url;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    }, 'image/png');
  };
  return (
    <Dialog open wide onClose={close} title="Story preview" kicker="1080 × 1920 · PNG"
      footer={<button className="rd-btn rd-btn-blue" disabled={!ready || !design.rows.length} onClick={download}><Download size={16} /> Download PNG</button>}>
      <div className="grid gap-5 sm:grid-cols-[1fr_1fr] items-center">
        <canvas ref={canvas} width="1080" height="1920" aria-label="Monthly Story image"
          className="block rounded-lg border border-white/20 mx-auto w-[min(100%,20vh)] sm:w-full" />
        <div>
          <h3 className="rd-label mb-3">Include on your card</h3>
          <div className="grid grid-cols-2 sm:grid-cols-1 gap-2">
            {stats.filter(([key]) => counts[key] != null).map(([key, label]) => (
              <label key={key} className="flex items-center gap-2 text-sm cursor-pointer py-1">
                <input type="checkbox" className="size-4 accent-[var(--blue)] shrink-0" checked={selected.includes(key)}
                  onChange={e => { setReady(false); setSelected(e.target.checked ? [...selected, key] : selected.filter(k => k !== key)); }} />
                {label}
              </label>
            ))}
          </div>
          {!design.rows.length && <p role="alert" className="text-amber-200 text-sm mt-3">Choose at least one stat.</p>}
          <p className="text-sm text-white/65 mt-4">Only the month and selected totals appear. The image stays on this device until you share it.</p>
        </div>
      </div>
    </Dialog>
  );
}

function Metrics({ data }) {
  const { counts, comparison, ongoing } = data;
  const prior = monthLabel(stepMonth(data.month, -1), true);
  const period = !ongoing ? 'Full calendar months' : comparison?.full_days ?
    'First ' + comparison.full_days + ' days of each month' : 'Same period through day ' + data.through_day;
  return <>
    <div className="grid grid-cols-2 md:grid-cols-4 gap-2 md:gap-4">
      {headline.map(([key, label], index) => {
        const delta = comparison && comparison.current[key] - comparison.previous[key];
        return <div key={key} className={'p-4 md:p-6 rounded-lg border ' +
          (index === 0 ? 'bg-[var(--blue)] border-transparent' : 'bg-[var(--ink-2)] border-white/15')}>
          <div className="rd-label text-white/80">{label}</div>
          <div className="rd-display text-[clamp(40px,6vw,84px)] mt-3 break-words">{counts[key].toLocaleString()}</div>
          {comparison && <div className="mt-3 text-sm text-white/80">
            {delta === 0 ? 'No change' : (delta > 0 ? '+' : '−') + Math.abs(delta) + ' vs ' + prior}
          </div>}
        </div>;
      })}
    </div>
    <p className="text-sm text-white/65 mt-3">{comparison ? period + ' compared with ' + prior + '.' :
      'No earlier saves for the comparison period. Changes will appear when there’s history.'}</p>
  </>;
}

function Activity({ data }) {
  const [day, setDay] = useState(null);
  const max = Math.max(1, ...Object.values(data.days));
  const days = Array.from({ length: data.days_in_month }, (_, i) => i + 1);
  return <section className="rounded-lg border border-black/10 bg-white p-4 sm:p-6 mb-4">
    <div className="flex flex-wrap items-center justify-between mb-4 gap-2">
      <h2 className="rd-title text-xl">Daily saves</h2>
      <span className="rd-mono">{day ? 'Day ' + day + ' · ' + (data.days[day] || 0) + ' saved' :
        Object.keys(data.days).length + ' active days'}</span>
    </div>
    <div className="flex h-24 md:h-32 gap-[2px] sm:gap-1">
      {days.map(n => {
        const total = data.days[n] || 0;
        const future = data.ongoing && n > data.through_day;
        return <button key={n} type="button" disabled={future} className="min-w-0 flex-1 flex items-end bg-black/[.025] hover:bg-blue-50 disabled:opacity-25"
          aria-label={'Day ' + n + ', ' + total + ' saved'} onFocus={() => setDay(n)} onClick={() => setDay(n)} onPointerEnter={() => !future && setDay(n)}>
          <span className={'w-full rounded-t-sm ' + (total ? day === n ? 'bg-black' : 'bg-[var(--blue)]' : 'bg-black/15')}
            style={{ height: total ? Math.max(5, 100 * total / max) + '%' : '2px' }} />
        </button>;
      })}
    </div>
    <div className="flex justify-between mt-2 rd-mono text-black/55"><span>01</span><span>15</span><span>{days.length}</span></div>
  </section>;
}

function Ranking({ title, rows, prefix = '' }) {
  const [more, setMore] = useState(false);
  return <section className="rounded-lg border border-black/10 bg-white p-5 min-w-0">
    <h2 className="rd-title text-xl mb-3">{title}</h2>
    {!rows.length && <p className="text-sm text-black/60">No recognised handles in these saves.</p>}
    {(more ? rows : rows.slice(0, 5)).map(row => <div key={row.name} className="mb-3">
      <div className="flex justify-between items-baseline gap-2 text-sm font-semibold mb-1.5">
        <span className="[overflow-wrap:anywhere]">{prefix}{row.name}</span><span className="rd-mono">{row.count}</span>
      </div>
      <div className="h-1 rounded-full bg-black/5"><div className="h-full rounded-full bg-[var(--blue)]" style={{ width: 100 * row.count / rows[0].count + '%' }} /></div>
    </div>)}
    {rows.length > 5 && <button className="text-sm underline" onClick={() => setMore(!more)}>{more ? 'Show less' : 'View all ' + rows.length}</button>}
  </section>;
}

function ReelRow({ reel, open, library, count }) {
  if (!reel) return null;
  return <div className="flex items-center gap-2 py-3 border-t border-black/10">
    <button onClick={() => open(reel.id)} className="flex-1 flex min-w-0 items-center gap-3 text-left hover:underline">
      <Thumb reel={reel} style={{ width: 34, height: 44 }} />
      <span className="min-w-0 flex-1">
        <span className="block font-semibold text-sm truncate">{reel.title}</span>
        <span className="block truncate rd-mono text-black/60">{count ? count + (count === 1 ? ' revisit' : ' revisits') : reel.author && '@' + reel.author}</span>
      </span>
      <ArrowUpRight size={15} />
    </button>
    <ReelStar library={library} id={reel.id} />
  </div>;
}

function Highlights({ data, library, byId, starred, open }) {
  const [allTools, setAllTools] = useState(false);
  const [allStars, setAllStars] = useState(false);
  const row = (id, count) => <ReelRow key={id} reel={byId.get(id)} open={open} library={library} count={count} />;
  return <>
    <h2 className="rd-display text-[clamp(32px,5vw,58px)] mt-9 mb-5">Highlights</h2>
    <div className="grid gap-4 md:grid-cols-2 items-start">
      <div className="grid gap-4 min-w-0">
        <section className="bg-white rounded-lg p-5 border border-black/10 min-w-0">
          <h3 className="flex gap-2 items-center rd-title text-xl mb-3"><RotateCcw size={19} /> Most revisited</h3>
          {data.revisits.slice(0, 5).map(r => row(r.id, r.count))}
          <p className="text-black/60 text-sm">{!data.revisits.length && 'No repeat opens recorded this month. '}
            Counts include older reels reopened this month. Visits from before tracking began are unavailable.</p>
        </section>
        <section className="bg-white rounded-lg p-5 border border-black/10 min-w-0">
          <h3 className="flex gap-2 items-center rd-title text-xl mb-3"><Star size={19} /> Starred picks</h3>
          <LibraryStatus library={library} />
          {library.ready && !starred.length && <p className="text-black/60 text-sm">No reels saved this month are currently starred.</p>}
          {(allStars ? starred : starred.slice(0, 5)).map(id => row(id))}
          {starred.length > 5 && <button className="text-sm underline" onClick={() => setAllStars(!allStars)}>{allStars ? 'Show less' : 'View all ' + starred.length}</button>}
        </section>
      </div>
      <section className="bg-white rounded-lg p-5 border border-black/10 min-w-0">
        <h3 className="flex gap-2 items-center rd-title text-xl mb-1"><Wrench size={19} /> Top tools</h3>
        <p className="text-black/60 text-sm mb-3">{data.tools.length ? 'Ranked by distinct saved reels. Open a tool to see its sources.' : 'No tools identified in this month’s saves.'}</p>
        {(allTools ? data.tools : data.tools.slice(0, 6)).map((t, i) =>
          <details key={i} className="border-t border-black/10 group">
            <summary className="flex gap-2 items-center cursor-pointer list-none py-3 text-sm">
              <span className="flex-1 min-w-0 font-semibold [overflow-wrap:anywhere]">{t.name}</span>
              <span className="rd-mono text-black/60">{t.sources.length} {t.sources.length === 1 ? 'reel' : 'reels'}</span>
              <ChevronDown size={15} className="group-open:rotate-180" />
            </summary>
            {t.sources.map(id => row(id))}
          </details>)}
        {data.tools.length > 6 && <button className="text-sm underline mt-3" onClick={() => setAllTools(!allTools)}>{allTools ? 'Show less' : 'View all ' + data.tools.length}</button>}
      </section>
    </div>
  </>;
}

export default function MonthRecap({ vault, onBack, onOpen, reelOpen }) {
  const [zone, setZone] = useState(deviceZone);
  const [month, setMonth] = useState('');
  const [result, setResult] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [preview, setPreview] = useState(false);
  const token = vault.session?.auth_token;
  const { reels, library } = vault;
  const byId = useMemo(() => new Map(reels.map(r => [r.id, r])), [reels]);
  const key = zone + '/' + month + '/' + attempt;
  const current = result?.key === key && result.token === token && token === getToken() ? result : null;
  const data = current?.data;
  useEffect(() => {
    if (!token || token !== getToken() || reelOpen) return;
    const ctrl = new AbortController();
    const params = new URLSearchParams({ zone });
    if (month) params.set('month', month);
    api('/recap?' + params, { signal: ctrl.signal }).then(data => {
      if (!ctrl.signal.aborted && token === getToken()) setResult({ key, data, token });
    }).catch(err => {
      if (!ctrl.signal.aborted && token === getToken()) setResult({ key, error: err.message, token });
    });
    return () => ctrl.abort();
  }, [token, key, month, zone, reels, reelOpen]);

  const starred = data?.ids.filter(id => library.reels?.[id]?.favourite) || [];
  const months = [];
  if (data) {
    const oldest = data.first_month && data.first_month < data.month ? data.first_month : data.month;
    for (let m = data.current_month; m >= oldest; m = stepMonth(m, -1)) months.push(m);
  }
  const changeMonth = m => { setMonth(m); setPreview(false); };
  const noSaves = data && !data.counts.saves;
  return <>
    <section className="rd-ink-grid">
      <div className="rd-wrap pt-6 pb-7 md:pt-9">
        <div className="flex items-center gap-2 justify-between flex-wrap mb-6">
          <button className="rd-btn rd-btn-sm rd-btn-line !border-white/30" onClick={onBack}><ArrowLeft size={15} /> Vault</button>
          <span className="rd-label flex items-center gap-2 text-white/65 order-last w-full sm:order-none sm:w-auto"><LockKeyhole size={14} /> Private recap</span>
          {data && !noSaves && <button className="rd-btn rd-btn-white rd-btn-sm" onClick={() => setPreview(true)}><Image size={16} /> Story preview</button>}
        </div>
        <div className="flex flex-wrap gap-3 items-center justify-between mb-6">
          <h1 className="rd-display text-[clamp(46px,7vw,96px)]">Your month<span className="text-[var(--blue)]">.</span></h1>
          <label className="flex items-center gap-2 text-white/75 text-sm min-w-0 max-w-full">
            <Globe size={16} className="shrink-0" />
            <select className="min-w-0 max-w-full rounded-md border border-white/20 h-10 px-2 bg-[var(--ink-2)] text-white" value={zone}
              aria-label="Time zone" onChange={e => { setZone(e.target.value); if (month === data?.current_month) setMonth(''); }}>
              {zones.map(z => <option key={z} value={z}>{z === 'Asia/Calcutta' ? 'Asia/Kolkata' : z.replaceAll('_', ' ')}</option>)}
            </select>
          </label>
        </div>
        {data ? <>
          <div className="flex items-center flex-wrap gap-3 mb-5">
            <div className="flex items-center gap-2">
              <button className="rd-icon-btn disabled:opacity-35" disabled={months.indexOf(data.month) >= months.length - 1 || !data.first_month}
                aria-label="Previous month" onClick={() => changeMonth(stepMonth(data.month, -1))}><ChevronLeft size={20} /></button>
              <select className="text-base font-bold rounded-md h-10 px-2 border border-white/20 bg-[var(--ink-2)] text-white"
                value={data.month} aria-label="Recap month" onChange={e => changeMonth(e.target.value)}>
                {months.map(m => <option key={m} value={m}>{monthLabel(m)}</option>)}
              </select>
              <button className="rd-icon-btn disabled:opacity-35" disabled={data.ongoing} aria-label="Next month"
                onClick={() => changeMonth(stepMonth(data.month, 1))}><ChevronRight size={20} /></button>
            </div>
            {data.ongoing ? <span className="rd-label text-[#a2b5ff]">In progress</span> :
              <button className="text-sm underline" onClick={() => changeMonth('')}>This month</button>}
          </div>
          <Metrics data={data} />
        </> : current?.error || (!token && vault.ready) ?
          <div role="alert" className="flex items-center gap-3">
            {current?.error || 'Your vault session is unavailable.'}
            <button className="underline" onClick={() => { changeMonth(''); setAttempt(n => n + 1); if (!token) vault.refreshSession(); }}>Retry</button>
          </div> :
          <div role="status" className="min-h-40 flex items-center gap-2"><Loader2 className="animate-spin" size={18} /> Loading your month…</div>}
      </div>
    </section>
    {data && <section className="rd-paper min-h-[55vh]" key={data.month + zone}>
      <div className="rd-wrap pt-6 md:pt-9 pb-32">
        {noSaves ? <p className="bg-white p-5 rounded-lg border border-black/10">No reels from {monthLabel(data.month)} remain in this vault.</p> : <>
          <Activity data={data} />
          <div className="grid gap-4 md:grid-cols-2 items-start">
            <Ranking title="Top topics" rows={data.topics} />
            <Ranking title="Top creators" rows={data.creators} prefix="@" />
          </div>
        </>}
        <Highlights data={data} library={library} byId={byId} starred={starred} open={onOpen} />
        <p className="text-sm text-black/65 mt-6 max-w-3xl">Based on reels still in your vault and their available save dates. Creator totals use identifiable handles. Tools and stars reflect what’s available today.</p>
      </div>
    </section>}
    {data && preview && <StoryPreview month={data.month} ongoing={data.ongoing} close={() => setPreview(false)}
      counts={{ ...data.counts, stars: library.ready ? starred.length : null,
        revisits: data.revisits.length ? data.revisits.reduce((sum, r) => sum + r.count, 0) : null }} />}
  </>;
}
