import { useEffect, useState } from 'react';
import { ArrowUpRight, Check, Copy, Loader2, Share2 } from 'lucide-react';
import { toast } from 'sonner';
import { api, API_BASE } from '../lib/api';
import { copyText } from '../lib/format';
import { Dialog } from './Dialog';

function Originals({ items, vault, onOpen }) {
  const [saving, setSaving] = useState('');
  const save = async item => {
    setSaving(item.code);
    try { await vault.saveLink(item.url); }
    catch (e) { toast.error(e.message); }
    finally { setSaving(''); }
  };
  return <ol className="space-y-3">{items.map((item, i) => {
    const saved = vault?.reels.find(r => r.shortcode === item.code);
    return <li key={item.code} className="flex flex-wrap justify-between gap-3 items-center bg-white text-black rounded-lg p-4">
      <a href={item.url} target="_blank" rel="noopener noreferrer" className="font-bold hover:underline [overflow-wrap:anywhere]">
        {i + 1}. Reel by @{item.author} <ArrowUpRight className="inline" size={17} />
        <span className="block font-normal text-xs mt-1">Watch on Instagram · {item.code}</span>
      </a>
      {vault && <button className="rd-btn rd-btn-blue rd-btn-sm" disabled={!!saving} onClick={() => saved ? onOpen(saved.id) : save(item)}>
        {saving === item.code && <Loader2 size={15} className="animate-spin" />}
        {saved ? 'Open in vault' : 'Save to vault'}
      </button>}
    </li>;
  })}</ol>;
}

export function ShareCollection({ collection, members }) {
  const [open, setOpen] = useState(false);
  return <>
    <button className="rd-btn rd-btn-line" onClick={() => setOpen(true)}><Share2 size={16} /> Share</button>
    {open && <ShareEditor key={collection.id} id={collection.id} members={members} close={() => setOpen(false)} />}
  </>;
}

function ShareEditor({ id, members, close }) {
  const base = '/collections/' + id + '/share';
  const [active, setActive] = useState(null);
  const [ids, setIds] = useState([]);
  const [preview, setPreview] = useState(null);
  const [link, setLink] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const candidates = members.filter(r => r.status === 'completed' && r.shortcode);
  useEffect(() => {
    const ctrl = new AbortController();
    api(base, { signal: ctrl.signal }).then(r => setActive(r.active)).catch(e => {
      if (!ctrl.signal.aborted) setError(e.message);
    });
    return () => ctrl.abort();
  }, [base]);
  const action = async method => {
    setBusy(true);
    setError('');
    try {
      if (method === 'POST') {
        const r = await api(base + '/preview', { method, body: { ids } });
        setPreview(r.items);
      } else if (method === 'PUT') {
        const r = await api(base, { method, body: { ids: preview.map(i => i.id) } });
        setLink(window.location.origin + '/#/shared/' + r.key);
        setActive(true);
      } else {
        await api(base, { method: 'DELETE' });
        setActive(false);
        setLink('');
        setPreview(null);
        setIds([]);
        toast.success('Link revoked.');
      }
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };
  return <Dialog open wide onClose={busy ? () => {} : close} title="Share collection" kicker="Read-only link"
    footer={<>
      {active && <button className="rd-btn rd-btn-danger" disabled={busy} onClick={() => action('DELETE')}>Revoke link</button>}
      {!link && preview && <button className="rd-btn rd-btn-line" disabled={busy} onClick={() => setPreview(null)}>Edit selection</button>}
      {!link && active !== null && <button disabled={busy || !(preview || ids).length} className="rd-btn rd-btn-blue" onClick={() => action(preview ? 'PUT' : 'POST')}>
        {busy && <Loader2 className="animate-spin" size={15} />}{preview ? active ? 'Replace link' : 'Create link' : 'Preview link'}
      </button>}
      {link && <button className="rd-btn rd-btn-blue" disabled={busy} onClick={async () => {
        try { await copyText(link); toast.success('Link copied.'); } catch { toast.error('Select the link to copy it.'); }
      }}><Copy size={16} /> Copy link</button>}
    </>}>
    <div className="grid gap-4 text-sm">
      <p>Anyone with the link can open these Instagram reels and save their own copies. Your folder name, notes and summaries stay private.</p>
      {active && !link && <p className="text-[#a9baff]">One link is active. Replacing it disables the old link. Copies already saved by others remain in their vaults.</p>}
      {link ? <>
        <div className="font-semibold flex gap-2"><Check size={17} /> Copy this link before closing. It’s only shown once.</div>
        <input className="rd-input text-black" aria-label="Read-only link" readOnly value={link} onFocus={e => e.target.select()} />
      </> : preview ? <>
        <div className="rd-label">What recipients see</div>
        {preview.length < ids.length && <p>Excluded {ids.length - preview.length} selections that couldn’t be verified as public reels.</p>}
        <Originals items={preview} />
      </> : <>
        <p>Select up to 10 public reels. Only verified originals will be included.</p>
        {!candidates.length && <p>No completed reels to share yet.</p>}
        {candidates.map(r => <label key={r.id} className="flex gap-3 cursor-pointer items-center [overflow-wrap:anywhere]">
          <input type="checkbox" className="size-5 shrink-0 accent-[var(--blue)]" checked={ids.includes(r.id)}
            disabled={busy || (ids.length >= 10 && !ids.includes(r.id))}
            onChange={e => setIds(e.target.checked ? [...ids, r.id] : ids.filter(i => i !== r.id))} />
          {r.title || r.shortcode}
        </label>)}
      </>}
      {busy && <p role="status">Updating link…</p>}
      {error && <p role="alert" className="text-red-300">{error}</p>}
    </div>
  </Dialog>;
}

export function SharedCollection({ shareKey, vault, onOpen }) {
  const [result, setResult] = useState(null);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let ctrl;
    const read = async () => {
      ctrl?.abort();
      const request = new AbortController();
      ctrl = request;
      setResult(null);
      try {
        const res = await fetch(API_BASE + '/shared-collections/read', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, cache: 'no-store',
          body: JSON.stringify({ key: shareKey }), signal: request.signal,
        });
        if (!res.ok) throw new Error(res.status === 404 ? 'This link was revoked or is unavailable.' : 'Couldn’t check this collection.');
        const body = await res.json();
        if (!request.signal.aborted) setResult(body);
      } catch (e) { if (!request.signal.aborted) setResult({ error: e.message }); }
    };
    const restore = () => { if (!document.hidden) read(); };
    read();
    document.addEventListener('visibilitychange', restore);
    return () => { ctrl.abort(); document.removeEventListener('visibilitychange', restore); };
  }, [shareKey, retry]);
  return <section className="rd-paper min-h-screen"><div className="rd-wrap pt-12 pb-32">
    <h1 className="rd-display text-[clamp(44px,8vw,100px)] mb-5">Shared reels</h1>
    {!result ? <p role="status">Checking public links…</p> : result.error ?
      <p role="alert">{result.error} <button onClick={() => setRetry(n => n + 1)} className="underline">Retry</button></p> :
      result.items.length ? <div className="max-w-3xl">
        <p className="mb-6">Read-only collection · Save a reel to add it to your own vault.</p>
        <Originals items={result.items} vault={vault} onOpen={onOpen} />
      </div> : <p>No public reels are available in this collection right now.</p>}
  </div></section>;
}
