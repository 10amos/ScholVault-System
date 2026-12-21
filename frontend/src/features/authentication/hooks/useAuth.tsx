"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { ApiError, clearCsrfToken } from "@/services/api";
import {
  getCurrentUser,
  login as loginService,
  logout as logoutService,
} from "@/features/authentication/services/auth";
import type { AuthUser } from "@/features/authentication/types/auth";

type AuthContextValue = {
  user: AuthUser | null;
  loading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<AuthUser>;
  logout: () => Promise<void>;
  reload: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setUser(await getCurrentUser());
      setError(null);
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) {
        setUser(null);
        setError(null);
      } else {
        setError(
          caught instanceof Error
            ? caught.message
            : "Unable to restore your session.",
        );
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    await loginService(email, password);
    const currentUser = await getCurrentUser();
    setUser(currentUser);
    setError(null);
    return currentUser;
  }, []);

  const logout = useCallback(async () => {
    await logoutService();
    clearCsrfToken();
    setUser(null);
  }, []);

  useEffect(() => {
    let active = true;

    void getCurrentUser()
      .then((currentUser) => {
        if (active) {
          setUser(currentUser);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (!active) {
          return;
        }
        if (caught instanceof ApiError && caught.status === 401) {
          setUser(null);
          setError(null);
        } else {
          setError(
            caught instanceof Error
              ? caught.message
              : "Unable to restore your session.",
          );
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const handleExpiredSession = () => {
      setUser(null);
      setLoading(false);
    };
    window.addEventListener("scholvault:session-expired", handleExpiredSession);
    return () =>
      window.removeEventListener(
        "scholvault:session-expired",
        handleExpiredSession,
      );
  }, []);

  const value = useMemo(
    () => ({ user, loading, error, login, logout, reload }),
    [user, loading, error, login, logout, reload],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider.");
  }
  return context;
}
