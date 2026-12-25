import { useEffect, useState } from "react";
import { msToNextWord, shareText } from "./game.js";

const pad = (n) => String(n).padStart(2, "0");

function Countdown({ onDone }) {
  const [left, setLeft] = useState(msToNextWord);

  useEffect(() => {
    const timer = setInterval(() => {
      const next = msToNextWord();
      // отсчёт перескочил через полночь — появилось новое слово
      if (next > left) onDone();
      setLeft(next);
    }, 1000);
    return () => clearInterval(timer);
  }, [left, onDone]);

  const s = Math.floor(left / 1000);
  return (
    <div>
      <strong>
        {pad(Math.floor(s / 3600))}:{pad(Math.floor(s / 60) % 60)}:{pad(s % 60)}
      </strong>
      <span>Кийинки сөзгө чейин</span>
    </div>
  );
}

export default function Result({
  game,
  isGuest,
  onNewGame,
  onNewDay,
  onRating,
  onLogin,
  onMessage,
}) {
  const won = game.status === "won";
  const daily = game.mode === "daily";

  const share = async () => {
    try {
      await navigator.clipboard.writeText(shareText(game));
      onMessage("Жыйынтык көчүрүлдү");
    } catch {
      onMessage("Көчүрүү мүмкүн болгон жок");
    }
  };

  return (
    <section className="result">
      <h2>{won ? "Азамат! Сөздү таптыңыз!" : "Бул жолу болбой калды"}</h2>
      {(game.meaning || !won) && (
        <div className="word-card">
          <p>
            <span className="answer">{game.secret_word}</span>
            {game.meaning && <span lang="ru"> — {game.meaning}</span>}
          </p>
          {game.example && <p className="muted">{game.example}</p>}
        </div>
      )}

      <div className="result-facts">
        {game.points != null && (
          <div>
            <strong>+{game.points}</strong>
            <span>Упай</span>
          </div>
        )}
        {daily && game.current_streak > 0 && (
          <div>
            <strong>{game.current_streak}</strong>
            <span>Күн катары менен</span>
          </div>
        )}
        {daily && <Countdown onDone={onNewDay} />}
      </div>
      {!daily && won && game.points === 0 && (
        <p className="muted">Чексиз режимде күнүнө алгачкы 3 оюн гана упай берет.</p>
      )}
      {isGuest && (
        <p className="muted">
          {daily
            ? "Аккаунтуңузга кирсеңиз, бул оюн рейтингге кошулат."
            : "Упай топтоо үчүн аккаунтуңузга кириңиз."}
        </p>
      )}

      <div className="result-actions">
        {!daily && (
          <button className="btn primary" onClick={onNewGame}>
            Жаңы оюн
          </button>
        )}
        {isGuest && (
          <button className="btn" onClick={onLogin}>
            Кирүү
          </button>
        )}
        <button className="btn" onClick={share}>
          Бөлүшүү
        </button>
        <button className="btn" onClick={onRating}>
          Рейтинг
        </button>
      </div>
    </section>
  );
}
