export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

const base = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
let token = sessionStorage.getItem('post_energo_token') || '';
export const hasToken = () => Boolean(token);
export function setToken(value: string) {
  token = value;
  if (value) sessionStorage.setItem('post_energo_token', value);
  else sessionStorage.removeItem('post_energo_token');
}

export function query(params: Record<string, string | number | undefined | null>): string {
  const entries = Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== '');
  return new URLSearchParams(entries.map(([key, value]) => [key, String(value)])).toString();
}

async function handle(response: Response): Promise<never> {
  let message = `Ошибка сервера (${response.status})`;
  try {
    const body = await response.json();
    message = typeof body.detail === 'string' ? body.detail : Array.isArray(body.detail) ? body.detail.map((e: { msg?: string }) => e.msg).join('; ') : message;
  } catch { /* Server did not send JSON. */ }
  if (response.status === 401) { setToken(''); window.dispatchEvent(new Event('auth-expired')); }
  throw new ApiError(response.status, message);
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, {
      ...options,
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers },
    });
  } catch { throw new ApiError(0, 'Сервер недоступен. Проверьте, что FastAPI запущен на порту 8000.'); }
  if (!response.ok) return handle(response);
  return response.json() as Promise<T>;
}

export async function login(email: string, password: string): Promise<void> {
  const response = await fetch(`${base}/api/auth/login`, {
    method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ username: email, password }),
  });
  if (!response.ok) return handle(response);
  const body = await response.json() as { access_token: string };
  setToken(body.access_token);
}

export async function download(path: string, filename: string): Promise<void> {
  const response = await fetch(`${base}${path}`, { headers: { Authorization: `Bearer ${token}` } });
  if (!response.ok) return handle(response);
  const url = URL.createObjectURL(await response.blob());
  const a = document.createElement('a'); a.href = url; a.download = filename; document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
