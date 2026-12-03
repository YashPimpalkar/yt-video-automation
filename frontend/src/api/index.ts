import { authClient } from "../auth/authClient";
import { createTokenCache } from "../auth/tokenCache";
import { createApi } from "./client";

export const tokens = createTokenCache(async () => {
  // @neon/auth puts the JWT (from the set-auth-jwt header) on session.token and caches it until it expires
  const { data } = await authClient.getSession();
  const token = data?.session.token;
  return token && token.split(".").length === 3 ? token : null;
});

export const api = createApi({ baseUrl: import.meta.env.VITE_API_URL ?? "", getToken: () => tokens.get() });
