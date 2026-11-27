"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { api, ApiError, UserProfile } from "@/lib/api";
import { tokenStore } from "@/lib/tokenStore";

interface AuthState {
  user: UserProfile | null;
  accessToken: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
}

interface AuthContextValue extends AuthState {
  login: (email: string, password: string, tenantId?: string) => Promise<void>;
  logout: () => Promise<void>;
  switchTenant: (tenantId: string) => Promise<void>;
  hasPermission: (perm: string) => boolean;
  hasAnyPermission: (...perms: string[]) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>({
    user: null,
    accessToken: null,
    isLoading: true,
    isAuthenticated: false,
  });

  /** Restore session from localStorage on mount. */
  useEffect(() => {
    const access = tokenStore.getAccess();
    if (!access) {
      setState((s) => ({ ...s, isLoading: false }));
      return;
    }
    api
      .me(access)
      .then((user) =>
        setState({ user, accessToken: access, isLoading: false, isAuthenticated: true }),
      )
      .catch(() => {
        tokenStore.clear();
        setState({ user: null, accessToken: null, isLoading: false, isAuthenticated: false });
      });
  }, []);

  const login = useCallback(async (email: string, password: string, tenantId?: string) => {
    const tokens = await api.login(email, password, tenantId);
    tokenStore.set(tokens.access_token, tokens.refresh_token, tokens.active_tenant_id);
    const user = await api.me(tokens.access_token);
    setState({ user, accessToken: tokens.access_token, isLoading: false, isAuthenticated: true });
  }, []);

  const logout = useCallback(async () => {
    const token = tokenStore.getAccess();
    if (token) {
      try {
        await api.logout(token);
      } catch {}
    }
    tokenStore.clear();
    setState({ user: null, accessToken: null, isLoading: false, isAuthenticated: false });
  }, []);

  const switchTenant = useCallback(async (tenantId: string) => {
    const token = tokenStore.getAccess();
    if (!token) throw new ApiError(401, "Not authenticated");
    const result = await api.switchContext(token, tenantId);
    const refresh = tokenStore.getRefresh() ?? "";
    tokenStore.set(result.access_token, refresh, result.active_tenant_id);
    const user = await api.me(result.access_token);
    setState((s) => ({ ...s, user, accessToken: result.access_token }));
  }, []);

  const hasPermission = useCallback(
    (perm: string) => Boolean(state.user?.permissions?.includes(perm)),
    [state.user],
  );

  const hasAnyPermission = useCallback(
    (...perms: string[]) => perms.some((p) => Boolean(state.user?.permissions?.includes(p))),
    [state.user],
  );

  return (
    <AuthContext.Provider value={{ ...state, login, logout, switchTenant, hasPermission, hasAnyPermission }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
