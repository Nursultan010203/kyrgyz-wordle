// Общий fetch: JSON, токен и понятные сообщения об ошибках
export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export async function api(path, { token, body, signal } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(`/api${path}`, {
      method: body ? "POST" : "GET",
      headers,
      body: body && JSON.stringify(body),
      signal,
    });
  } catch (err) {
    if (err.name === "AbortError") throw err;
    throw new ApiError("Серверге туташуу мүмкүн болгон жок.", 0);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = typeof data?.detail === "string" ? data.detail : "";
    throw new ApiError(
      res.status === 401
        ? "Сессия бүттү. Кайра кириңиз."
        : detail || "Ката кетти. Кайра аракет кылыңыз.",
      res.status
    );
  }
  return data;
}
