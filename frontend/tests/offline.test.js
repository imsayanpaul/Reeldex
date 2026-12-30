import test from 'node:test';
import assert from 'node:assert/strict';
import { cacheOpenedSummary, clearDevice, consumeLaunchParams, enableOffline, offlineData, pruneOffline, saveSession, storage } from '../src/lib/session.js';

function device(t) {
  const cache = new Map();
  globalThis.window = {
    location: new URL('https://example.test/'),
    localStorage: {
      getItem: key => cache.get(key) ?? null,
      setItem: (key, value) => cache.set(key, value),
      removeItem: key => cache.delete(key),
    },
    history: { replaceState() {} },
  };
  t.after(() => { delete globalThis.window; });
  saveSession({ auth_token: 'first', user_id: 12 });
}

const reel = { id: 1, status: 'completed', title: 'A title', transcript: 'hidden', note: 'private' };

test('offline mode stores only opted-in completed summaries and forgets deleted items', t => {
  device(t);
  cacheOpenedSummary('first', reel, 'sample');
  assert.equal(offlineData(), null);
  assert.ok(enableOffline(true));
  cacheOpenedSummary('first', { ...reel, status: 'processing' }, 'sample');
  cacheOpenedSummary('other', reel, 'sample');
  cacheOpenedSummary('first', reel, 'https://example.test/?token=hidden');
  assert.deepEqual(offlineData().items, []);
  for (let i = 1; i <= 43; i++) cacheOpenedSummary('first', { ...reel, id: i }, 'sample');
  const data = offlineData();
  assert.equal(data.items.length, 40);
  assert.equal(data.items[0].id, 43);
  assert.deepEqual(Object.keys(data.items[0]).sort(), ['id', 'summary', 'title', 'updated']);
  assert.ok(!JSON.stringify(data).includes('first'));
  pruneOffline('first', [{ id: 42 }]);
  assert.equal(offlineData().items.length, 1);
  enableOffline(false);
  assert.equal(offlineData(), null);
});

test('switching accounts clears saved summaries before app startup and rejects stale responses', t => {
  device(t);
  enableOffline(true);
  cacheOpenedSummary('first', reel, 'secret');
  window.location.search = '?token=second';
  consumeLaunchParams();
  assert.equal(storage.get('reeldex_offline'), null);
  saveSession({ auth_token: 'second', user_id: 34 });
  enableOffline(true);
  cacheOpenedSummary('first', reel, 'secret');
  assert.deepEqual(offlineData().items, []);
  cacheOpenedSummary('second', reel, 'new data');
  clearDevice();
  assert.equal(storage.get('reeldex_offline'), null);
  assert.equal(storage.get('reelmind_token'), null);
});
