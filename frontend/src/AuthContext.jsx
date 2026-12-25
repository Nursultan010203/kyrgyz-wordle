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
  "Wrong password": "Учурдагы сырсөз туура эмес.",
  "Link expired": "Шилтеме эскирген же колдонулган. Жаңысын сураңыз.",
  "Sign-in expired": "Кирүү убактысы бүттү. Кайра аракет кылыңыз.",
  "Email is not configured": "Кат жөнөтүү азырынча иштебейт.",
  "Provider is not configured": "Бул ыкма азырынча иштебейт.",
};

function extractMessage(status, data) {
  const detail = data && data.detail;
  if (typeof detail === "string") return MESSAGES[detail] || detail;
  if (Array.isArray(detail) && detail.length) {
    const loc = detail[0].loc || [];
    const field = loc[loc.length - 1];
    if (field === "username")
      return "Колдонуучунун аты 3 жана 50 белгинин ортосунда болушу керек.";
    if (field === "email") return "Email туура эмес жазылган.";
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
    if (data?.detail === "Username already exists") err.field = "username";
    throw err;
  }
  return data;
}

const post = (path, body, token) =>
  request(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(body ?? {}),
  });

const OAUTH_NOTICES = {
  cancelled: "Кирүү токтотулду.",
  taken: "Бул Google же Apple аккаунту башка оюнчуга байланган.",
  error: "Кирүү ишке ашкан жок. Кайра аракет кылыңыз.",
};

/** Возврат от Google/Apple и ссылки из писем: /#auth=…, /#reset=…, /#verify=… */
async function readLanding() {
  const [kind, value] = window.location.hash.slice(1).split("=");
  if (!value || !["auth", "reset", "verify"].includes(kind)) return {};
  // Одноразовая ссылка не должна остаться в истории браузера
  window.history.replaceState(null, "", window.location.pathname + window.location.search);
  if (kind === "reset") return { view: "reset", resetToken: value };
  if (kind === "verify") {
    try {
      const { email } = await post("/email/confirm", { token: value });
      return { message: `${email} ырасталды` };
    } catch (err) {
      return { message: err.message };
    }
  }
  if (value === "linked") return { message: "Аккаунт байланды" };
  if (value !== "done") return { notice: OAUTH_NOTICES[value] || OAUTH_NOTICES.error };
  try {
    const data = await post("/oauth/finish");
    return data.needs_username ? { view: "pick" } : { token: data.access_token };
  } catch (err) {
    return { notice: err.message };
  }
}
// Один раз на загрузку страницы: ссылка и cookie одноразовые, а StrictMode
// запускает эффекты дважды
let landingPromise;
const landingOnce = () => (landingPromise ??= readLanding());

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
  const [landing, setLanding] = useState({});
  const [options, setOptions] = useState({}); // что настроено на сервере

  useEffect(() => {
    request("/options").then(setOptions).catch(() => {});
  }, []);

  // Восстановить сессию при загрузке
  useEffect(() => {
    let cancelled = false;
    async function restore() {
      const landed = await landingOnce();
      if (cancelled) return;
      setLanding(landed);
      if (landed.token) saveToken(landed.token, true);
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

  const enter = useCallback(async (access_token, remember = true) => {
    const me = await request("/me", {
      headers: { Authorization: `Bearer ${access_token}` },
    });
    saveToken(access_token, remember);
    setToken(access_token);
    setUser(me);
  }, []);

  const login = useCallback(async (username, password, remember = true) => {
    // /login принимает OAuth2PasswordRequestForm → form-urlencoded
    const { access_token } = await request("/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ username, password }),
    });
    await enter(access_token, remember);
  }, [enter]);

  const register = useCallback(
    async (username, password, email) => {
      await post("/register", { username, password, email: email || null });
      await login(username, password, true);
    },
    [login]
  );

  const logout = useCallback(() => {
    clearToken();
    setToken(null);
    setUser(null);
  }, []);

  const startOAuth = useCallback(
    async (provider) => {
      const { url } = await post(`/oauth/${provider}/start`, {}, token);
      window.location.assign(url);
    },
    [token]
  );
  const registerOAuth = useCallback(
    async (username) => enter((await post("/oauth/register", { username })).access_token),
    [enter]
  );
  const forgotPassword = useCallback((email) => post("/password/forgot", { email }), []);
  const resetPassword = useCallback(
    async (resetToken, password) =>
      enter((await post("/password/reset", { token: resetToken, password })).access_token),
    [enter]
  );
  const account = useCallback(
    () => request("/account", { headers: { Authorization: `Bearer ${token}` } }),
    [token]
  );
  const requestEmail = useCallback(
    (email, password) => post("/email", { email, password }, token),
    [token]
  );

  const value = useMemo(
    () => ({
      user, token, ready, options, landing,
      login, register, logout,
      startOAuth, registerOAuth, forgotPassword, resetPassword, account, requestEmail,
    }),
    [
      user, token, ready, options, landing,
      login, register, logout,
      startOAuth, registerOAuth, forgotPassword, resetPassword, account, requestEmail,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
