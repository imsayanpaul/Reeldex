import { getToken } from './session';

const ROOT = (import.meta.env.VITE_API_URL || 'https://reeldex-api.onrender.com').replace(/\/+$/, '');
export const API_BASE = `${ROOT}/api`;

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// JSON request with the session token in the Authorization header (never the URL)
export async function api(path, { method = 'GET', body, signal, audio = false } = {}) {
  const headers = { Accept: audio ? 'audio/mpeg' : 'application/json' };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const binary = body instanceof ArrayBuffer;
  if (body !== undefined) headers['Content-Type'] = binary ? 'application/octet-stream' : 'application/json';

  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      cache: 'no-store',
      method,
      headers,
      body: binary ? body : JSON.stringify(body),
      signal,
    });
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    throw new ApiError('Can’t reach ReelDex. Check your connection and try again.', 0);
  }

  if (audio && res.ok) {
    if (!res.headers.get('content-type')?.startsWith('audio/')) throw new ApiError('Audio unavailable. Try again.', res.status);
    const parts = Number(res.headers.get('X-Reading-Parts')) || 1;
    return { blob: await res.blob(), parts };
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = typeof data?.detail === 'string' ? data.detail : null;
    const fallback = res.status === 429 ? 'Too many requests. Wait a moment and try again.' : 'Something went wrong. Please try again.';
    throw new ApiError(detail || fallback, res.status);
  }
  return data;
}

// /api/thumbnail/… paths come back relative; make them absolute for <img>
export function assetUrl(url) {
  if (!url) return null;
  return url.startsWith('/api/') ? `${ROOT}${url}` : url;
}

export function reelThumb(reel) {
  if (!reel) return null;
  return assetUrl(reel.thumbnail_url || (reel.shortcode ? `/api/thumbnail/${reel.shortcode}` : null));
}
