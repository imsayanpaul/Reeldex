import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { toast } from 'sonner';
import { useLibrary } from './useLibrary';
import { api } from './api';
import { cachedSession, clearDevice, COLLECTIONS_KEY, getToken, pruneOffline, REELS_KEY, saveSession, storage } from './session';
import { isPending } from './format';
import { fetchReel, forgetReels, peekReel } from './reelCache';

// Everything the app knows about the signed-in library, plus the actions on it.
// Shows the last cached library instantly, then keeps it fresh by polling:
// every 3.5s while a reel is processing, every 15s otherwise, paused in background tabs.
export function useVault() {
  const [session, setSession] = useState(cachedSession);
  const [ready, setReady] = useState(false);
  const [reels, setReels] = useState(() => storage.json(REELS_KEY, []));
  const library = useLibrary(session?.auth_token, reels);
  const [collections, setCollections] = useState(() => storage.json(COLLECTIONS_KEY, []));
  const [categories, setCategories] = useState(['All']);
  const [syncState, setSyncState] = useState('loading');
  const reelRequest = useRef(null);
  const lastReelsJson = useRef('');
  const lastCollectionsJson = useRef('');

  const putReels = useCallback((next) => {
    setReels((prev) => {
      const value = typeof next === 'function' ? next(prev) : next;
      storage.set(REELS_KEY, value.map(({ summary: _s, translated_summary: _t, preview_text: _p, ...card }) => card));
      return value;
    });
  }, []);

  const putCollections = useCallback((next) => {
    setCollections((prev) => {
      const value = typeof next === 'function' ? next(prev) : next;
      storage.set(COLLECTIONS_KEY, value);
      return value;
    });
  }, []);

  // 1. Returning users can refresh immediately with their saved token.
  useEffect(() => {
    const original = getToken();
    api('/auth/session', { method: 'POST', body: { token: original || null } })
      .then((data) => {
        if (original !== getToken()) return;
        saveSession(data);
        if (original && original !== data.auth_token) { window.location.replace('/'); return; }
        setSession(data);
      })
      .catch((err) => {
        if (!getToken()) setSyncState('error');
        toast.error(err.message);
      })
      .finally(() => setReady(true));
    api('/categories').then((d) => setCategories(d.categories || ['All'])).catch(() => {});
  }, []);

  const refreshReels = useCallback(async ({ background = false } = {}) => {
    // Never let an older result overwrite a newer save. A slow request
    // should be allowed to finish even if another polling tick comes due.
    if (background && reelRequest.current) return;
    reelRequest.current?.abort();
    const request = new AbortController();
    reelRequest.current = request;
    const token = getToken();
    if (!background) setSyncState('loading');
    try {
      const data = await api('/reels?category=All', { signal: request.signal });
      if (request.signal.aborted || token !== getToken()) return;
      if (!Array.isArray(data)) throw new Error('Invalid reel list');
      pruneOffline(token, data);
      const json = JSON.stringify(data);
      if (json !== lastReelsJson.current) { // skip re-rendering when nothing changed
        lastReelsJson.current = json;
        putReels(data);
      }
      setSyncState('ready');
    } catch (err) {
      if (request.signal.aborted || token !== getToken()) return;
      if (err.status === 401) { clearDevice(); window.location.replace('/'); }
      setSyncState('error');
    } finally {
      if (reelRequest.current === request) reelRequest.current = null;
    }
  }, [putReels]);

  const refreshCollections = useCallback(async () => {
    const token = getToken();
    try {
      const data = await api('/collections');
      if (token !== getToken()) return;
      const json = JSON.stringify(data);
      if (json !== lastCollectionsJson.current) {
        lastCollectionsJson.current = json;
        putCollections(data || []);
      }
    } catch { /* keep cached */ }
  }, [putCollections]);

  // 2. Show the refresh on entry and on return, even with cached cards.
  useEffect(() => {
    if (!session?.auth_token) return undefined;
    const load = () => { refreshReels(); refreshCollections(); };
    load();
    const onVisible = () => { if (document.visibilityState === 'visible') load(); };
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      reelRequest.current?.abort();
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [session?.auth_token, refreshReels, refreshCollections]);

  // Routine polling stays quiet, including when a reel starts processing.
  const hasPending = reels.some(isPending);
  useEffect(() => {
    if (!session?.auth_token) return undefined;
    const timer = setInterval(() => {
      if (document.visibilityState !== 'visible') return;
      refreshReels({ background: true });
      refreshCollections();
    }, hasPending ? 3500 : 15000);
    return () => clearInterval(timer);
  }, [session?.auth_token, hasPending, refreshReels, refreshCollections]);

  // 3. Time spent: one heartbeat a minute while the page is visible (the server ignores extras)
  useEffect(() => {
    if (!ready || !session?.auth_token) return undefined;
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') api('/heartbeat', { method: 'POST' }).catch(() => {});
    }, 60000);
    return () => clearInterval(timer);
  }, [ready, session?.auth_token]);

  // --- Actions ---

  const saveLink = useCallback(async (url) => {
    const data = await api('/transcribe', { method: 'POST', body: { url } });
    if (data.duplicate) toast.info('That reel is already in your vault.');
    else toast.success('Saved. Transcribing now…');
    await refreshReels();
    return data.reel_id;
  }, [refreshReels]);

  // Full details come from a cache shared with the cards' prefetch (see reelCache.js)
  const getReel = useCallback((id) => fetchReel(id), []);

  const identifyMusic = useCallback(async (id, clip) => {
    const token = getToken();
    const { music_tracks: tracks } = await api(`/reels/${id}/music`, { method: 'POST', body: clip });
    if (getToken() !== token) throw new Error('Your session changed. Reopen the reel.');
    if (tracks.length) {
      putReels((prev) => prev.map((r) => r.id === id ? { ...r, music_tracks: tracks } : r));
    }
    return tracks;
  }, [putReels]);

  const deleteReels = useCallback(async (ids) => {
    const token = getToken();
    const set = new Set(ids);
    const before = reels;
    putReels((prev) => prev.filter((r) => !set.has(r.id)));
    try {
      if (ids.length === 1) await api(`/reels/${ids[0]}`, { method: 'DELETE' });
      else await api('/reels/batch/delete', { method: 'POST', body: { reel_ids: ids } });
      if (token !== getToken()) return;
      forgetReels(ids);
      pruneOffline(token, before.filter(r => !set.has(r.id)));
      toast.success(ids.length === 1 ? 'Reel removed' : `${ids.length} reels removed`);
      refreshCollections();
    } catch (err) {
      putReels(before);
      toast.error(err.message);
    }
  }, [reels, putReels, refreshCollections]);

  const retryReel = useCallback(async (id) => {
    try {
      await api(`/reels/${id}/retry`, { method: 'POST' });
      putReels((prev) => prev.map((r) => (r.id === id ? { ...r, status: 'processing', error_message: null } : r)));
      toast.info('Trying again…');
    } catch (err) {
      toast.error(err.message);
    }
  }, [putReels]);

  const moveReel = useCallback(async (id, collectionId) => {
    const data = await api(`/reels/${id}/collection`, { method: 'PATCH', body: { collection_id: collectionId } });
    putReels((prev) => prev.map((r) => (r.id === id ? { ...r, collection_id: data.collection_id, collection_name: data.collection_name } : r)));
    toast.success(collectionId ? `Moved to ${data.collection_name}` : 'Removed from collection');
    refreshCollections();
    return data;
  }, [putReels, refreshCollections]);

  // Adds reels to a collection without removing what's already there
  const addToCollection = useCallback(async (ids, collection) => {
    const keep = reels.filter((r) => r.collection_id === collection.id).map((r) => r.id);
    const all = [...new Set([...keep, ...ids])];
    await api('/reels/batch/assign', { method: 'POST', body: { reel_ids: all, collection_id: collection.id } });
    const set = new Set(ids);
    putReels((prev) => prev.map((r) => (set.has(r.id) ? { ...r, collection_id: collection.id, collection_name: collection.name } : r)));
    toast.success(`Added ${ids.length} to ${collection.name}`);
    refreshCollections();
  }, [reels, putReels, refreshCollections]);

  // Makes a collection contain exactly these reels
  const setCollectionReels = useCallback(async (collection, ids) => {
    await api('/reels/batch/assign', { method: 'POST', body: { reel_ids: ids, collection_id: collection.id } });
    const set = new Set(ids);
    putReels((prev) => prev.map((r) => {
      if (set.has(r.id)) return { ...r, collection_id: collection.id, collection_name: collection.name };
      if (r.collection_id === collection.id) return { ...r, collection_id: null, collection_name: null };
      return r;
    }));
    refreshCollections();
  }, [putReels, refreshCollections]);

  const createCollection = useCallback(async (name) => {
    const c = await api('/collections', { method: 'POST', body: { name } });
    putCollections((prev) => [{ ...c, thumbnails: [] }, ...prev.filter((x) => x.id !== c.id)]);
    return c;
  }, [putCollections]);

  const renameCollection = useCallback(async (collection, name) => {
    const data = await api(`/collections/${collection.id}`, { method: 'PATCH', body: { name } });
    putCollections((prev) => prev.map((c) => (c.id === collection.id ? { ...c, name: data.name } : c)));
    putReels((prev) => prev.map((r) => (r.collection_id === collection.id ? { ...r, collection_name: data.name } : r)));
    return data;
  }, [putCollections, putReels]);

  const deleteCollection = useCallback(async (collection) => {
    putCollections((prev) => prev.filter((c) => c.id !== collection.id));
    putReels((prev) => prev.map((r) => (r.collection_id === collection.id ? { ...r, collection_id: null, collection_name: null } : r)));
    try {
      await api(`/collections/${collection.id}`, { method: 'DELETE' });
      toast.success(`Deleted “${collection.name}”`);
    } catch (err) {
      toast.error(err.message);
      refreshCollections();
      refreshReels();
    }
  }, [putCollections, putReels, refreshCollections, refreshReels]);

  const translate = useCallback((id) => api(`/reels/${id}/translate`, { method: 'POST' }), []);

  const generatePairingCode = useCallback(() => api('/auth/generate-code', { method: 'POST', body: {} }), []);

  const refreshSession = useCallback(async () => {
    try {
      const token = getToken();
      const data = await api('/auth/session', { method: 'POST', body: { token: token || null } });
      if (token !== getToken()) return null;
      saveSession(data);
      if (token && token !== data.auth_token) { window.location.replace('/'); return null; }
      setSession(data);
      return data;
    } catch {
      return null;
    }
  }, []);

  const stats = useMemo(() => {
    const done = reels.filter((r) => r.status === 'completed');
    const tools = done.reduce((n, r) => n + (Array.isArray(r.action_items) ? r.action_items.length : 0), 0);
    const topics = new Set(done.map((r) => r.category).filter(Boolean)).size;
    return { reels: reels.length, tools, topics, collections: collections.length };
  }, [reels, collections]);

  return {
    session, ready, reels, library, collections, categories, syncState, stats,
    refreshReels, refreshCollections, refreshSession,
    saveLink, getReel, peekReel, identifyMusic, deleteReels, retryReel, moveReel, addToCollection, setCollectionReels,
    createCollection, renameCollection, deleteCollection, translate, generatePairingCode,
  };
}
