import { useEffect, useState } from "react";
import "./ProfileModal.css";

const ATTEMPT_KEYS = ["1", "2", "3", "4", "5", "6"];

function formatDate(iso) {
  if (!iso) return "";
  const [y, m, d] = iso.split("-");
  return `${d}.${m}.${y}`;
}

export default function ProfileModal({ token, onClose }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const res = await fetch("/api/profile", {
          headers: { Authorization: `Bearer ${token}` },
        });
        const body = await res.json().catch(() => null);
        if (!res.ok) {
          throw new Error(
            res.status === 401
              ? "Сессия бүттү. Кайра кириңиз."
              : (body && typeof body.detail === "string" && body.detail) ||
                  "Профилди жүктөө мүмкүн болгон жок."
          );
        }
        if (!cancelled) setData(body);
      } catch (err) {
        if (!cancelled)
          setError(err.message || "Серверге туташуу мүмкүн болгон жок.");
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const maxCount = data
    ? Math.max(1, ...ATTEMPT_KEYS.map((k) => data.distribution[k] || 0))
    : 1;

  return (
    <div
      className="pf-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="pf-title"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="pf-card">
        <button className="pf-close" onClick={onClose} aria-label="Жабуу">
          ✕
        </button>

        {error && <div className="pf-error" role="alert">{error}</div>}
        {!data && !error && <p className="pf-muted">Жүктөлүүдө…</p>}

        {data && (
          <>
            <div className="pf-head">
              <div className="pf-avatar" aria-hidden="true">
                {data.username.charAt(0).toUpperCase()}
              </div>
              <div>
                <h2 id="pf-title">{data.username}</h2>
                {data.member_since && (
                  <p className="pf-muted">
                    Катталган күнү: {formatDate(data.member_since)}
                  </p>
                )}
              </div>
            </div>

            <div className="pf-stats">
              <div className="pf-stat">
                <strong>{data.played}</strong>
                <span>Оюн</span>
              </div>
              <div className="pf-stat">
                <strong>{data.win_rate}%</strong>
                <span>Жеңиш</span>
              </div>
              <div className="pf-stat">
                <strong>{data.current_streak}</strong>
                <span>Учурдагы серия</span>
              </div>
              <div className="pf-stat">
                <strong>{data.max_streak}</strong>
                <span>Мыкты серия</span>
              </div>
            </div>

            <h3>Аракеттер боюнча жеңиштер</h3>
            <div className="pf-dist">
              {ATTEMPT_KEYS.map((k) => {
                const count = data.distribution[k] || 0;
                return (
                  <div className="pf-dist-row" key={k}>
                    <span className="pf-dist-label">{k}</span>
                    <div className="pf-dist-track">
                      <div
                        className={"pf-dist-bar" + (count ? " has" : "")}
                        style={{ width: `${Math.max((count / maxCount) * 100, count ? 8 : 0)}%` }}
                      >
                        {count > 0 && count}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            <h3>Акыркы оюндар</h3>
            {data.recent.length === 0 ? (
              <p className="pf-muted">
                Азырынча бүткөн оюн жок. Биринчи оюнду ойноңуз!
              </p>
            ) : (
              <ul className="pf-recent">
                {data.recent.map((g, i) => (
                  <li key={i}>
                    <span className="pf-word">{g.word}</span>
                    <span className={"pf-badge " + g.status}>
                      {g.status === "won" ? `Жеңиш · ${g.attempts}/6` : "Жеңилүү"}
                    </span>
                    <span className="pf-date">{formatDate(g.date)}</span>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>
    </div>
  );
}
