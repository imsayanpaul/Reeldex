import test from 'node:test';
import assert from 'node:assert/strict';
import { previewSteps, previewTools, toolsForReels } from '../src/lib/previewSteps.js';

test('a vault refresh drops deleted tool sources without mutating the library snapshot', () => {
  const tools = [
    { key: 'a', sources: [7, 8, 9] },
    { key: 'b', sources: [7] },
  ];
  const visible = toolsForReels(tools, [{ id: 8 }, { id: 9 }]);
  assert.deepEqual(visible, [{ key: 'a', sources: [8, 9] }]);
  assert.deepEqual(tools[0].sources, [7, 8, 9]);
  assert.equal(toolsForReels(undefined, []), undefined);
});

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

test('bookmark changes are immediate and independent of pending checkmarks', () => {
  const remove = { id: 7, token: 'owner', body: { step_key: 'a', kept: false } };
  const restore = { ...remove, body: { ...remove.body, kept: true } };
  const clicks = [toggle('a', true), remove];
  const preview = previewSteps(reels, clicks, 'owner');
  assert.deepEqual(preview[7].steps[0], { key: 'a', done: true, kept: false });
  assert.equal(previewSteps(preview, [restore], 'owner')[7].steps[0].kept, true);
  assert.equal(previewSteps(reels, clicks.slice(0, 1), 'owner')[7].steps[0].kept, true);
});

test('stars toggle immediately and stay isolated from tool and checklist writes', () => {
  const star = favourite => ({ token: 'owner', id: 7, body: { favourite } });
  const tools = [{ key: 'figma.com', favourite: false, tried: false }];
  const mark = { token: 'owner', body: { tool_key: 'figma.com', favourite: true } };
  const tried = { token: 'owner', body: { tool_key: 'figma.com', tried: true } };
  const changes = [star(true), toggle('a', true), mark, tried];
  const preview = previewSteps(reels, changes, 'owner');
  assert.equal(preview[7].favourite, true);
  assert.equal(preview[7].steps[0].done, true);
  assert.equal(previewSteps(reels, [...changes, star(false)], 'owner')[7].favourite, false);
  assert.deepEqual(previewTools(tools, changes, 'owner'), [{ key: 'figma.com', favourite: true, tried: true }]);
  assert.equal(previewTools(tools, [tried], 'owner')[0].favourite, false);
  assert.equal(previewTools(tools, changes, 'other'), tools);
});

test('older replies cannot undo a newer tap, and failed saves roll back independently', () => {
  const confirmed = previewSteps(reels, [toggle('a', true)], 'owner');
  const pending = [toggle('b', true), toggle('a', false)];
  assert.deepEqual(previewSteps(confirmed, pending, 'owner')[7].steps.map(s => s.done), [false, true]);
  assert.deepEqual(previewSteps(confirmed, pending.slice(1), 'owner')[7].steps.map(s => s.done), [false, false]);
  assert.equal(previewSteps(confirmed, [], 'owner'), confirmed);
});
