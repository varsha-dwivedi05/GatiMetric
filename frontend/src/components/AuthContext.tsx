"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  UserPublic,
  fetchHealth,
  fetchMe,
  postLogin,
  postLogout,
  postRegister,
} from "@/lib/api";

type ApiStatus = "checking" | "ready" | "offline";

interface AppContextValue {
  apiState: ApiStatus;
  retryHealth: () => Promise<void>;
  user: UserPublic | null;
  authLoading: boolean;
  authModalOpen: boolean;
  authModalMode: "login" | "register";
  authModalReason: string | null;
  openAuthModal: (mode?: "login" | "register", reason?: string) => void;
  closeAuthModal: () => void;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [apiState, setApiState] = useState<ApiStatus>("checking");
  const [user, setUser] = useState<UserPublic | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState<"login" | "register">("login");
  const [authModalReason, setAuthModalReason] = useState<string | null>(null);

  const retryHealth = useCallback(async () => {
    try {
      const h = await fetchHealth();
      setApiState(h.model_ready ? "ready" : "offline");
    } catch {
      setApiState("offline");
    }
  }, []);

  useEffect(() => {
    void retryHealth();
    const timer = window.setInterval(() => {
      void retryHealth();
    }, 20000);
    const onFocus = () => {
      void retryHealth();
    };
    window.addEventListener("focus", onFocus);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", onFocus);
    };
  }, [retryHealth]);

  useEffect(() => {
    let active = true;
    fetchMe()
      .then((u) => {
        if (active) setUser(u);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setAuthLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const openAuthModal = useCallback((mode: "login" | "register" = "login", reason?: string) => {
    setAuthModalMode(mode);
    setAuthModalReason(reason ?? null);
    setAuthModalOpen(true);
  }, []);

  const closeAuthModal = useCallback(() => {
    setAuthModalOpen(false);
    setAuthModalReason(null);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const u = await postLogin({ email, password });
    setUser(u);
    setAuthModalOpen(false);
    setAuthModalReason(null);
  }, []);

  const register = useCallback(async (name: string, email: string, password: string) => {
    const u = await postRegister({ name, email, password });
    setUser(u);
    setAuthModalOpen(false);
    setAuthModalReason(null);
  }, []);

  const logout = useCallback(async () => {
    await postLogout();
    setUser(null);
  }, []);

  return (
    <AppContext.Provider
      value={{
        apiState,
        retryHealth,
        user,
        authLoading,
        authModalOpen,
        authModalMode,
        authModalReason,
        openAuthModal,
        closeAuthModal,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useApp must be used inside AppProvider");
  }
  return ctx;
}
