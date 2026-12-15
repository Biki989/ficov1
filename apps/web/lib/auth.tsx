"use client";
/** Auth context: token, user profile, login/logout. Role-based navigation. */
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, post } from "./api";

export type Profile = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  district_id: string | null;
  language: string;
  must_change_password?: boolean;
};

type AuthState = {
  user: Profile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<Profile>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthState>({
  user: null,
  loading: true,
  login: async () => {
    throw new Error("AuthContext missing");
  },
  logout: async () => {},
  refresh: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    if (typeof window === "undefined") return;
    const token = window.localStorage.getItem("fico.token");
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await api<Profile>("/auth/me");
      setUser(me);
      window.localStorage.setItem("fico.user", JSON.stringify(me));
    } catch {
      window.localStorage.removeItem("fico.token");
      window.localStorage.removeItem("fico.refresh");
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const cached = typeof window !== "undefined"
      ? window.localStorage.getItem("fico.user")
      : null;
    if (cached) {
      try {
        setUser(JSON.parse(cached));
      } catch {
        /* ignore */
      }
    }
    refresh();
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const resp = await post<{ access_token: string; refresh_token: string; user: Profile }>(
      "/auth/login",
      { email, password },
    );
    window.localStorage.setItem("fico.token", resp.access_token);
    window.localStorage.setItem("fico.refresh", resp.refresh_token);
    window.localStorage.setItem("fico.user", JSON.stringify(resp.user));
    setUser(resp.user);
    return resp.user;
  }, []);

  const logout = useCallback(async () => {
    const refresh_token = typeof window !== "undefined"
      ? window.localStorage.getItem("fico.refresh")
      : null;
    try {
      if (refresh_token) await post("/auth/logout", { refresh_token });
    } catch {
      /* session may already be gone */
    }
    window.localStorage.removeItem("fico.token");
    window.localStorage.removeItem("fico.refresh");
    window.localStorage.removeItem("fico.user");
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);

/** Workspace resolution for role-based navigation. */
export function workspaceFor(role: string | undefined | null): string {
  switch (role) {
    case "field_surveyor":
    case "verification_officer":
      return "/field";
    case "farmer":
      return "/farm";
    case "public_visitor":
      return "/";
    default:
      return "/command";
  }
}

export const GOVERNMENT_ROLES = new Set([
  "super_admin", "state_admin", "district_officer", "field_surveyor",
  "verification_officer", "statistician", "researcher",
]);
