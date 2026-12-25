import { useState } from "react";
import { useAuth } from "./AuthContext.jsx";

const GoogleLogo = () => (
  <svg viewBox="0 0 48 48" aria-hidden="true">
    <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
    <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
    <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
    <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
  </svg>
);
const AppleLogo = () => (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M17.05 12.54c-.03-2.85 2.33-4.22 2.43-4.29-1.32-1.94-3.38-2.2-4.12-2.23-1.75-.18-3.42 1.03-4.31 1.03-.89 0-2.26-1.01-3.71-.98-1.91.03-3.67 1.11-4.65 2.82-1.98 3.44-.51 8.53 1.42 11.32.94 1.37 2.07 2.9 3.54 2.85 1.42-.06 1.96-.92 3.68-.92 1.72 0 2.2.92 3.71.89 1.53-.03 2.5-1.39 3.44-2.77 1.08-1.59 1.53-3.13 1.55-3.21-.03-.01-2.97-1.14-2.98-4.51zM14.22 4.18c.78-.95 1.31-2.27 1.17-3.58-1.13.05-2.49.75-3.3 1.7-.72.84-1.36 2.18-1.19 3.46 1.26.1 2.54-.64 3.32-1.58z" />
  </svg>
);

const PROVIDERS = [
  ["google", "Google", GoogleLogo],
  ["apple", "Apple", AppleLogo],
];

/** Кнопки есть только у провайдеров, настроенных на сервере */
export default function SocialButtons({ linked, disabled, onError }) {
  const { options, startOAuth } = useAuth();
  const [busy, setBusy] = useState(null);
  const shown = PROVIDERS.filter(([id]) => options[id]);
  if (!shown.length) return null;

  const start = async (id) => {
    setBusy(id);
    try {
      await startOAuth(id); // страница уходит к провайдеру
    } catch (err) {
      setBusy(null);
      onError(err);
    }
  };

  return (
    <div className="social">
      {shown.map(([id, name, Logo]) => {
        const done = linked?.includes(id);
        return (
          <button
            type="button"
            className={`social-btn is-${id}`}
            key={id}
            disabled={disabled || busy !== null || done}
            onClick={() => start(id)}
          >
            <Logo />
            {done ? `${name} байланган` : linked ? `${name} байлоо` : `${name} менен кирүү`}
          </button>
        );
      })}
    </div>
  );
}
