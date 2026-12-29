import test from 'node:test';
import assert from 'node:assert/strict';
import { applyFilters, creatorsFor } from '../src/lib/vaultSearch.js';

test('creator directory groups handles and keeps uncertain names separate', () => {
  const rows = [
    { id: 1, author: 'J Doe', author_handle: 'j.doe', created_at: '2026-01-01', category: 'Tech' },
    { id: 2, author: '@J.Doe', created_at: '2026-02-01', category: 'Art' },
    { id: 3, author: 'J Doe' }, { id: 4, author: 'J Doe' },
    { id: 5, author: 'somebody', author_handle: '' }, { id: 6, author: 'somebody', author_handle: '' },
  ];
  const groups = creatorsFor(rows);
  assert.equal(groups.length, 5);
  assert.deepEqual([...groups[0].topics], ['Tech', 'Art']);
  assert.equal(groups[0].latest, '2026-02-01');
  assert.deepEqual(applyFilters(rows, { creator: 'j.doe' }), rows.slice(0, 2));
});

test('personal filters combine and exclude empty checklists', () => {
  const rows = [
    { id: 1, personal: { note: 'Recipe', favourite: true, steps: [{ done: false }] } },
    { id: 2, personal: { favourite: true, steps: [{ done: true }] } },
    { id: 3, personal: { steps: [] } }, { id: 4 },
  ];
  assert.deepEqual(applyFilters(rows, { favourites: true }), rows.slice(0, 2));
  assert.deepEqual(applyFilters(rows, { unfinished: true }), [rows[0]]);
  assert.deepEqual(applyFilters(rows, { notes: true, favourites: true }), [rows[0]]);
});
