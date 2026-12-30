import { useEffect, useState } from 'react';
import { storage } from './session';

// One baseline per account on this device. Polling updates the next visit,
// while the current visit keeps its original list of unseen saves.
export function useVisits(vault, route) {
  const { reels, session, syncState } = vault;
  const user = session?.user_id;
  const [initial] = useState(() => ({ token: session?.auth_token, ids: reels.map(r => r.id) }));
  const [visit, setVisit] = useState(null);
  const [opened, setOpened] = useState(null);
  const [epoch, setEpoch] = useState(0);
  useEffect(() => {
    let hiddenAt = null;
    const visibility = () => {
      if (document.hidden) hiddenAt = Date.now();
      else if (hiddenAt && Date.now() - hiddenAt >= 60000) setEpoch(n => n + 1);
    };
    document.addEventListener('visibilitychange', visibility);
    return () => document.removeEventListener('visibilitychange', visibility);
  }, []);

  useEffect(() => {
    if (!user || syncState !== 'ready' || route.view !== 'vault' || route.recap || route.reel || document.hidden) return;
    const key = 'reeldex_seen_' + user;
    const previous = storage.json(key, initial.token === session.auth_token && initial.ids.length ? initial.ids : null);
    // Commit after the refreshed vault has actually rendered, never on a failed refresh.
    const frame = requestAnimationFrame(() => {
      if (document.hidden) return;
      setVisit(old => old?.user === user && old.epoch === epoch ? old : { user, epoch, previous });
      storage.set(key, reels.map(r => r.id));
    });
    return () => cancelAnimationFrame(frame);
  }, [user, syncState, route.view, route.recap, route.reel, reels, epoch, initial, session.auth_token]);

  useEffect(() => {
    if (!user) return;
    const key = 'reeldex_recent_' + user;
    const ids = storage.json(key, []);
    const id = route.reel;
    const next = id && reels.some(r => r.id === id) ? [id, ...ids.filter(n => n !== id)].slice(0, 8) : ids;
    const frame = requestAnimationFrame(() => {
      if (next !== ids) storage.set(key, next);
      setOpened({ user, ids: next });
    });
    return () => cancelAnimationFrame(frame);
  }, [user, reels, route.reel]);

  return {
    previous: visit?.user === user && visit?.epoch === epoch ? visit?.previous : null,
    recent: opened?.user === user ? opened?.ids || [] : [],
  };
}
