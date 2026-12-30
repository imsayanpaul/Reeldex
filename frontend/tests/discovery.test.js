import test from 'node:test';
import assert from 'node:assert/strict';
import { planItems, smartGroups, rediscover } from '../src/lib/discovery.js';

const now = Date.parse('2026-10-31T00:00:00Z');
const day = 86400000;
const rows = [1, 30, 90, 22, 44].map((age, i) => ({
  id: i + 1, status: 'completed', collection_id: 11, author_handle: 'example.user',
  category: 'Design', language: 'hi', created_at: new Date(now - day * age).toISOString(),
}));
const library = {
  tools: [{ key: 'figma.com', name: 'Figma', sources: [1, 5] }],
  reels: { 4: { steps: [{ done: false }] } },
  reminders: {},
};

test('smart views overlap without changing the folder and include new saves', () => {
  for (const kind of ['topic', 'creator', 'language']) {
    assert.deepEqual(smartGroups(kind, rows, library)[0].ids, [1, 2, 3, 4, 5]);
    assert.equal(smartGroups(kind, rows.slice(1), library)[0].ids.length, 4);
  }
  assert.deepEqual(smartGroups('tool', rows, library)[0].ids, [1, 5]);
  assert.ok(rows.every(r => r.collection_id === 11));
});

test('weekly picks are stable, unique and honour dismissals, snoozes and recent opens', () => {
  const first = rediscover(rows, library, now);
  assert.equal(new Set(first.map(r => r.reel.id)).size, 3);
  assert.deepEqual(rediscover(rows, library, now + 1000), first);
  const reminders = { 2: { dismissed: true }, 3: { until: new Date(now + day).toISOString() },
    4: { opened: new Date(now - day).toISOString() } };
  const picks = rediscover(rows, { ...library, reminders }, now);
  assert.deepEqual(picks.map(r => r.reel.id), [5]);
  assert.match(picks[0].reason, /Figma/);
  // The newest save also ages into eligibility. Exclude it as recently viewed
  // so the three remaining candidates all fit and the snooze can be observed.
  const later = rediscover(rows, { ...library, reminders }, now + 8 * day, [1]);
  assert.deepEqual(later.map(r => r.reel.id).sort(), [3, 4, 5]);
  assert.equal(rediscover(rows.slice(0, 1), library, now).length, 0);
});

test('checklists only include cited lines with matching source IDs', () => {
  const citations = [{ reel_id: 8 }, { id: 12 }];
  const tasks = planItems({ content: '- **Sketch** · [Source 1](https://www.instagram.com/reel/a/)\n- Practice · Source 2\n- Nope · Source 3\nIgnore this', citations });
  assert.deepEqual(tasks, [{ text: 'Sketch', source: citations[0] }, { text: 'Practice', source: citations[1] }]);
});
