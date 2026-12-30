import { creatorHandle } from './vaultSearch.js';

export function smartGroups(kind, reels, library) {
  if (kind === 'search') return (library.searches || []).map(s => ({ id: s.id, label: s.query, kind }));
  if (kind === 'tool') return (library.tools || []).map(t =>
    ({ key: t.key, label: t.name, kind, ids: t.sources })).sort((a, b) => b.ids.length - a.ids.length);
  const map = new Map();
  const names = kind === 'language' && Intl.DisplayNames && new Intl.DisplayNames(['en'], { type: 'language' });
  for (const r of reels) {
    const key = kind === 'creator' ? creatorHandle(r) : kind === 'language' ? r.language : r.category;
    if (!key) continue;
    let label = kind === 'creator' ? '@' + key : key;
    if (names) label = key === 'no-audio' ? 'No audio' : key === 'und' ? 'Unknown' : /^[a-z]{2,3}$/i.test(key) ? names.of(key) : key;
    if (!map.has(key)) map.set(key, { key, label, kind, ids: [] });
    map.get(key).ids.push(r.id);
  }
  return [...map.values()].sort((a, b) => b.ids.length - a.ids.length || a.label.localeCompare(b.label));
}

const day = 86400000;
const timestamp = iso => Date.parse(/[Z+]|-\d\d:\d\d$/.test(iso) ? iso : iso + 'Z');

export function rediscover(reels, library, now, recent = []) {
  const week = Math.floor(now / (7 * day));
  const buckets = [[], [], [], []];
  const eligible = reels.filter(r => r.status === 'completed');
  const recentIds = new Set(eligible.filter(r => now - timestamp(r.created_at) < 7 * day).map(r => r.id));
  const linked = new Map();
  for (const t of library.tools || []) {
    if (t.sources.some(id => recentIds.has(id))) {
      for (const id of t.sources) linked.set(id, t.name);
    }
  }
  const tags = new Set(eligible.filter(r => recentIds.has(r.id)).flatMap(r => r.tags || []));
  for (const r of eligible) {
    const age = Math.floor((now - timestamp(r.created_at)) / day);
    const flags = library.reminders?.[r.id] || {};
    if (!(age >= 7) || flags.dismissed || (flags.until && timestamp(flags.until) > now) ||
        (flags.opened && now - timestamp(flags.opened) < 7 * day)) continue;
    const steps = library.reels?.[r.id]?.steps || [];
    const shared = (r.tags || []).find(tag => tags.has(tag));
    const add = (i, reason) => buckets[i].push({ reel: r, reason });
    if (age >= 30 && age < 37) add(0, 'Saved about a month ago');
    if (age >= 90 && age < 97) add(0, 'Saved about three months ago');
    if (steps.some(s => !s.done)) add(1, 'Unfinished steps');
    if (linked.has(r.id) || shared) add(2, 'Like a recent save · ' + (linked.get(r.id) || shared));
    if (!flags.opened && !recent.includes(r.id)) add(3, 'Waiting in your vault');
  }
  const result = [], seen = new Set();
  // Rotate through the reasons first, then fill remaining slots with distinct saves.
  for (let i = 0; i < buckets.length * 3; i++) {
    const rows = buckets[(week + i) % buckets.length].filter(x => !seen.has(x.reel.shortcode || x.reel.id));
    if (!rows.length) continue;
    rows.sort((a, b) => a.reel.id - b.reel.id);
    const pick = rows[week % rows.length];
    result.push(pick);
    seen.add(pick.reel.shortcode || pick.reel.id);
    if (result.length === 3) break;
  }
  return result;
}

// Only turn a claim into a task when its numbered source exists.
export function planItems(message) {
  const tasks = [];
  for (const line of message.content.split('\n')) {
    const match = line.match(/^- (.+) · \[?Source (\d+)(?:\]\([^)]+\))?$/);
    if (!match) continue;
    const source = message.citations?.[Number(match[2]) - 1];
    if (source?.reel_id || source?.id) tasks.push({ text: match[1].replaceAll('**', ''), source });
  }
  return tasks.slice(0, 30);
}
