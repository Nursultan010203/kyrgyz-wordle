import { useEffect, useState } from "react";
import { api } from "./api.js";
import Modal from "./Modal.jsx";
import "./LeaderboardModal.css";

// 95 → "1:35", 3700 → "1:01:40"
const formatDuration = (s) => {
  const pad = (n) => String(n).padStart(2, "0");
  const hours = Math.floor(s / 3600);
  const mins = Math.floor(s / 60) % 60;
  return `${hours ? `${hours}:${pad(mins)}` : mins}:${pad(s % 60)}`;
};

const wins = { label: "Жеңиш", value: (x) => x.won };
const played = { label: "Оюн", value: (x) => x.played };
const score = { label: "Упай", value: (x) => x.score };

// Последняя колонка — та, по которой отсортирована вкладка
const TABS = [
  {
    key: "daily",
    label: "Бүгүн",
    hint: "Бүгүнкү сөздү тапкандар. Аракет тең болсо, тезирээк тапкан жогору турат.",
    columns: [
      { label: "Упай", value: (x) => x.score },
      { label: "Убакыт", value: (x) => formatDuration(x.duration_seconds) },
      { label: "Аракет", value: (x) => `${x.attempts}/6` },
    ],
  },
  {
    key: "week",
    label: "Апта",
    hint: "Дүйшөмбүдөн берки упайлар.",
    columns: [
      { label: "Жалпы", value: (x) => x.score },
      { label: "Апта", value: (x) => x.week_score },
    ],
  },
  { key: "score", label: "Жалпы", hint: "Бардык убакыттагы упайлар.", columns: [wins, score] },
  { key: "wins", label: "Жеңиштер", hint: "Эң көп жеңиш.", columns: [played, wins] },
  {
    key: "win_rate",
    label: "Жеңиш %",
    hint: (d) => `Кеминде ${d.min_games} оюн ойногондор.`,
    columns: [played, { label: "Жеңиш %", value: (x) => `${x.win_rate}%` }],
  },
  {
    key: "max_streak",
    label: "Серия",
    hint: "Күндүн сөзүн катары менен тапкан күндөр.",
    columns: [
      { label: "Азыр", value: (x) => x.current_streak },
      { label: "Мыкты", value: (x) => x.max_streak },
    ],
  },
  {
    key: "avg_attempts",
    label: "Аракет",
    hint: (d) => `Орточо аракет, жеңилүү 7 деп эсептелет. Кеминде ${d.min_games} оюн.`,
    columns: [played, { label: "Орточо", value: (x) => x.avg_attempts.toFixed(2) }],
  },
];

const MEDALS = { 1: "🥇", 2: "🥈", 3: "🥉" };

function Row({ item, columns, isMe }) {
  return (
    <tr className={isMe ? "is-me" : undefined}>
      <td className="lb-rank">
        {MEDALS[item.rank] ? (
          <span role="img" aria-label={`${item.rank}-орун`}>{MEDALS[item.rank]}</span>
        ) : (
          item.rank
        )}
      </td>
      <td className="lb-name">
        {item.username}
        {isMe && <span className="lb-you">Сиз</span>}
      </td>
      {columns.map((c) => (
        <td className="lb-num" key={c.label}>{c.value(item)}</td>
      ))}
    </tr>
  );
}

export default function LeaderboardModal({ onClose, onExpired, token, username }) {
  const [tabKey, setTabKey] = useState("daily");
  const [reload, setReload] = useState(0);
  const [state, setState] = useState({}); // { key, data, error }

  useEffect(() => {
    const abort = new AbortController();
    const path =
      tabKey === "daily" ? "/leaderboard/daily" : `/leaderboard?sort_by=${tabKey}`;
    api(path, { token, signal: abort.signal })
      .then((data) => setState({ key: tabKey, data }))
      .catch((err) => {
        if (abort.signal.aborted) return;
        if (err.status === 401) onExpired();
        else setState({ key: tabKey, error: err.message });
      });
    return () => abort.abort();
  }, [tabKey, token, reload, onExpired]);

  const tab = TABS.find((t) => t.key === tabKey);
  const { data, error } = state.key === tabKey ? state : {};
  const items = data?.leaderboard ?? [];
  const meBelow = data?.me && !items.some((x) => x.username === data.me.username);

  return (
    <Modal title="Рейтинг" onClose={onClose} wide>
      <div className="lb-tabs">
        {TABS.map((t) => (
          <button
            key={t.key}
            className="lb-tab"
            aria-pressed={t.key === tabKey}
            onClick={() => setTabKey(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="lb-content">
        {data && (
          <p className="muted">
            {typeof tab.hint === "function" ? tab.hint(data) : tab.hint}
          </p>
        )}
        {!data && !error && <div className="modal-state">Жүктөлүүдө…</div>}
        {error && (
          <div className="modal-state" role="alert">
            <p>{error}</p>
            <button
              className="btn"
              onClick={() => {
                setState({});
                setReload((n) => n + 1);
              }}
            >
              Кайра жүктөө
            </button>
          </div>
        )}
        {data && items.length === 0 && (
          <div className="modal-state">
            {tabKey === "daily"
              ? "Бүгүнкү сөздү азырынча эч ким тапкан жок. Биринчи болуңуз!"
              : "Бул жерде азырынча эч ким жок."}
          </div>
        )}
        {items.length > 0 && (
          <table className="lb-table">
            <thead>
              <tr>
                <th aria-label="Орун">#</th>
                <th>Оюнчу</th>
                {tab.columns.map((c) => (
                  <th className="lb-num" key={c.label}>{c.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((x) => (
                <Row key={x.username} item={x} columns={tab.columns} isMe={x.username === username} />
              ))}
              {meBelow && (
                <>
                  <tr className="lb-gap" aria-hidden="true">
                    <td colSpan={2 + tab.columns.length}>…</td>
                  </tr>
                  <Row item={data.me} columns={tab.columns} isMe />
                </>
              )}
            </tbody>
          </table>
        )}
        {!username && data && (
          <p className="muted lb-guest">Рейтингге кирүү үчүн аккаунтуңузга кириңиз.</p>
        )}
      </div>
    </Modal>
  );
}
