import { useEffect, useState } from "react";
import AccountSection from "./AccountSection.jsx";
import { api } from "./api.js";
import Modal from "./Modal.jsx";
import "./ProfileModal.css";

const ATTEMPT_KEYS = ["1", "2", "3", "4", "5", "6"];

function formatDate(iso) {
  if (!iso) return "";
  const [y, m, d] = iso.split("-");
  return `${d}.${m}.${y}`;
}

export default function ProfileModal({ token, onClose, onExpired }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const abort = new AbortController();
    api("/profile", { token, signal: abort.signal })
      .then(setData)
      .catch((err) => {
        if (abort.signal.aborted) return;
        if (err.status === 401) onExpired();
        else setError(err.message);
      });
    return () => abort.abort();
  }, [token, onExpired]);

  const maxCount = data
    ? Math.max(1, ...ATTEMPT_KEYS.map((k) => data.distribution[k] || 0))
    : 1;

  return (
    <Modal title="Профиль" onClose={onClose}>
        {error && <div className="modal-state" role="alert">{error}</div>}
        {!data && !error && <div className="modal-state">Жүктөлүүдө…</div>}

        {data && (
          <>
            <div className="pf-head">
              <div className="pf-avatar" aria-hidden="true">
                {data.username.charAt(0).toUpperCase()}
              </div>
              <div>
                <strong className="pf-name">{data.username}</strong>
                {data.member_since && (
                  <p className="muted">
                    Катталган күнү: {formatDate(data.member_since)}
                  </p>
                )}
              </div>
            </div>

            <div className="pf-score">
              <div>
                <strong>{data.score}</strong>
                <span>Жалпы упай</span>
              </div>
              <div>
                <strong>{data.week_score}</strong>
                <span>Бул аптада</span>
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
              <p className="muted">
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
                    <span className="pf-points">+{g.points}</span>
                    <span className="pf-date">{formatDate(g.date)}</span>
                  </li>
                ))}
              </ul>
            )}

            <AccountSection />
          </>
        )}
    </Modal>
  );
}
