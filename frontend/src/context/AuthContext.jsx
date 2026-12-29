import { createContext, useContext, useState, useCallback, useEffect } from "react";
import { logout as apiLogout, SESSION_ENDED } from "../services/api";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try { const s = sessionStorage.getItem("aar_user"); return s ? JSON.parse(s) : null; }
    catch { return null; }
  });

  const [sessionEnded, setSessionEnded] = useState(false);

  // The server no longer accepts this session: it expired, or the account was
  // deleted or got a new password.
  useEffect(() => {
    const onEnded = () => {
      setUser(null);
      setSessionEnded(true);
      try { sessionStorage.removeItem("aar_user"); } catch {}
    };
    window.addEventListener(SESSION_ENDED, onEnded);
    return () => window.removeEventListener(SESSION_ENDED, onEnded);
  }, []);

  const doLogin = useCallback((data) => {
    setSessionEnded(false);
    setUser(data);
    try { sessionStorage.setItem("aar_user", JSON.stringify(data)); } catch {}
  }, []);

  const refreshUser = useCallback((updates) => {
    setUser((prev) => {
      const merged = { ...(prev || {}), ...(updates || {}) };
      try { sessionStorage.setItem("aar_user", JSON.stringify(merged)); } catch {}
      return merged;
    });
  }, []);

  const doLogout = useCallback(async () => {
    await apiLogout();
    setUser(null);
    setSessionEnded(false);
    try { sessionStorage.removeItem("aar_user"); } catch {}
  }, []);

  const hasRole = useCallback((roles) => {
    if (!user) return false;
    return Array.isArray(roles) ? roles.includes(user.role) : user.role === roles;
  }, [user]);

  return (
    <Ctx.Provider value={{
      user, sessionEnded, login: doLogin, logout: doLogout, hasRole, refreshUser,
      isAdmin: user?.role === "admin",
      isSecurity: user?.role === "security",
    }}>
      {children}
    </Ctx.Provider>
  );
}

export function useAuth() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useAuth must be inside AuthProvider");
  return c;
}
