export const defaults = { creator: '', language: '', collection: '', from: '', to: '', sort: 'relevance', fresh: false, favourites: false, unfinished: false, notes: false };

export function creatorHandle(reel) {
  // Older records used one field for handles and fallback display names.
  const raw = reel.author_handle ?? reel.author ?? '';
  if (!/^@?[a-z0-9._]{1,30}$/i.test(raw) || /^(unknown|instagram|user)$/i.test(raw)) return '';
  if (reel.author_handle == null && !/[@._0-9]/.test(raw) && raw !== raw.toLowerCase()) return '';
  return raw.replace(/^@/, '').toLowerCase();
}

export function creatorsFor(reels) {
  const groups = new Map();
  for (const r of reels) {
    const handle = creatorHandle(r);
    const key = handle || 'save:' + r.id;
    if (!groups.has(key)) groups.set(key, {
      key, handle, name: handle ? '@' + handle : r.author || 'Unknown creator', topics: new Set(), sources: [], latest: '',
    });
    const group = groups.get(key);
    group.sources.push(r.id);
    if (r.category) group.topics.add(r.category);
    if (r.created_at > group.latest) group.latest = r.created_at;
  }
  return [...groups.values()].sort((a, b) => b.sources.length - a.sources.length || b.latest.localeCompare(a.latest));
}

export function localDay(iso) {
  if (!iso) return '';
  const d = new Date(/Z$|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + 'Z');
  if (Number.isNaN(d.getTime())) return '';
  return [d.getFullYear(), String(d.getMonth()+1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-');
}

export function applyFilters(reels, filters, fresh) {
  const { creator, language, collection, from, to, sort } = filters;
  const rows = reels.filter((r) => {
    if (creator && creator !== creatorHandle(r)) return false;
    if (filters.favourites && !r.personal?.favourite) return false;
    if (filters.notes && !r.personal?.note) return false;
    if (filters.unfinished && !r.personal?.steps.some(s => !s.done)) return false;
    if (language && language !== r.language) return false;
    if (collection && collection !== String(r.collection_id)) return false;
    if (filters.fresh && !fresh.has(r.id)) return false;
    if (from || to) {
      const day = localDay(r.created_at);
      if (!day || (from && day < from) || (to && day > to)) return false;
    }
    return true;
  });
  if (sort === 'newest' || sort === 'oldest') {
    rows.sort((a, b) => (String(b.created_at || '').localeCompare(String(a.created_at || ''))) * (sort === 'newest' ? 1 : -1));
  }
  return rows;
}

export function mergeResults(reels, local, hits) {
  const cards = new Map(reels.map(r => [r.id, r]));
  const result = new Map();
  for (const hit of hits) {
    if (cards.has(hit.id)) result.set(hit.id, { ...cards.get(hit.id), match: hit.match });
  }
  for (const r of local) if (!result.has(r.id)) result.set(r.id, r);
  return [...result.values()];
}

export function newIds(reels, previous) {
  if (!Array.isArray(previous)) return new Set();
  const seen = new Set(previous);
  return new Set(reels.filter(r => !seen.has(r.id)).map(r => r.id));
}
