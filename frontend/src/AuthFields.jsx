import { useId, useState } from "react";
import { MIN_PASSWORD } from "./game.js";
import "./AuthModal.css";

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

export function Field({ label, error, inputRef, children, ...input }) {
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

export function PasswordField(props) {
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
export function PasswordMeter({ password }) {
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
