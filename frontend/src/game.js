export const ROWS = 6;
export const COLS = 5;

export const KEY_ROWS = [
  ["Й", "Ц", "У", "К", "Е", "Н", "Г", "Ш", "Щ", "З", "Х", "Ң"],
  ["Ф", "Ы", "В", "А", "П", "Р", "О", "Л", "Д", "Ж", "Э", "Ө"],
  ["ENTER", "Я", "Ч", "С", "М", "И", "Т", "Ь", "Б", "Ю", "Ү", "⌫"],
];
export const LETTERS = new Set(KEY_ROWS.flat().filter((k) => k.length === 1 && k !== "⌫"));

// Физические клавиши ЙЦУКЕН: печатать можно и с английской раскладкой
const CODE_TO_LETTER = {};
[
  ["KeyQ KeyW KeyE KeyR KeyT KeyY KeyU KeyI KeyO KeyP BracketLeft", "ЙЦУКЕНГШЩЗХ"],
  ["KeyA KeyS KeyD KeyF KeyG KeyH KeyJ KeyK KeyL Semicolon Quote", "ФЫВАПРОЛДЖЭ"],
  ["KeyZ KeyX KeyC KeyV KeyB KeyN KeyM Comma Period", "ЯЧСМИТЬБЮ"],
].forEach(([codes, letters]) =>
  codes.split(" ").forEach((code, i) => {
    CODE_TO_LETTER[code] = letters[i];
  })
);

/** Событие клавиатуры → "ENTER" | "⌫" | буква | null */
export function keyFromEvent(e) {
  if (e.key === "Enter") return "ENTER";
  if (e.key === "Backspace") return "⌫";
  const letter = e.key.length === 1 ? e.key.toUpperCase() : "";
  // Ң, Ө, Ү на кыргызской раскладке Windows — это AltGr (Ctrl+Alt)
  if (LETTERS.has(letter) && (!e.ctrlKey || e.altKey) && !e.metaKey) return letter;
  if (e.ctrlKey || e.metaKey || e.altKey) return null;
  return /^[\x20-\x7e]$/.test(e.key) ? CODE_TO_LETTER[e.code] || null : null;
}

const BISHKEK_OFFSET = 6 * 60 * 60 * 1000; // UTC+6, без летнего времени
const DAY = 24 * 60 * 60 * 1000;

/** Сегодняшняя дата в Бишкеке — по ней сервер меняет слово дня */
export const bishkekDate = () =>
  new Date(Date.now() + BISHKEK_OFFSET).toISOString().slice(0, 10);

export const msToNextWord = () => DAY - ((Date.now() + BISHKEK_OFFSET) % DAY);

const RANK = { absent: 1, present: 2, correct: 3 };

export function buildKeyStates(guesses) {
  const states = {};
  for (const { word, result } of guesses) {
    [...word].forEach((ch, i) => {
      if (!states[ch] || RANK[result[i]] > RANK[states[ch]]) states[ch] = result[i];
    });
  }
  return states;
}

const EMOJI = { correct: "🟩", present: "🟨", absent: "⬛" };

export function shareText(game) {
  const tries = game.status === "won" ? game.guesses.length : "X";
  const title = game.mode === "daily" ? game.daily_date : "чексиз режим";
  const grid = game.guesses.map((g) => g.result.map((r) => EMOJI[r]).join(""));
  return [`Кыргыз Wordle · ${title} · ${tries}/${ROWS}`, "", ...grid].join("\n");
}

export const MIN_PASSWORD = 8;
