import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { authApi, getStoredToken, setStoredToken } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const restoreSession = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const currentUser = await authApi.me(token);
      setUser(currentUser);
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    restoreSession();
  }, [restoreSession]);

  const loginStudent = useCallback(async ({ email, password, remember_me }) => {
    const data = await authApi.loginStudent({ email, password, remember_me: Boolean(remember_me) });
    const token = data?.access_token;
    if (!token) {
      throw new Error("Authentication token was not returned.");
    }
    const currentUser = data.user || (await authApi.me(token));
    setStoredToken(token, Boolean(remember_me));
    setUser(currentUser);
    return currentUser;
  }, []);

  const loginAdmin = useCallback(async ({ email, password }) => {
    const data = await authApi.loginAdmin({ email, password });
    const token = data?.access_token;
    if (!token) {
      throw new Error("Authentication token was not returned.");
    }
    const currentUser = data.user || (await authApi.me(token));
    setStoredToken(token, true);
    setUser(currentUser);
    return currentUser;
  }, []);

  const registerStudent = useCallback(async (payload) => {
    return authApi.registerStudent(payload);
  }, []);

  const logout = useCallback(async () => {
    const token = getStoredToken();
    try {
      if (token) {
        await authApi.logout(token);
      }
    } catch {
      // Clear local session even if backend is unreachable or token expired
    } finally {
      setStoredToken(null);
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isAuthenticated: Boolean(user),
        loginStudent,
        loginAdmin,
        registerStudent,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
