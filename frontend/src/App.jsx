import { useCallback, useEffect, useState } from "react";
import "./App.css";

const ROWS = 6;
const COLS = 5;
const KEY_ROWS = [
  ["Й", "Ц", "У", "К", "Е", "Н", "Г", "Ш", "Щ", "З", "Х", "Ң"],
  ["Ф", "Ы", "В", "А", "П", "Р", "О", "Л", "Д", "Ж", "Э", "Ө"],
  ["ENTER", "Я", "Ч", "С", "М", "И", "Т", "Ь", "Б", "Ю", "Ү", "⌫"],
];
const ALLOWED_LETTERS = new Set(KEY_ROWS.flat().filter((k) => k.length === 1));
const STATUS_RANK = { absent: 1, present: 2, correct: 3 };

function getStorageKey(mode) {
  const today = new Date().toISOString().slice(0, 10);
  return mode === "daily" ? `kw_daily_${today}` : "kw_random_game_id";
}

function buildKeyStates(guesses) {
  const next = {};
  for (const g of guesses) {
    for (let i = 0; i < g.word.length; i++) {
      const ch = g.word[i];
      const st = g.result[i];
      if (!next[ch] || STATUS_RANK[st] > STATUS_RANK[next[ch]]) {
        next[ch] = st;
      }
    }
  }
  return next;
}

export default function App() {
  const [mode, setMode] = useState(() => localStorage.getItem("kw_mode") || "daily");
  const [gameId, setGameId] = useState(null);
  const [status, setStatus] = useState("in_progress");
  const [history, setHistory] = useState([]);
  const [current, setCurrent] = useState("");
  const [message, setMessage] = useState("");

  const keyStates = buildKeyStates(history);

  const startNewGame = useCallback(async (targetMode) => {
    const res = await fetch("/api/game/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: targetMode }),
    });
    const data = await res.json();
    if (!res.ok) {
      setMessage(data.detail || "Ката кетти");
      return;
    }
    setGameId(data.game_id);
    setStatus(data.status);
    setHistory([]);
    setCurrent("");
    setMessage("");
    localStorage.setItem(getStorageKey(targetMode), data.game_id);
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function loadOrStart() {
      const savedId = localStorage.getItem(getStorageKey(mode));
      if (savedId) {
        const res = await fetch(`/api/game/${savedId}`);
        if (res.ok && !cancelled) {
          const data = await res.json();
          setGameId(data.game_id);
          setStatus(data.status);
          setHistory(data.guesses || []);
          setCurrent("");
          if (data.status === "won") setMessage("Азамат! Сөздү таптыңыз!");
          else if (data.status === "lost") setMessage(`Оюн бүттү. Сөз: ${data.secret_word}`);
          else setMessage("");
          return;
        }
      }
      if (!cancelled) {
        await startNewGame(mode);
      }
    }
    loadOrStart();
    return () => {
      cancelled = true;
    };
  }, [mode, startNewGame]);

  const submitCurrentWord = useCallback(async () => {
    if (!gameId || current.length !== COLS) {
      setMessage("5 тамга жазыңыз");
      return;
    }
    const res = await fetch("/api/game/guess", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ game_id: gameId, word: current }),
    });
    const data = await res.json();
    if (!res.ok) {
      setMessage(data.detail || "Туура эмес сөз");
      return;
    }
    setHistory((prev) => [...prev, { word: data.word, result: data.result }]);
    setCurrent("");
    setStatus(data.status);
    if (data.status === "won") setMessage("Азамат! Сөздү таптыңыз!");
    else if (data.status === "lost") setMessage(`Оюн бүттү. Сөз: ${data.secret_word}`);
    else setMessage("");
  }, [gameId, current]);

  const handleKey = useCallback(
    (rawKey) => {
      if (status !== "in_progress") return;
      const key = rawKey.toUpperCase();
      if (key === "ENTER") {
        submitCurrentWord();
      } else if (key === "⌫" || key === "BACKSPACE") {
        setCurrent((prev) => prev.slice(0, -1));
      } else if (ALLOWED_LETTERS.has(key)) {
        setCurrent((prev) => (prev.length < COLS ? prev + key : prev));
      }
    },
    [status, submitCurrentWord]
  );

  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      handleKey(e.key);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleKey]);

  const switchMode = (nextMode) => {
    localStorage.setItem("kw_mode", nextMode);
    setMode(nextMode);
  };

  return (
    <div className="app">
      <header className="header">
        <h1>КЫРГЫЗ WORDLE</h1>
        <div className="controls">
          <button
            className={mode === "daily" ? "active" : ""}
            onClick={() => switchMode("daily")}
          >
            Күндүн сөзү
          </button>
          <button
            className={mode === "random" ? "active" : ""}
            onClick={() => switchMode("random")}
          >
            Чексиз режим
          </button>
          <button onClick={() => startNewGame(mode)}>Жаңы оюн</button>
        </div>
      </header>

      <div className="message">{message}</div>

      <div className="board">
        {Array.from({ length: ROWS }, (_, r) => {
          const past = history[r];
          return (
            <div className="row" key={r}>
              {Array.from({ length: COLS }, (_, c) => {
                let letter = "";
                let cls = "tile";
                if (past) {
                  letter = past.word[c] || "";
                  cls += ` ${past.result[c]}`;
                } else if (r === history.length && status === "in_progress") {
                  letter = current[c] || "";
                  if (letter) cls += " filled";
                }
                return (
                  <div className={cls} key={c}>
                    {letter}
                  </div>
                );
              })}
            </div>
          );
        })}
      </div>

      <div className="keyboard">
        {KEY_ROWS.map((row, idx) => (
          <div className="kb-row" key={idx}>
            {row.map((key) => {
              const cls = [
                "key",
                key.length > 1 ? "wide" : "",
                keyStates[key] || "",
              ]
                .filter(Boolean)
                .join(" ");
              return (
                <button className={cls} key={key} onClick={() => handleKey(key)}>
                  {key}
                </button>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}