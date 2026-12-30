// Session token storage. The DM magic link arrives as ?token=…; we store it and
// remove it from the address bar so it doesn't linger in history or screenshots.
const TOKEN_KEY = 'reelmind_token'; // kept from earlier versions so existing sessions survive
const NAME_KEY = 'reelmind_display_name';
const LINKED_KEY = 'reelmind_is_linked';
export const REELS_KEY = 'reelmind_cached_reels';
export const COLLECTIONS_KEY = 'reelmind_cached_collections';

export const storage = {
  get(key) {
    try { return window.localStorage.getItem(key); } catch { return null; }
  },
  set(key, value) {
    try { window.localStorage.setItem(key, typeof value === 'string' ? value : JSON.stringify(value)); } catch { /* private mode */ }
  },
  remove(key) {
    try { window.localStorage.removeItem(key); } catch { /* private mode */ }
  },
  json(key, fallback) {
    try {
      const raw = window.localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  },
};

// Replace a DM link with a normal reel route before the first render. Closing
// the sheet during sign-in must not reopen it when sign-in finishes.
export function consumeLaunchParams() {
  const url = new URL(window.location.href);
  const params = url.searchParams;
  if (!params.has('token') && !params.has('new_reel')) return;

  const token = params.get('token');
  if (token && token !== getToken()) {
    // Don't preview the previous account's library while the new one loads.
    try {
      for (const key of ['reeldex_chat', 'reeldex_chat_id', 'reeldex_chat_scope']) sessionStorage.removeItem(key);
    } catch { /* private mode */ }
    storage.remove(REELS_KEY);
    storage.remove(COLLECTIONS_KEY);
    storage.remove(NAME_KEY);
    storage.remove(LINKED_KEY);
    storage.set(TOKEN_KEY, token);
  }
  const reel = Number(params.get('new_reel'));
  if (Number.isSafeInteger(reel) && reel > 0) {
    const [path, query] = url.hash.split('?');
    const route = new URLSearchParams(query);
    route.set('reel', String(reel));
    url.hash = `${path || '#/vault'}?${route}`;
  }
  params.delete('token');
  params.delete('new_reel');
  window.history.replaceState(null, '', url);
}

export function getToken() {
  return storage.get(TOKEN_KEY) || '';
}

export function saveSession(data) {
  if (data?.auth_token) storage.set(TOKEN_KEY, data.auth_token);
  if (data?.display_name) storage.set(NAME_KEY, data.display_name);
  if (data?.is_instagram_linked !== undefined) storage.set(LINKED_KEY, String(data.is_instagram_linked));
}

export function cachedSession() {
  return {
    auth_token: getToken(),
    display_name: storage.get(NAME_KEY) || '',
    is_instagram_linked: storage.get(LINKED_KEY) === 'true',
    instagram_username: null,
  };
}
