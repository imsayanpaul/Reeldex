import test from 'node:test';
import assert from 'node:assert/strict';
import { applyFilters, defaults, mergeResults, newIds, localDay } from '../src/lib/vaultSearch.js';

const reels = [
  { id: 4, author: 'alice', collection_id: 5, category: 'Tech', language: 'hi', created_at: '2026-12-21T11:00:00' },
  { id: 2, author: 'bob', language: 'en', created_at: '2026-12-01T11:00:00' },
];

test('all filter types combine with an inclusive local date range', () => {
  const day = localDay(reels[0].created_at);
  const filters = { creator: 'alice', collection: '5', language: 'hi', from: day, to: day };
  assert.deepEqual(applyFilters(reels, filters), reels.slice(0, 1));
  assert.deepEqual(applyFilters(reels, { ...filters, language: 'en' }), []);
  assert.equal(applyFilters(reels, { sort: 'oldest' })[0].id, 2);
  assert.equal(reels[0].id, 4);
});

test('new saves require a prior successful visit and respect deletions', () => {
  assert.equal(newIds(reels, null).size, 0);
  const fresh = newIds(reels, [1, 2]);
  assert.deepEqual(applyFilters(reels, { ...defaults, fresh: true }, fresh), [reels[0]]);
});

test('server ranking and excerpts win, deleted IDs are ignored, local matches survive', () => {
  const found = mergeResults(reels, reels, [{ id: 2, match: { start: 0 } }, { id: 99 }]);
  assert.deepEqual(found.map(r => r.id), [2, 4]);
  assert.equal(found[0].match.start, 0);
});
