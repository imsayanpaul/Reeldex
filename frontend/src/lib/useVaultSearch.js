import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api } from './api';
import { getToken } from './session';
import { applyFilters, mergeResults } from './vaultSearch';
import { cleanActions, summaryText } from './format';

export function countOutcome(event) {
  return api('/outcome', { method: 'POST', body: { event } });
}

export function useVaultSearch(reels, query, filters, fresh, onOpen, version = reels) {
  const text = query.trim().toLowerCase();
  const [response, setResponse] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const tracked = useRef(null);
  const token = getToken();
  const index = useMemo(() => reels.map(r => [r.title, r.author, r.category, r.personal?.note, summaryText(r.summary), r.preview_text,
    ...(r.music_tracks || []).map(track => track.title + ' ' + track.artist),
    ...(r.tags || []), ...cleanActions(r.action_items).map(a => a.text), r.collection_name,
  ].filter(Boolean).join(' ').toLowerCase()), [reels]);

  useEffect(() => {
    tracked.current = null;
  }, [text, token]);

  useEffect(() => {
    if (!text || !token) return;
    const request = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const hits = await api('/reels/search', { method: 'POST', body: { query: text }, signal: request.signal });
        if (!Array.isArray(hits)) throw new Error('Invalid search response');
        if (!request.signal.aborted && token === getToken()) setResponse({ text, token, version, attempt, hits });
      } catch {
        if (!request.signal.aborted && token === getToken()) setResponse({ text, token, version, attempt, error: true });
      }
    }, 300);
    return () => { clearTimeout(timer); request.abort(); };
  }, [text, version, token, attempt]);

  const current = response?.text === text && response.token === token && response.version === version && response.attempt === attempt ? response : null;
  const results = useMemo(() => {
    if (!text) return reels;
    const terms = text.split(/\s+/);
    const local = reels.filter((_, i) => terms.every(w => /^[a-z0-9]{1,2}$/.test(w)
      ? index[i].split(/[^a-z0-9]+/).includes(w) : index[i].includes(w)));
    return mergeResults(reels, local, current?.hits || []);
  }, [text, index, reels, current]);
  const filtered = useMemo(() => applyFilters(results, filters, fresh), [results, filters, fresh]);

  // Count a settled search once, or immediately if a local result is opened.
  const record = useCallback((opened) => {
    if (!text || token !== getToken()) return;
    if (!tracked.current) {
      tracked.current = { opened: false };
      countOutcome('search').catch(() => {});
      if (!opened && !filtered.length) countOutcome('zero').catch(() => {});
    }
    if (opened && !tracked.current.opened) {
      tracked.current.opened = true;
      countOutcome('opened').catch(() => {});
    }
  }, [text, token, filtered.length]);
  useEffect(() => {
    if (!current?.hits) return;
    const timer = setTimeout(() => record(false), 600);
    return () => clearTimeout(timer);
  }, [current, record]);
  const openResult = useCallback((id) => {
    const match = filtered.find(r => r.id === id)?.match;
    record(true);
    onOpen(id, match?.slide, match);
  }, [filtered, record, onOpen]);
  return { filtered, openResult, pending: !!text && !current, error: current?.error, retry: () => setAttempt(n => n + 1) };
}
