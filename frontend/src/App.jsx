import { useCallback, useEffect, useRef, useState } from "react";
import "./App.css";
import { api } from "./api.js";
import { useAuth } from "./AuthContext.jsx";
import AuthModal from "./AuthModal.jsx";
import HelpModal from "./HelpModal.jsx";
import LeaderboardModal from "./LeaderboardModal.jsx";
import ProfileModal from "./ProfileModal.jsx";
import Result from "./Result.jsx";
import {
  COLS,
  KEY_ROWS,
  LETTERS,
  ROWS,
  bishkekDate,
  buildKeyStates,
  keyFromEvent,
} from "./game.js";

const REVEAL_MS = 1200; // 5 клеток × 0.2 с + переворот последней
const STATUS_LABEL = { correct: "өз ордунда", present: "башка орунда", absent: "жок" };

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Партии гостя помнит только браузер, партии игрока — сервер
const guestKey = (mode, day) =>
  mode === "daily" ? `kw_daily_${day}_guest` : "kw_random_game_id_guest";

async function loadGame({ mode, day, token, forceNew }) {
  const key = guestKey(mode, day);
  const savedId = !token && !forceNew && localStorage.getItem(key);
  if (savedId) {
    try {
      return await api(`/game/${savedId}`);
    } catch (err) {
      if (err.status !== 404) throw err;
    }
  }
  // После входа сегодняшняя партия гостя переходит в аккаунт
  const guestId = token && mode === "daily" ? localStorage.getItem(key) : null;
  const data = await api("/game/start", {
    token,
    body: { mode, force_new: forceNew, guest_game_id: guestId },
  });
  if (guestId) localStorage.removeItem(key);
  return data;
}

export default function App() {
  const { user, token, ready, landing, logout } = useAuth();

  const [modal, setModal] = useState(() =>
    localStorage.getItem("kw_help_seen") ? null : "help"
  );
  const [mode, setMode] = useState(() =>
    localStorage.getItem("kw_mode") === "random" ? "random" : "daily"
  );
  const [day, setDay] = useState(bishkekDate);
  const [game, setGame] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [current, setCurrent] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [revealing, setRevealing] = useState(false);
  const [shake, setShake] = useState(false);
  const [confirmGiveUp, setConfirmGiveUp] = useState(false);
  const loadId = useRef(0); // ответы от прошлой партии игнорируются

  const closeModal = useCallback(() => {
    localStorage.setItem("kw_help_seen", "1");
    setModal(null);
  }, []);

  const onExpired = useCallback(() => {
    logout();
    setModal("expired");
  }, [logout]);

  const load = useCallback(
    async (forceNew = false) => {
      const id = ++loadId.current;
      setGame(null);
      setLoadError("");
      setCurrent("");
      setMessage("");
      setBusy(false);
      setRevealing(false);
      setConfirmGiveUp(false);
      try {
        const data = await loadGame({ mode, day, token, forceNew });
        if (id !== loadId.current) return;
        if (!token) localStorage.setItem(guestKey(mode, day), data.game_id);
        setGame(data);
      } catch (err) {
        if (id !== loadId.current) return;
        if (err.status === 401) onExpired();
        else setLoadError(err.message);
      }
    },
    [mode, day, token, onExpired]
  );

  useEffect(() => {
    if (ready) load(); // ждём проверки сессии, чтобы не создать гостевую партию зря
    return () => {
      loadId.current++;
    };
  }, [ready, load]);

  // Возврат от Google/Apple или переход по ссылке из письма
  useEffect(() => {
    if (!ready) return; // load() при запуске очищает сообщение
    if (landing.message) setMessage(landing.message);
    if (landing.view || landing.notice) setModal("landing");
  }, [ready, landing]);

  // Сообщение само исчезает
  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(() => setMessage(""), 3000);
    return () => clearTimeout(timer);
  }, [message]);

  useEffect(() => {
    if (!revealing) return;
    const timer = setTimeout(() => setRevealing(false), reducedMotion() ? 0 : REVEAL_MS);
    return () => clearTimeout(timer);
  }, [revealing]);

  const playing = game?.status === "in_progress" && !busy && !revealing;

  const reject = (text) => {
    setMessage(text);
    setShake(true);
  };

  const submit = async () => {
    if (current.length !== COLS) return reject("5 тамга жазыңыз");
    const id = loadId.current;
    setBusy(true);
    try {
      const data = await api("/game/guess", {
        body: { game_id: game.game_id, word: current },
      });
      if (id !== loadId.current) return;
      const { word, result, ...rest } = data;
      setGame((g) => ({ ...g, ...rest, guesses: [...g.guesses, { word, result }] }));
      setCurrent("");
      setMessage("");
      setRevealing(true);
    } catch (err) {
      if (id === loadId.current) reject(err.message);
    } finally {
      if (id === loadId.current) setBusy(false);
    }
  };

  const handleKey = (key) => {
    if (!playing) return;
    setConfirmGiveUp(false);
    if (key === "ENTER") submit();
    else if (key === "⌫") setCurrent((w) => w.slice(0, -1));
    else if (LETTERS.has(key)) setCurrent((w) => (w.length < COLS ? w + key : w));
  };

  useEffect(() => {
    const onKeyDown = (e) => {
      if (modal) return; // пока открыто окно, клавиши не идут в игру
      const key = keyFromEvent(e);
      // Enter на кнопке нажимает саму кнопку
      if (!key || (key === "ENTER" && e.target.closest?.("button"))) return;
      if (e.repeat && key !== "⌫") return;
      handleKey(key);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  });

  const switchMode = (next) => {
    if (next === mode) return;
    localStorage.setItem("kw_mode", next);
    setMode(next);
  };

  const guesses = game?.guesses ?? [];
  const keyStates = buildKeyStates(revealing ? guesses.slice(0, -1) : guesses);
  const finished = game && game.status !== "in_progress" && !revealing;

  return (
    <div className="app">
      <header className="header">
        <div className="topbar">
          <h1>Кыргыз Wordle</h1>
          <button className="icon-btn" onClick={() => setModal("help")} aria-label="Эрежелер" title="Эрежелер">
            ?
          </button>
          <button className="icon-btn" onClick={() => setModal("rating")} aria-label="Рейтинг" title="Рейтинг">
            🏆
          </button>
          {user ? (
            <>
              <button className="btn user-btn" onClick={() => setModal("profile")} title="Профиль">
                {user.username}
              </button>
              <button className="icon-btn" onClick={logout} aria-label="Чыгуу" title="Чыгуу">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M10 4H5v16h5M15 8l4 4-4 4M19 12H9" />
                </svg>
              </button>
            </>
          ) : (
            <button className="btn primary" onClick={() => setModal("auth")}>
              Кирүү
            </button>
          )}
        </div>
        <div className="modes">
          <button aria-pressed={mode === "daily"} onClick={() => switchMode("daily")}>
            Күндүн сөзү
          </button>
          <button aria-pressed={mode === "random"} onClick={() => switchMode("random")}>
            Чексиз режим
          </button>
        </div>
      </header>

      <div className="message" role="status">
        {message && <span>{message}</span>}
      </div>

      <main className="board" aria-label="Оюн талаасы">
        {Array.from({ length: ROWS }, (_, r) => {
          const past = guesses[r];
          const active = r === guesses.length && game?.status === "in_progress";
          const isRevealing = revealing && r === guesses.length - 1;
          const word = past?.word ?? (active ? current : "");
          return (
            <div
              className={`row${isRevealing ? " reveal" : ""}${active && shake ? " shake" : ""}`}
              key={r}
              onAnimationEnd={(e) => {
                if (e.animationName === "shake") setShake(false);
              }}
            >
              {Array.from({ length: COLS }, (_, c) => {
                const letter = word[c] || "";
                const status = past?.result[c];
                return (
                  <div
                    className={`tile ${status || (letter ? "filled" : "")}`}
                    style={{ "--i": c }}
                    key={c}
                    role="img"
                    aria-label={
                      letter ? letter + (status ? `, ${STATUS_LABEL[status]}` : "") : "бош"
                    }
                  >
                    {letter}
                  </div>
                );
              })}
            </div>
          );
        })}
      </main>

      {loadError && (
        <section className="result" role="alert">
          <p>{loadError}</p>
          <div className="result-actions">
            <button className="btn primary" onClick={() => load()}>
              Кайра аракет кылуу
            </button>
          </div>
        </section>
      )}

      {finished && (
        <Result
          game={game}
          isGuest={!user}
          onNewGame={() => load(true)}
          onNewDay={() => setDay(bishkekDate())}
          onRating={() => setModal("rating")}
          onLogin={() => setModal("auth")}
          onMessage={setMessage}
        />
      )}

      {!finished && !loadError && (
        <div className="keyboard">
          {KEY_ROWS.map((row) => (
            <div className="kb-row" key={row[0]}>
              {row.map((key) => (
                <button
                  className={`key ${key === "ENTER" || key === "⌫" ? "wide" : ""} ${keyStates[key] || ""}`}
                  key={key}
                  // фокус не уходит на кнопку, иначе Enter нажал бы её ещё раз
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => handleKey(key)}
                  aria-label={{ ENTER: "Жөнөтүү", "⌫": "Өчүрүү" }[key]}
                >
                  {key === "ENTER" ? "↵" : key}
                </button>
              ))}
            </div>
          ))}
          {mode === "random" && guesses.length > 0 && (
            <button
              className={confirmGiveUp ? "give-up sure" : "give-up"}
              disabled={!playing}
              onClick={() => (confirmGiveUp ? load(true) : setConfirmGiveUp(true))}
            >
              {confirmGiveUp ? "Жеңилүү болуп эсептелет. Багынасызбы?" : "Багынып, жаңы оюн баштоо"}
            </button>
          )}
        </div>
      )}

      {modal === "help" && <HelpModal onClose={closeModal} />}
      {(modal === "auth" || modal === "expired") && (
        <AuthModal onClose={closeModal} expired={modal === "expired"} />
      )}
      {modal === "landing" && (
        <AuthModal
          onClose={closeModal}
          start={landing.view}
          notice={landing.notice}
          resetToken={landing.resetToken}
        />
      )}
      {modal === "profile" && user && (
        <ProfileModal token={token} onClose={closeModal} onExpired={onExpired} />
      )}
      {modal === "rating" && (
        <LeaderboardModal
          token={token}
          username={user?.username}
          onClose={closeModal}
          onExpired={onExpired}
        />
      )}
    </div>
  );
}
