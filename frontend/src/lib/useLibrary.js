import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { toast } from 'sonner';
import { api } from './api';
import { getToken } from './session';
import { previewSteps, previewTools, toolsForReels } from './previewSteps';

// Private fields stay in memory, outside the persistent card and transcript caches.
export function useLibrary(token, reels) {
  const [snapshot, setSnapshot] = useState(null);
  const [failed, setFailed] = useState(null);
  const [busy, setBusy] = useState({});
  const [changes, setChanges] = useState([]);
  const pending = useRef(new Map());
  const request = useRef(null);
  const deferred = useRef(false);

  const refresh = useCallback(async () => {
    if (!token || token !== getToken()) return;
    if (pending.current.size) { deferred.current = true; return; }
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    try {
      const data = await api('/library', { signal: controller.signal });
      if (controller.signal.aborted || token !== getToken()) return;
      if (!data?.reels || !Array.isArray(data.tools)) throw new Error();
      setSnapshot({ token, ...data });
      setFailed(null);
    } catch {
      if (!controller.signal.aborted && token === getToken()) setFailed(token);
    } finally {
      if (request.current === controller) request.current = null;
    }
  }, [token]);

  useEffect(() => {
    const visible = () => { if (!document.hidden) refresh(); };
    const timer = setTimeout(refresh, 0);
    document.addEventListener('visibilitychange', visible);
    return () => {
      clearTimeout(timer);
      request.current?.abort();
      document.removeEventListener('visibilitychange', visible);
    };
  }, [refresh, reels]);

  const save = async (key, path, body, merge) => {
    if (!token || token !== getToken()) return false;
    const previous = pending.current.get(key);
    const toggle = typeof body.favourite === 'boolean' || typeof body.tried === 'boolean' ||
      body.step_key && (typeof body.done === 'boolean' || typeof body.kept === 'boolean');
    if (previous && !toggle) return false;
    if (request.current) {
      request.current.abort();
      deferred.current = true;
    }
    const change = { token, id: key, body };
    if (toggle) setChanges(prev => [...prev, change]);
    if (!previous) setBusy(prev => ({ ...prev, [key]: true }));

    // A PATCH returns the entire reel's state. Keep writes in click order and
    // replay later clicks over each confirmed reply, even if an earlier save fails.
    const send = async () => {
      if (token !== getToken()) return false;
      try {
        const data = await api('/library/' + path, { method: 'PATCH', body });
        if (token !== getToken()) return false;
        setSnapshot(prev => prev?.token === token ? merge(prev, data) : prev);
        return true;
      } catch (error) {
        if (error.status === 409) deferred.current = true;
        if (token === getToken()) {
          const message = body.favourite !== undefined ? 'Couldn’t update favourites. ' :
            body.tried !== undefined ? 'Couldn’t update tool. ' : body.kept !== undefined ? 'Couldn’t update bookmark. ' : 'Couldn’t save step. ';
          toast.error(toggle ? message + error.message : error.message);
        }
        return false;
      }
    };
    const task = previous ? previous.then(send) : send();
    pending.current.set(key, task);
    try {
      return await task;
    } finally {
      if (toggle) setChanges(prev => prev.filter(item => item !== change));
      if (pending.current.get(key) === task) {
        pending.current.delete(key);
        setBusy(prev => ({ ...prev, [key]: false }));
        if (deferred.current && !pending.current.size) {
          deferred.current = false;
          refresh();
        }
      }
    }
  };

  const visit = useCallback(async id => {
    if (!token || getToken() !== token) return [];
    const data = await api('/discovery/reels/' + id + '/visit', { method: 'POST' });
    if (getToken() !== token) return [];
    const opened = new Date().toISOString();
    setSnapshot(prev => prev?.token === token ? { ...prev, reminders: {
      ...prev.reminders, [id]: { ...prev.reminders?.[id], opened },
    } } : prev);
    return data.related || [];
  }, [token]);

  const current = snapshot?.token === token && token === getToken() ? snapshot : null;
  const tools = useMemo(() => toolsForReels(current?.tools, reels), [current?.tools, reels]);
  const visibleTools = useMemo(() => previewTools(tools, changes, token), [tools, changes, token]);
  const visibleReels = useMemo(() => previewSteps(current?.reels, changes, token), [current?.reels, changes, token]);
  return {
    ready: !!current, error: !!token && failed === token, refresh, busy,
    visit, reminders: current?.reminders, searches: current?.searches,
    reels: visibleReels, tools: visibleTools,
    edit: (id, body) => save(id, 'reels/' + id, body, (prev, data) =>
      ({ ...prev, reels: { ...prev.reels, [id]: data } })),
    editTool: (tool, body) => save(tool.key, 'tools', { ...body, tool_key: tool.key, source_id: tool.sources[0] },
      (prev, data) => ({ ...prev, tools: prev.tools.map(t => t.key === tool.key ? { ...t, ...data } : t) })),
  };
}
