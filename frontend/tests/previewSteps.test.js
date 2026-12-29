import test from 'node:test';
import assert from 'node:assert/strict';
import { previewSteps } from '../src/lib/previewSteps.js';

const reels = {
  7: { note: 'Keep this', steps: [{ key: 'a', done: false, kept: true }, { key: 'b', done: false }] },
  8: { steps: [{ key: 'a', done: false }] },
};
const toggle = (step_key, done) => ({ id: 7, token: 'owner', body: { step_key, done } });

test('show the last tap immediately without changing confirmed data or another save', () => {
  const changes = [toggle('a', true), toggle('b', true), toggle('a', false)];
  const preview = previewSteps(reels, changes, 'owner');
  assert.deepEqual(preview[7].steps.map(s => s.done), [false, true]);
  assert.equal(preview[7].steps[0].kept, true);
  assert.equal(preview[7].note, 'Keep this');
  assert.equal(preview[8], reels[8]);
  assert.deepEqual(reels[7].steps.map(s => s.done), [false, false]);
  assert.deepEqual(previewSteps(reels, changes, 'other'), reels);
});

test('older replies cannot undo a newer tap, and failed saves roll back independently', () => {
  const confirmed = previewSteps(reels, [toggle('a', true)], 'owner');
  const pending = [toggle('b', true), toggle('a', false)];
  assert.deepEqual(previewSteps(confirmed, pending, 'owner')[7].steps.map(s => s.done), [false, true]);
  assert.deepEqual(previewSteps(confirmed, pending.slice(1), 'owner')[7].steps.map(s => s.done), [false, false]);
  assert.equal(previewSteps(confirmed, [], 'owner'), confirmed);
});
