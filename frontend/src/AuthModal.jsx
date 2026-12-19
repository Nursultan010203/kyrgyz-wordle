import { useEffect, useRef, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import "./AuthModal.css";

const UserIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <circle cx="12" cy="8" r="4" />
    <path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7" />
  </svg>
);
const EyeIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" />
    <circle cx="12" cy="12" r="3" />
  </svg>
);
const EyeOffIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M3 3l18 18" />
    <path d="M10.6 5.1A10 10 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4M6.6 6.6C3.7 8.4 2 12 2 12s3.6 7 10 7c1.6 0 3-.4 4.3-1" />
    <path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" />
  </svg>
);

function PasswordField({ value, onChange, placeholder, label, autoComplete, invalid }) {
  const [shown, setShown] = useState(false);
  return (
    <div className="auth-field">
      <input
        type={shown ? "text" : "password"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        aria-label={label}
        aria-invalid={invalid || undefined}
        autoComplete={autoComplete}
      />
      <button
        type="button"
        className="auth-icon-btn"
        onClick={() => setShown((s) => !s)}
        aria-label={shown ? "Сырсөздү жашыруу" : "Сырсөздү көрсөтүү"}
      >
        {shown ? <EyeOffIcon /> : <EyeIcon />}
      </button>
    </div>
  );
}

export default function AuthModal({ onClose }) {
  const { login, register } = useAuth();
  const [view, setView] = useState("login"); // "login" | "register"
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState("");
  const [invalid, setInvalid] = useState([]);
  const [busy, setBusy] = useState(false);
  const [shakeKey, setShakeKey] = useState(0);
  const userRef = useRef(null);

  useEffect(() => {
    userRef.current?.focus();
  }, [view]);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const fail = (message, fields = []) => {
    setError(message);
    setInvalid(fields);
    setShakeKey((k) => k + 1);
  };

  const switchView = (next) => {
    setView(next);
    setError("");
    setInvalid([]);
    setPassword("");
    setPassword2("");
  };

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setInvalid([]);
    const name = username.trim();

    if (view === "login") {
      if (!name || !password)
        return fail("Атыңызды жана сырсөзүңүздү жазыңыз.", [!name ? "username" : "password"]);
    } else {
      if (name.length < 3 || name.length > 50)
        return fail("Колдонуучунун аты 3 жана 50 белгинин ортосунда болушу керек.", ["username"]);
      if (password.length < 8)
        return fail("Сырсөз кеминде 8 белгиден турушу керек.", ["password"]);
      if (password !== password2)
        return fail("Сырсөздөр дал келген жок.", ["password", "password2"]);
    }

    setBusy(true);
    try {
      if (view === "login") await login(name, password, remember);
      else await register(name, password);
      onClose();
    } catch (err) {
      fail(err.message, err.status === 400 ? ["username"] : view === "login" ? ["username", "password"] : []);
    } finally {
      setBusy(false);
    }
  };

  const isLogin = view === "login";

  return (
    <div
      className="auth-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="auth-title"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <button className="auth-close" onClick={onClose} aria-label="Жабуу">
        ✕
      </button>

      <div className="auth-card" key={shakeKey} data-shake={shakeKey > 0 ? "" : undefined}>
        <h2 id="auth-title">{isLogin ? "Кирүү" : "Катталуу"}</h2>
        <p className="auth-sub">
          {isLogin
            ? "Кайра кош келиңиз, аккаунтуңузга кириңиз"
            : "Жаңы аккаунт түзүп, оюнду баштаңыз"}
        </p>

        {error && (
          <div className="auth-error" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={onSubmit} noValidate>
          <div className="auth-field">
            <input
              ref={userRef}
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder={isLogin ? "Колдонуучунун аты" : "Колдонуучунун аты (3–50 белги)"}
              aria-label="Колдонуучунун аты"
              aria-invalid={invalid.includes("username") || undefined}
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
            />
            <span className="auth-icon" aria-hidden="true">
              <UserIcon />
            </span>
          </div>

          <PasswordField
            value={password}
            onChange={setPassword}
            placeholder={isLogin ? "Сырсөз" : "Сырсөз (кеминде 8 белги)"}
            label="Сырсөз"
            autoComplete={isLogin ? "current-password" : "new-password"}
            invalid={invalid.includes("password")}
          />

          {!isLogin && (
            <PasswordField
              value={password2}
              onChange={setPassword2}
              placeholder="Сырсөздү кайталаңыз"
              label="Сырсөздү кайталаңыз"
              autoComplete="new-password"
              invalid={invalid.includes("password2")}
            />
          )}

          {isLogin && (
            <label className="auth-remember">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
              />
              Мени эстеп кал
            </label>
          )}

          <button className="auth-btn" type="submit" disabled={busy}>
            {busy ? "Күтө туруңуз…" : isLogin ? "Кирүү" : "Катталуу"}
          </button>
        </form>

        <p className="auth-switch">
          {isLogin ? "Аккаунтуңуз жокпу? " : "Аккаунтуңуз барбы? "}
          <button type="button" onClick={() => switchView(isLogin ? "register" : "login")}>
            {isLogin ? "Катталуу" : "Кирүү"}
          </button>
        </p>
      </div>
    </div>
  );
}
