import { useState } from 'react';
import { Download, Smartphone } from 'lucide-react';
import { Dialog } from './Dialog';
import { clearDevice, enableOffline, offlineData } from '../lib/session';

let prompt;
window.addEventListener('beforeinstallprompt', event => { event.preventDefault(); prompt = event; });
window.addEventListener('appinstalled', () => { prompt = null; });

export function Device({ vault }) {
  const [open, setOpen] = useState(false);
  const [warning, setWarning] = useState('');
  const [offline, setOffline] = useState(null);
  const [confirm, setConfirm] = useState(false);
  const [install, setInstall] = useState(false);
  const show = () => {
    setOffline(offlineData());
    setInstall(!!prompt);
    setWarning('');
    setConfirm(false);
    setOpen(true);
  };
  const toggle = () => {
    setWarning('');
    if (!offline && !navigator.serviceWorker?.controller) {
      setWarning('Offline reading isn’t ready. Open ReelDex in your regular browser and try again.');
      return;
    }
    if (enableOffline(!offline) !== !offline) setWarning('Device storage unavailable.');
    setOffline(offlineData());
  };
  const standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  return <>
    <button type="button" className="inline-flex items-center gap-2 rounded-md border border-white/30 px-3 py-2 font-bold text-sm hover:bg-white/10" onClick={show}>
      <Smartphone size={16} />{standalone ? 'Offline reading' : 'Install & offline'}
    </button>
    <Dialog open={open} onClose={() => setOpen(false)} title="This device" kicker="ReelDex">
      <div className="grid gap-5 text-sm">
        {!standalone && <section>
          {install ? <button className="rd-btn rd-btn-blue" onClick={async () => { await prompt?.prompt(); prompt = null; setInstall(false); }}><Download size={16} /> Install ReelDex</button> :
            <p>In your browser menu, choose <b>Install app</b> or <b>Add to Home Screen</b>. On iPhone, use Safari’s Share menu. If you’re in Instagram, open this page in your browser first.</p>}
        </section>}
        <section className="border-t border-white/15 pt-4">
          <label className="flex gap-3 text-base items-center font-bold">
            <input type="checkbox" className="size-5 accent-[var(--blue)]" disabled={!vault.ready || !vault.session?.user_id} checked={!!offline} onChange={toggle} /> Offline reading
          </label>
          <p className="my-3 text-white/75">Keep up to 40 summaries you open from now on. Anyone using this browser profile could read them. Turning this off removes them.</p>
          {offline && <a href="/offline.html" className="underline">Read offline ({offline.items.length})</a>}
          {warning && <p role="alert">{warning}</p>}
        </section>
        <section className="border-t border-white/15 pt-4">
          {confirm ? <>
            <p className="mb-3">This removes local data. {vault.session?.is_instagram_linked ? 'Use your private Instagram link to return.' : 'You may lose access to this guest vault. Link Instagram first to keep access.'}</p>
            <button className="rd-btn rd-btn-danger" onClick={() => { clearDevice(); window.location.replace('/'); }}>Confirm sign out</button>
          </> : <button className="underline" onClick={() => setConfirm(true)}>Sign out on this device</button>}
        </section>
      </div>
    </Dialog>
  </>;
}
