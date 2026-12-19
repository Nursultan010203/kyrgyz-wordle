import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

const API = "/api/auth";
const TOKEN_KEY = "kw_token";

const MESSAGES = {
  "Username already exists": "Бул ат бош эмес. Башка ат тандаңыз.",
  "Incorrect username or password": "Ат же сырсөз туура эмес.",
  "Invalid or expired token": "Сессия бүттү. Кайра кириңиз.",
  "User not found": "Колдонуучу табылган жок.",
};

function extractMessage(status, data) {
  const detail = data && data.detail;
  if (typeof detail === "string") return MESSAGES[detail] || detail;
  if (Array.isArray(detail) && detail.length) {
    const loc = detail[0].loc || [];
    const field = loc[loc.length - 1];
    if (field === "username")
      return "Колдонуучунун аты 3 жана 50 белгинин ортосунда болушу керек.";
    if (field === "password")
      return "Сырсөз 8 жана 128 белгинин ортосунда болушу керек.";
  }
  return `Ката кетти (${status}). Кайра аракет кылыңыз.`;
}

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(API + path, options);
  } catch {
    throw new Error("Серверге туташуу мүмкүн болгон жок.");
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  if (!res.ok) {
    const err = new Error(extractMessage(res.status, data));
    err.status = res.status;
    throw err;
  }
  return data;
}

const readToken = () =>
  localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);

function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
}

function saveToken(token, remember) {
  clearToken();
  (remember ? localStorage : sessionStorage).setItem(TOKEN_KEY, token);
}

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(null);
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false); // сессия проверена

  // Восстановить сессию при загрузке
  useEffect(() => {
    let cancelled = false;
    async function restore() {
      const saved = readToken();
      if (!saved) {
        setReady(true);
        return;
      }
      try {
        const me = await request("/me", {
          headers: { Authorization: `Bearer ${saved}` },
        });
        if (!cancelled) {
          setToken(saved);
          setUser(me);
        }
      } catch (err) {
        if (err.status === 401) clearToken();
      } finally {
        if (!cancelled) setReady(true);
      }
    }
    restore();
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (username, password, remember = true) => {
    // /login принимает OAuth2PasswordRequestForm → form-urlencoded
    const { access_token } = await request("/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ username, password }),
    });
    const me = await request("/me", {
      headers: { Authorization: `Bearer ${access_token}` },
    });
    saveToken(access_token, remember);
    setToken(access_token);
    setUser(me);
  }, []);

  const register = useCallback(
    async (username, password) => {
      await request("/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      await login(username, password, true);
    },
    [login]
  );

  const logout = useCallback(() => {
    clearToken();
    setToken(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, token, ready, login, register, logout }),
    [user, token, ready, login, register, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
