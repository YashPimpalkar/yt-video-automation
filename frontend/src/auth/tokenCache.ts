const EARLY_MS = 30_000;

export function jwtExpiry(token: string): number {
  try {
    const part = token.split(".")[1] ?? "";
    const json = atob(part.replaceAll("-", "+").replaceAll("_", "/"));
    return Number((JSON.parse(json) as { exp?: number }).exp ?? 0) * 1000;
  } catch {
    return 0;
  }
}

/** Keeps the Neon Auth JWT in memory and fetches a new one shortly before it expires. */
export function createTokenCache(fetchToken: () => Promise<string | null>, now: () => number = Date.now) {
  let token: string | null = null;
  let expires = 0;
  let pending: Promise<string | null> | null = null;

  async function load(): Promise<string | null> {
    try {
      token = await fetchToken();
      expires = token ? jwtExpiry(token) : 0;
      return token;
    } finally {
      pending = null;
    }
  }

  return {
    get(): Promise<string | null> {
      if (token && now() < expires - EARLY_MS) return Promise.resolve(token);
      pending ??= load();
      return pending;
    },
    clear(): void {
      token = null;
      expires = 0;
    },
  };
}
