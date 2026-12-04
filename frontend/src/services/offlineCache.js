const PREFIX = "r2.cache.";

export function cacheGet(key) {
  try {
    const raw = window.localStorage.getItem(PREFIX + key);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed?.value ?? null;
  } catch {
    return null;
  }
}

export function cacheSet(key, value) {
  try {
    window.localStorage.setItem(
      PREFIX + key,
      JSON.stringify({ value, savedAt: new Date().toISOString() }),
    );
  } catch {
    /* quota / private mode */
  }
}

export function cacheRemove(key) {
  try {
    window.localStorage.removeItem(PREFIX + key);
  } catch {
    /* ignore */
  }
}

/**
 * Fetch live data; on success cache it. On network failure return cached value.
 * `key` should be user-specific when data is scoped.
 */
export async function withOfflineCache(key, loader, { allow = true } = {}) {
  if (!allow) return loader();
  try {
    const data = await loader();
    cacheSet(key, data);
    return data;
  } catch (error) {
    const cached = cacheGet(key);
    if (cached != null && (error?.status === 0 || !navigator.onLine)) {
      return { __fromCache: true, data: cached };
    }
    // also fallback to cache on 5xx/network-ish errors
    if (cached != null && (!error?.status || error.status >= 500)) {
      return { __fromCache: true, data: cached };
    }
    throw error;
  }
}
