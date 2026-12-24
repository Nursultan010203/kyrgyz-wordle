import { useEffect, useId, useRef, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import "./AuthModal.css";

const MIN_PASSWORD = 8;
const SUCCESS_MS = 1500; // плитки успевают позеленеть до закрытия окна

// Оба слова из 5 букв, поэтому заголовок — настоящий ряд Wordle
const VIEWS = {
  login: {
    word: "КИРҮҮ",
    colors: ["correct", "absent", "present", "absent", "correct"],
    tagline: "Бүгүнкү сөз сизди күтүп турат.",
    submit: "Кирүү",
  },
  register: {
    word: "КОШУЛ",
    colors: ["present", "correct", "absent", "correct", "present"],
    tagline: "Упай топтоп, серияңызды сактап, рейтингге чыгыңыз.",
    submit: "Аккаунт түзүү",
  },
};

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

/** Ряд плиток: цвета слова → серый при ошибке → зелёный при успехе */
function WordRow({ word, colors, phase, attempt }) {
  return (
    <div className={phase === "error" ? "row shake" : "row"} key={`shake-${attempt}`} aria-hidden="true">
      {[...word].map((letter, i) => {
        const color = { error: "absent", success: "correct" }[phase] || colors[i];
        return (
          <span
            className={`tile ${color}${phase === "busy" ? " wave" : ""}`}
            style={{ "--i": i }}
            key={`${word}-${phase === "success"}-${i}`}
          >
            {letter}
          </span>
        );
      })}
    </div>
  );
}

function Field({ label, error, inputRef, children, ...input }) {
  const id = useId();
  return (
    <div className="auth-field">
      <label htmlFor={id}>{label}</label>
      <div className="auth-input">
        <input
          id={id}
          ref={inputRef}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          {...input}
        />
        {children}
      </div>
      {error && (
        <p className="auth-field-error" id={`${id}-error`}>
          {error}
        </p>
      )}
    </div>
  );
}

function PasswordField(props) {
  const [shown, setShown] = useState(false);
  return (
    <Field {...props} type={shown ? "text" : "password"}>
      <button
        type="button"
        className="auth-eye"
        onClick={() => setShown((s) => !s)}
        aria-label={shown ? "Сырсөздү жашыруу" : "Сырсөздү көрсөтүү"}
      >
        {shown ? <EyeOffIcon /> : <EyeIcon />}
      </button>
    </Field>
  );
}

/** Надёжность пароля пятью плитками: жёлтые — коротко, зелёные — подходит */
function PasswordMeter({ password }) {
  const missing = MIN_PASSWORD - password.length;
  const strong = password.length >= 12 && /\d/.test(password) && /\D/.test(password);
  const filled = !password ? 0 : missing > 0 ? Math.ceil((password.length / MIN_PASSWORD) * 3) : strong ? 5 : 4;
  const color = missing > 0 ? "present" : "correct";
  return (
    <div className="auth-meter">
      <div aria-hidden="true">
        {[0, 1, 2, 3, 4].map((i) => (
          <i className={i < filled ? color : ""} key={i} />
        ))}
      </div>
      <span role="status">
        {!password
          ? `Кеминде ${MIN_PASSWORD} белги`
          : missing > 0
            ? `Дагы ${missing} белги`
            : strong
              ? "Күчтүү сырсөз"
              : "Жарайт"}
      </span>
    </div>
  );
}

function validate(view, { name, password, password2 }) {
  if (view === "login") {
    if (!name) return ["username", "Атыңызды жазыңыз."];
    if (!password) return ["password", "Сырсөзүңүздү жазыңыз."];
    return null;
  }
  if (name.length < 3 || name.length > 50)
    return ["username", "Ат 3 жана 50 белгинин ортосунда болушу керек."];
  if (password.length < MIN_PASSWORD)
    return ["password", `Сырсөз кеминде ${MIN_PASSWORD} белгиден турушу керек.`];
  if (password !== password2) return ["password2", "Сырсөздөр дал келген жок."];
  return null;
}

export default function AuthModal({ onClose, expired = false }) {
  const { login, register } = useAuth();
  const [view, setView] = useState("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [remember, setRemember] = useState(true);
  const [phase, setPhase] = useState("idle"); // idle | busy | error | success
  const [error, setError] = useState({}); // { field, text }; без field — общая ошибка
  const [attempt, setAttempt] = useState(0);
  const dialogRef = useRef(null);
  const usernameRef = useRef(null);
  const passwordRef = useRef(null);
  const password2Ref = useRef(null);
  const { word, colors, tagline, submit } = VIEWS[view];
  const locked = phase === "busy" || phase === "success";

  useEffect(() => {
    const dialog = dialogRef.current;
    dialog.showModal();
    usernameRef.current.focus(); // иначе фокус достаётся кнопке «Жабуу»
    return () => dialog.close();
  }, []);

  useEffect(() => {
    if (phase !== "success") return;
    const timer = setTimeout(onClose, SUCCESS_MS);
    return () => clearTimeout(timer);
  }, [phase, onClose]);

  const clearError = () => {
    setError({});
    setPhase("idle");
  };

  const edit = (setter) => (e) => {
    setter(e.target.value);
    if (phase === "error") clearError();
  };

  const fail = (field, text) => {
    setError({ field, text });
    setPhase("error");
    setAttempt((n) => n + 1);
    const refs = { username: usernameRef, password: passwordRef, password2: password2Ref };
    refs[field]?.current.focus();
  };

  const switchView = (next) => {
    if (next === view) return;
    setView(next);
    clearError();
    setPassword("");
    setPassword2("");
  };

  const onSubmit = async (e) => {
    e.preventDefault();
    if (locked) return;
    const name = username.trim();
    const problem = validate(view, { name, password, password2 });
    if (problem) return fail(...problem);

    setError({});
    setPhase("busy");
    try {
      if (view === "login") await login(name, password, remember);
      else await register(name, password);
      setPhase("success");
    } catch (err) {
      fail(err.status === 400 ? "username" : null, err.message);
    }
  };

  const errorFor = (field) => (error.field === field ? error.text : undefined);

  return (
    <dialog
      ref={dialogRef}
      className="auth"
      aria-label={view === "login" ? "Кирүү" : "Катталуу"}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <div className="auth-scene">
        <WordRow word={word} colors={colors} phase={phase} attempt={attempt} />
        <p role="status">
          {phase === "success" ? `Кош келиңиз, ${username.trim()}!` : tagline}
        </p>
      </div>

      <div className="auth-panel">
        <button className="icon-btn auth-close" onClick={onClose} aria-label="Жабуу">
          ✕
        </button>

        <form onSubmit={onSubmit} noValidate>
          <div className="modes">
            <button
              type="button"
              aria-pressed={view === "login"}
              disabled={locked}
              onClick={() => switchView("login")}
            >
              Кирүү
            </button>
            <button
              type="button"
              aria-pressed={view === "register"}
              disabled={locked}
              onClick={() => switchView("register")}
            >
              Катталуу
            </button>
          </div>

          {expired && phase === "idle" && (
            <p className="auth-note">Сессия бүттү. Кайра кириңиз.</p>
          )}
          {error.text && !error.field && (
            <p className="auth-note is-error" role="alert">
              {error.text}
            </p>
          )}

          <Field
            label="Колдонуучунун аты"
            inputRef={usernameRef}
            value={username}
            onChange={edit(setUsername)}
            error={errorFor("username")}
            readOnly={locked}
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
          />
          <PasswordField
            key={view}
            label="Сырсөз"
            inputRef={passwordRef}
            value={password}
            onChange={edit(setPassword)}
            error={errorFor("password")}
            readOnly={locked}
            autoComplete={view === "login" ? "current-password" : "new-password"}
          />

          {view === "register" ? (
            <>
              <PasswordMeter password={password} />
              <PasswordField
                label="Сырсөздү кайталаңыз"
                inputRef={password2Ref}
                value={password2}
                onChange={edit(setPassword2)}
                error={errorFor("password2")}
                readOnly={locked}
                autoComplete="new-password"
              />
            </>
          ) : (
            <label className="auth-remember">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
              />
              Мени эстеп кал
            </label>
          )}

          <button className="auth-submit" type="submit" disabled={locked}>
            {phase === "busy" ? "Күтө туруңуз…" : submit}
          </button>
          <button type="button" className="auth-guest" disabled={locked} onClick={onClose}>
            Аккаунтсуз ойноо
          </button>
        </form>
      </div>
    </dialog>
  );
}
