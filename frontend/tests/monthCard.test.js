import test from 'node:test';
import assert from 'node:assert/strict';
import { cardData, monthLabel, stepMonth } from '../src/lib/monthCard.js';

test('month navigation crosses years and handles leap years without device offsets', () => {
  assert.equal(stepMonth('2024-01', -1), '2023-12');
  assert.equal(stepMonth('2024-12', 1), '2025-01');
  assert.equal(stepMonth('2024-03', -1), '2024-02');
  assert.equal(monthLabel('2024-02'), 'February 2024');
});

test('story export accepts only selected numeric metrics and a validated month', () => {
  const counts = {
    tools: 7, saves: 24, stars: 2, notes: 'Private', title: 'Private reel',
    token: 'rm_private', author: 'person', vault: 'https://example.test', creators: 'hidden', revisits: null,
  };
  const data = cardData('2024-10', true, counts, Object.keys(counts).filter(key => key !== 'saves'));
  assert.deepEqual(data, { month: 'OCT 2024', ongoing: true,
    rows: [{ label: 'Unique tools', value: '7' }, { label: 'Starred saves', value: '2' }] });
  assert.deepEqual(cardData('2024-10', false, counts, []).rows, []);
  assert.throws(() => cardData('2025-01?token=abc', false, counts, []));
});
