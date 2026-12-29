import assert from 'node:assert/strict';
import test from 'node:test';
import { cachedSession, consumeLaunchParams, REELS_KEY, storage } from '../src/lib/session.js';

function launch(t, path) {
  const cache = new Map([['reelmind_token', 'current'], [REELS_KEY, '[{"id":12}]']]);
  const location = new URL(path, 'https://example.test');
  globalThis.window = {
    location,
    localStorage: {
      getItem: (key) => cache.get(key) ?? null,
      setItem: (key, value) => cache.set(key, value),
      removeItem: (key) => cache.delete(key),
    },
    history: { replaceState: (_, __, url) => { location.href = url; } },
  };
  t.after(() => { delete globalThis.window; });
  consumeLaunchParams();
  return location;
}

test('a DM resolves the reel and session before rendering and removes the token', (t) => {
  const url = launch(t, '/?token=other&new_reel=828&source=dm');
  assert.equal(url.href, 'https://example.test/?source=dm#/vault?reel=828');
  assert.equal(cachedSession().auth_token, 'other');
  assert.equal(storage.get(REELS_KEY), null);
  url.hash = '#/vault';
  consumeLaunchParams();
  assert.equal(url.hash, '#/vault');
});

test('a returning user keeps cached previews and the collection and slide route', (t) => {
  const url = launch(t, '/?token=current&new_reel=12#/collections/3?slide=2');
  assert.equal(url.hash, '#/collections/3?slide=2&reel=12');
  assert.deepEqual(storage.json(REELS_KEY, []), [{ id: 12 }]);
});

test('a direct hash link and a token-only link leave the intended view intact', (t) => {
  const url = launch(t, '/#/vault?reel=828');
  assert.equal(url.hash, '#/vault?reel=828');
  url.search = '?token=current';
  consumeLaunchParams();
  assert.equal(url.href, 'https://example.test/#/vault?reel=828');
});

test('a malformed DM link cannot open a bogus reel', (t) => {
  const url = launch(t, '/?new_reel=Infinity');
  assert.equal(url.href, 'https://example.test/');
});
