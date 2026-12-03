import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { api, tokens } from "../api";
import { keys } from "../api/hooks";
import type { Me } from "../api/types";
import { Button, Card, ErrorText } from "../components/ui";
import { LoginForm } from "../pages/LoginForm";
import { authClient } from "./authClient";
import { MeContext } from "./context";

function Centered({ children }: { children: ReactNode }) {
  return <div className="grid min-h-dvh place-items-center p-4">{children}</div>;
}

function Splash() {
  return (
    <Centered>
      <p className="text-sm text-slate-500">Loading…</p>
    </Centered>
  );
}

export function useSignOut() {
  const qc = useQueryClient();
  return async () => {
    tokens.clear();
    qc.clear();
    await authClient.signOut();
  };
}

async function signIn(email: string, password: string): Promise<string | null> {
  try {
    const { error } = await authClient.signIn.email({ email, password });
    return error ? (error.message ?? "Sign-in failed") : null;
  } catch (e) {
    return e instanceof Error ? e.message : "Sign-in failed";
  }
}

function LoginPage() {
  return (
    <Centered>
      <Card className="w-full max-w-sm p-6">
        <div className="mb-6 flex items-center gap-2">
          <span className="grid size-8 place-items-center rounded-md bg-red-600 text-sm font-bold text-white">▶</span>
          <div>
            <h1 className="font-semibold">YTGen</h1>
            <p className="text-xs text-slate-500">Sign in to the video dashboard</p>
          </div>
        </div>
        <LoginForm onSubmit={signIn} />
      </Card>
    </Centered>
  );
}

function MeLoader({ children }: { children: ReactNode }) {
  const signOut = useSignOut();
  const me = useQuery({ queryKey: keys.me, queryFn: () => api.get<Me>("/api/me"), retry: 1 });
  if (me.isPending) return <Splash />;
  if (me.error)
    return (
      <Centered>
        <Card className="w-full max-w-sm space-y-4">
          <ErrorText error={me.error} />
          <Button variant="secondary" onClick={signOut}>
            Sign out
          </Button>
        </Card>
      </Centered>
    );
  return <MeContext.Provider value={me.data}>{children}</MeContext.Provider>;
}

export function AuthGate({ children }: { children: ReactNode }) {
  const session = authClient.useSession();
  if (session.isPending) return <Splash />;
  if (!session.data) return <LoginPage />;
  return <MeLoader>{children}</MeLoader>;
}
