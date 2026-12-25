import Modal from "./Modal.jsx";
import "./HelpModal.css";

const EXAMPLES = [
  { word: "КИТЕП", at: 0, status: "correct", text: "К тамгасы сөздө бар жана өз ордунда." },
  { word: "БАЛЫК", at: 2, status: "present", text: "Л тамгасы сөздө бар, бирок башка орунда." },
  { word: "ТАМАК", at: 4, status: "absent", text: "К тамгасы сөздө жок." },
];

const POINTS = [100, 80, 60, 40, 25, 15];

const WORD_SOURCES = [
  ["Кыргыз Викисөздүгү", "https://ky.wiktionary.org/"],
  ["English Wiktionary", "https://en.wiktionary.org/"],
  ["Русский Викисловарь", "https://ru.wiktionary.org/"],
  ["Кыргыз Википедиясы", "https://ky.wikipedia.org/"],
];

export default function HelpModal({ onClose }) {
  return (
    <Modal title="Кантип ойнойт?" onClose={onClose}>
      {/* Озвучка и текст внутри кадра. Собирается: npm run video */}
      <video
        className="help-video"
        src="/rules.mp4"
        poster="/rules-poster.jpg"
        width="960"
        height="720"
        controls
        playsInline
        preload="none"
        aria-label="Оюндун эрежелери тууралуу видео. Ошол эле эрежелер төмөндө жазылган."
      />
      {/* Лицензия голоса CC BY-NC 4.0 требует указать автора */}
      <p className="help-credit">
        Үн:{" "}
        <a href="https://huggingface.co/kyrgyz-ai/TTS_small" target="_blank" rel="noreferrer">
          kyrgyz-ai/TTS_small
        </a>
        ,{" "}
        <a href="https://creativecommons.org/licenses/by-nc/4.0/" target="_blank" rel="noreferrer">
          CC BY-NC 4.0
        </a>
      </p>
      <p>5 тамгалуу сөздү 6 аракетте табыңыз. Ар бир аракеттен кийин түстөр жардам берет:</p>

      {EXAMPLES.map(({ word, at, status, text }) => (
        <div className="help-example" key={word}>
          <div className="help-word" aria-hidden="true">
            {[...word].map((ch, i) => (
              <span className={i === at ? `tile ${status}` : "tile"} key={i}>
                {ch}
              </span>
            ))}
          </div>
          <p className="muted">{text}</p>
        </div>
      ))}

      <h3>Упайлар</h3>
      <table className="help-points">
        <tbody>
          <tr>
            <th scope="row">Аракет</th>
            {POINTS.map((_, i) => <td key={i}>{i + 1}</td>)}
          </tr>
          <tr>
            <th scope="row">Упай</th>
            {POINTS.map((p) => <td key={p}><strong>{p}</strong></td>)}
          </tr>
        </tbody>
      </table>
      <ul className="help-list">
        <li>Күндүн сөзү күнүнө бир жолу ойнолот.</li>
        <li>Катары менен тапкан ар бир күн үчүн +5 упай, эң көбү +25.</li>
        <li>Чексиз режимде упай 5 эсе аз жана күнүнө алгачкы 3 оюн гана эсептелет.</li>
        <li>Рейтингге кирүү үчүн аккаунт керек.</li>
      </ul>
      {/* Лицензия CC BY-SA 4.0 требует указать источники, см. data/words/SOURCES.md */}
      <p className="help-credit">
        Сөздүк:{" "}
        {WORD_SOURCES.map(([name, url]) => (
          <span key={url}>
            <a href={url} target="_blank" rel="noreferrer">{name}</a>,{" "}
          </span>
        ))}
        <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">
          CC BY-SA 4.0
        </a>
        . Сөздөр тандалып алынды.
      </p>
    </Modal>
  );
}
