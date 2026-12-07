export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000').replace(
  /\/$/,
  '',
);

/** An error response from the API (see the error envelope in docs/API.md). */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fields: Record<string, string[]> = {},
    readonly details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = 'ApiError';
  }

  /** First message for a field, if the API sent one. */
  field(name: string): string | undefined {
    return this.fields[name]?.[0];
  }
}

export interface Tokens {
  access: string;
  refresh: string;
}

type TokenListener = (tokens: Tokens | null) => void;

let tokens: Tokens | null = null;
let onTokensChanged: TokenListener | null = null;
let refreshing: Promise<boolean> | null = null;

export function setTokens(value: Tokens | null) {
  tokens = value;
}

/** Called after a silent refresh (new tokens) or when the session can't be renewed (null). */
export function setTokenListener(listener: TokenListener | null) {
  onTokensChanged = listener;
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
  query?: Record<string, string | undefined>;
  auth?: boolean;
}

function url(path: string, query?: RequestOptions['query']) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== '') params.set(key, value);
  }
  const qs = params.toString();
  return `${API_URL}/api/v1${path}${qs ? `?${qs}` : ''}`;
}

async function send(path: string, options: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';
  if (options.auth !== false && tokens) headers.Authorization = `Bearer ${tokens.access}`;
  try {
    return await fetch(url(path, options.query), {
      method: options.method ?? 'GET',
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, 'network', 'Can’t reach Doorlist. Check your connection.');
  }
}

/** Swap the refresh token for a new pair. Concurrent 401s share one refresh. */
async function refreshTokens(): Promise<boolean> {
  if (!tokens) return false;
  refreshing ??= (async () => {
    const res = await send('/auth/refresh', {
      method: 'POST',
      body: { refresh: tokens?.refresh },
      auth: false,
    }).catch(() => null);
    if (!res || !res.ok) {
      tokens = null;
      onTokensChanged?.(null);
      return false;
    }
    const next = (await res.json()) as Tokens;
    tokens = next;
    onTokensChanged?.(next);
    return true;
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function toError(res: Response): Promise<ApiError> {
  const data = await res.json().catch(() => null);
  const { code, message, fields, ...details } = (data?.error ?? {}) as Record<string, unknown>;
  return new ApiError(
    res.status,
    typeof code === 'string' ? code : 'unknown',
    typeof message === 'string' ? message : `Request failed (${res.status})`,
    (fields as Record<string, string[]>) ?? {},
    details,
  );
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let res = await send(path, options);
  if (res.status === 401 && options.auth !== false && tokens) {
    if (await refreshTokens()) res = await send(path, options);
  }
  if (!res.ok) throw await toError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  get: <T>(path: string, query?: RequestOptions['query']) => request<T>(path, { query }),
  post: <T>(path: string, body?: unknown, auth = true) =>
    request<T>(path, { method: 'POST', body: body ?? {}, auth }),
  patch: <T>(path: string, body: unknown) => request<T>(path, { method: 'PATCH', body }),
  delete: <T = void>(path: string) => request<T>(path, { method: 'DELETE' }),
};
