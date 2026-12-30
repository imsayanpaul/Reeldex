import { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { Dialog } from './Dialog';

export default function DiscoverReview({ categories, close }) {
  const [catalog, setCatalog] = useState(null);
  const [candidates, setCandidates] = useState(null);
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    api('/discover/review').then(setCatalog).catch(e => setError(e.message));
  }, []);
  const run = async fn => {
    setBusy(true);
    setError('');
    try { await fn(); } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };
  const approve = e => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    run(async () => {
      await api('/discover/review', { method: 'PUT', body: {
        code, title: form.get('title'), category: form.get('category'), tools: form.getAll('tools'),
        suitable: form.has('suitable'),
      } });
      toast.success('Approved for eligible charts.');
      close();
    });
  };
  const withdraw = id => run(async () => {
    await api('/discover/review/' + id, { method: 'DELETE' });
    toast.success('Removed from all months.');
    close();
  });
  const field = 'block w-full min-w-0 bg-black border border-white/30 rounded p-2.5 text-base';
  const valid = /^[\w-]{5,32}$/.test(code);
  const selected = catalog?.listings.find(r => r.code === code);
  return <Dialog open wide onClose={close} title="Review listings" kicker="Discover · Admin">
    <div className="space-y-4">
      <p className="text-sm text-white/70">Review the original post before approval. Use a short public title and only tools shown in the reel. Do not copy private vault data.</p>
      {catalog && <>
        <button className="rd-btn rd-btn-line rd-btn-sm" disabled={busy} onClick={() => run(async () =>
          setCandidates(await api('/discover/candidates', { method: 'POST' })))}>Check popular links</button>
        {candidates?.length === 0 && <p>No new verified candidates.</p>}
        {candidates?.map(c => <button key={c.code} className="block underline" onClick={() => setCode(c.code)}>@{c.author} · {c.code}</button>)}
        <input aria-label="Instagram shortcode" placeholder="Paste reel link or shortcode" className={field} value={code}
          onChange={e => { const v = e.target.value.trim(); setCode(v.match(/instagram\.com\/(?:reels?|p)\/([\w-]+)/)?.[1] || v); }} />
        {valid && <form key={code} onSubmit={approve} className="space-y-4">
          <a className="underline" target="_blank" rel="noopener noreferrer" href={'https://www.instagram.com/reel/' + code + '/'}>Watch original on Instagram ↗</a>
          <input name="title" placeholder="Public title" aria-label="Public title" className={field} defaultValue={selected?.title || ''} required maxLength={120} />
          <select className={field} name="category" aria-label="Public category" required defaultValue={selected?.category || ''}>
            <option value="">Choose a category</option>
            {categories.map(c => <option key={c}>{c}</option>)}
          </select>
          <fieldset className="grid grid-cols-2 gap-2 text-sm"><legend className="mb-2">Tools mentioned</legend>
            {Object.entries(catalog.products).map(([domain, tool]) => <label key={domain}>
              <input type="checkbox" name="tools" defaultChecked={selected?.tools?.includes(domain)} value={domain} /> {tool.name}
            </label>)}
          </fieldset>
          <label className="block text-sm"><input required name="suitable" type="checkbox" /> I verified the original is public, unrestricted and suitable for Discover.</label>
          <button disabled={busy} className="rd-btn rd-btn-blue">Verify and approve</button>
        </form>}
        {valid && !selected?.withdrawn && <button disabled={busy} className="rd-btn rd-btn-danger rd-btn-sm" onClick={() => withdraw(code)}>Withdraw from all months</button>}
        <h3 className="rd-label">Reviewed listings</h3>
        {catalog.listings.map(r => <button key={r.code} className="block text-sm underline text-left [overflow-wrap:anywhere]" onClick={() => setCode(r.code)}>
          {r.title || r.code} · {r.withdrawn ? 'Withdrawn' : r.verified ? 'Approved' : 'Unavailable'}
        </button>)}
      </>}
      {busy && <p role="status">Checking…</p>}
      {error && <p role="alert" className="text-red-300">{error}</p>}
    </div>
  </Dialog>;
}
