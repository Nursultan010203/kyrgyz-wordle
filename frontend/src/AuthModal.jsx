import { useEffect, useRef, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import { Field, PasswordField, PasswordMeter } from "./AuthFields.jsx";
import SocialButtons from "./SocialButtons.jsx";
import { MIN_PASSWORD } from "./game.js";
import "./AuthModal.css";

const SUCCESS_MS = 1500; // плитки успевают позеленеть до закрытия окна

// Все слова из 5 букв, поэтому заголовок — настоящий ряд Wordle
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
  forgot: {
    word: "АЧКЫЧ",
    colors: ["absent", "present", "correct", "absent", "present"],
    tagline: "Жаңы ачкычты email аркылуу жөнөтөбүз.",
    submit: "Кат жөнөтүү",
    title: "Сырсөздү калыбына келтирүү",
  },
  reset: {
    word: "АЧКЫЧ",
    colors: ["correct", "correct", "correct", "present", "absent"],
    tagline: "Жаңы сырсөз ойлоп табыңыз.",
    submit: "Сырсөздү сактоо",
    title: "Жаңы сырсөз",
  },
  // Новый игрок после Google или Apple
  pick: {
    word: "САЛАМ",
    colors: ["correct", "present", "absent", "present", "correct"],
    tagline: "Рейтингде сизди кантип атайбыз?",
    submit: "Оюнду баштоо",
    title: "Атыңызды тандаңыз",
  },
};

const hasPassword2 = (view) => view === "register" || view === "reset";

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

function validate(view, { name, password, password2, email }) {
  const badEmail = !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
  if (view === "forgot") return badEmail ? ["email", "Email дарегиңизди жазыңыз."] : null;
  if (view === "login") {
    if (!name) return ["username", "Атыңызды жазыңыз."];
    if (!password) return ["password", "Сырсөзүңүздү жазыңыз."];
    return null;
  }
  if (view !== "reset" && (name.length < 3 || name.length > 50))
    return ["username", "Ат 3 жана 50 белгинин ортосунда болушу керек."];
  if (view === "pick") return null;
  if (view === "register" && email && badEmail) return ["email", "Email туура эмес жазылган."];
  if (password.length < MIN_PASSWORD)
    return ["password", `Сырсөз кеминде ${MIN_PASSWORD} белгиден турушу керек.`];
  if (password !== password2) return ["password2", "Сырсөздөр дал келген жок."];
  return null;
}

export default function AuthModal({ onClose, expired = false, start = "login", notice, resetToken }) {
  const { options, login, register, registerOAuth, forgotPassword, resetPassword } = useAuth();
  const [view, setView] = useState(start);
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [remember, setRemember] = useState(true);
  const [phase, setPhase] = useState("idle"); // idle | busy | error | success
  const [error, setError] = useState({}); // { field, text }; без field — общая ошибка
  const [attempt, setAttempt] = useState(0);
  const dialogRef = useRef(null);
  const usernameRef = useRef(null);
  const emailRef = useRef(null);
  const passwordRef = useRef(null);
  const password2Ref = useRef(null);
  const { word, colors, tagline, submit, title } = VIEWS[view];
  const locked = phase === "busy" || phase === "success";

  useEffect(() => {
    const dialog = dialogRef.current;
    dialog.showModal();
    dialog.querySelector("form input")?.focus(); // иначе фокус достаётся кнопке «Жабуу»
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
    const refs = { username: usernameRef, email: emailRef, password: passwordRef, password2: password2Ref };
    refs[field]?.current.focus();
  };

  const switchView = (next) => {
    if (next === view) return;
    setView(next);
    clearError();
    setPassword("");
    setPassword2("");
    setSent(false);
  };

  const onSubmit = async (e) => {
    e.preventDefault();
    if (locked) return;
    const name = username.trim();
    const problem = validate(view, { name, password, password2, email: email.trim() });
    if (problem) return fail(...problem);

    setError({});
    setPhase("busy");
    try {
      if (view === "login") await login(name, password, remember);
      else if (view === "register") await register(name, password, email.trim());
      else if (view === "pick") await registerOAuth(name);
      else if (view === "reset") await resetPassword(resetToken, password);
      else {
        await forgotPassword(email.trim());
        setPhase("idle");
        setSent(true);
        return;
      }
      setPhase("success");
    } catch (err) {
      fail(err.field ?? null, err.message);
    }
  };

  const errorFor = (field) => (error.field === field ? error.text : undefined);

  return (
    <dialog
      ref={dialogRef}
      className="auth"
      aria-label={title ?? (view === "login" ? "Кирүү" : "Катталуу")}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <div className="auth-scene">
        <WordRow word={word} colors={colors} phase={phase} attempt={attempt} />
        <p role="status">
          {phase === "success"
            ? username.trim()
              ? `Кош келиңиз, ${username.trim()}!`
              : "Даяр! Кош келиңиз!"
            : tagline}
        </p>
      </div>

      <div className="auth-panel">
        <button className="icon-btn auth-close" onClick={onClose} aria-label="Жабуу">
          ✕
        </button>

        <form onSubmit={onSubmit} noValidate>
          {title ? (
            <h2>{title}</h2>
          ) : (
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
          )}

          {expired && phase === "idle" && (
            <p className="auth-note">Сессия бүттү. Кайра кириңиз.</p>
          )}
          {notice && phase === "idle" && !sent && (
            <p className="auth-note is-error" role="alert">{notice}</p>
          )}
          {sent && (
            <p className="auth-note" role="status">
              Эгер бул email аккаунтка байланган болсо, шилтемеси бар кат келет. Спам папкасын да
              караңыз.
            </p>
          )}
          {error.text && !error.field && (
            <p className="auth-note is-error" role="alert">
              {error.text}
            </p>
          )}

          {view !== "forgot" && view !== "reset" && (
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
          )}
          {(view === "forgot" || (view === "register" && options.email)) && (
            <Field
              label={view === "forgot" ? "Аккаунтка байланган email" : "Email (милдеттүү эмес)"}
              type="email"
              inputRef={emailRef}
              value={email}
              onChange={edit(setEmail)}
              error={errorFor("email")}
              readOnly={locked}
              autoComplete="email"
            />
          )}
          {view !== "forgot" && view !== "pick" && (
          <PasswordField
            key={view}
            label={view === "reset" ? "Жаңы сырсөз" : "Сырсөз"}
            inputRef={passwordRef}
            value={password}
            onChange={edit(setPassword)}
            error={errorFor("password")}
            readOnly={locked}
            autoComplete={view === "login" ? "current-password" : "new-password"}
          />
          )}

          {hasPassword2(view) && (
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
          )}
          {view === "login" && (
            <div className="auth-options">
            <label className="auth-remember">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
              />
              Мени эстеп кал
            </label>
              {options.email && (
                <button type="button" className="auth-link" onClick={() => switchView("forgot")}>
                  Сырсөздү унуттуңузбу?
                </button>
              )}
            </div>
          )}

          <button className="auth-submit" type="submit" disabled={locked}>
            {phase === "busy" ? "Күтө туруңуз…" : submit}
          </button>
          {!title && <SocialButtons disabled={locked} onError={(err) => fail(null, err.message)} />}
          {view === "forgot" ? (
            <button type="button" className="auth-guest" disabled={locked} onClick={() => switchView("login")}>
              ← Кирүүгө кайтуу
            </button>
          ) : (
            <button type="button" className="auth-guest" disabled={locked} onClick={onClose}>
              Аккаунтсуз ойноо
            </button>
          )}
        </form>
      </div>
    </dialog>
  );
}
