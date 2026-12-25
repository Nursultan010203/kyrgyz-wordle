import { useEffect, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import { Field, PasswordField } from "./AuthFields.jsx";
import SocialButtons from "./SocialButtons.jsx";

/** Почта для восстановления и привязка Google/Apple */
export default function AccountSection() {
  const { options, account, requestEmail } = useAuth();
  const [data, setData] = useState(null);
  const [editing, setEditing] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null); // { text, error }
  const enabled = options.email || options.google || options.apple;

  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    account()
      .then((d) => !cancelled && setData(d))
      .catch((err) => !cancelled && setNote({ text: err.message, error: true }));
    return () => {
      cancelled = true;
    };
  }, [enabled, account]);

  if (!enabled) return null;

  const onSubmit = async (e) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setNote(null);
    try {
      await requestEmail(email.trim(), data.has_password ? password : undefined);
      setNote({ text: `${email.trim()} дарегине кат жөнөттүк. Андагы шилтемени ачыңыз.` });
      setEditing(false);
      setPassword("");
    } catch (err) {
      setNote({ text: err.message, error: true });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="pf-account">
      <h3>Аккаунт</h3>
      {note && (
        <p className={note.error ? "auth-note is-error" : "auth-note"} role="status">
          {note.text}
        </p>
      )}
      {data && options.email && (
        <>
          <div className="pf-email">
            <span>{data.email || "Email кошулган эмес"}</span>
            {!editing && (
              <button className="btn" onClick={() => setEditing(true)}>
                {data.email ? "Өзгөртүү" : "Кошуу"}
              </button>
            )}
          </div>
          {!data.email && !editing && (
            <p className="muted">Email жок болсо, унутулган сырсөздү калыбына келтирүү мүмкүн эмес.</p>
          )}
          {editing && (
            <form onSubmit={onSubmit}>
              <Field
                label="Email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
              {data.has_password && (
                <PasswordField
                  label="Учурдагы сырсөз"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              )}
              <div className="pf-email-actions">
                <button className="btn primary" type="submit" disabled={busy}>
                  Кат жөнөтүү
                </button>
                <button className="btn" type="button" onClick={() => setEditing(false)}>
                  Жокко чыгаруу
                </button>
              </div>
            </form>
          )}
        </>
      )}
      {data && (
        <SocialButtons
          linked={data.providers}
          onError={(err) => setNote({ text: err.message, error: true })}
        />
      )}
    </section>
  );
}
