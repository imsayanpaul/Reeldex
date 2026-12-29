export const defaults = { creator: '', language: '', collection: '', from: '', to: '', sort: 'relevance', fresh: false };

export function localDay(iso) {
  if (!iso) return '';
  const d = new Date(/Z$|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + 'Z');
  if (Number.isNaN(d.getTime())) return '';
  return [d.getFullYear(), String(d.getMonth()+1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-');
}

export function applyFilters(reels, filters, fresh) {
  const { creator, language, collection, from, to, sort } = filters;
  const rows = reels.filter((r) => {
    if (creator && creator !== r.author) return false;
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
