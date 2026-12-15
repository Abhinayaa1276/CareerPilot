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

  const login = useCallback(async ({ email, password, requiredRole }) => {
    const data = await authApi.login({ email, password });
    const token = data?.access_token;
    if (!token) {
      throw new Error("Authentication token was not returned.");
    }

    const currentUser = data.user || (await authApi.me(token));
    if (requiredRole && currentUser?.role !== requiredRole) {
      try {
        await authApi.logout(token);
      } catch {
        // Ignore cleanup errors if token revocation fails
      }
      setStoredToken(null);
      setUser(null);
      throw new Error(
        requiredRole === "admin"
          ? "This account does not have administrator privileges."
          : "Please sign in with a student account or switch to Admin Login."
      );
    }

    setStoredToken(token);
    setUser(currentUser);
    return currentUser;
  }, []);

  const registerStudent = useCallback(async ({ full_name, email, password }) => {
    await authApi.registerStudent({ full_name, email, password });
    const loginData = await authApi.login({ email, password });
    const token = loginData?.access_token;
    const currentUser = loginData?.user || (await authApi.me(token));
    setStoredToken(token);
    setUser(currentUser);
    return currentUser;
  }, []);

  const logout = useCallback(async () => {
    const token = getStoredToken();
    try {
      if (token) {
        await authApi.logout(token);
      }
    } catch {
      // Clear local session even if backend is unreachable or token already expired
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
        login,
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
