
const API_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001"
).replace(/\/$/, "");

export type AuthUser = {
  id: number;
  name: string;
  email: string;
  role: "fan" | "admin";
};

export type AuthResponse = {
  token: string;
  user: AuthUser;
};

const TOKEN_KEY = "krikbuzz_token";
const USER_KEY = "krikbuzz_user";

async function requestAuth(
  endpoint: string,
  payload: Record<string, string>
): Promise<AuthResponse> {
  const response = await fetch(`${API_URL}/api/auth/${endpoint}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    cache: "no-store",
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || "Authentication request failed."
    );
  }

  return data as AuthResponse;
}

export async function login(
  email: string,
  password: string
): Promise<AuthResponse> {
  const result = await requestAuth("login", {
    email,
    password,
  });

  saveAuth(result);
  return result;
}

export async function signup(
  name: string,
  email: string,
  password: string
): Promise<AuthResponse> {
  const result = await requestAuth("signup", {
    name,
    email,
    password,
  });

  saveAuth(result);
  return result;
}

export function saveAuth(auth: AuthResponse): void {
  if (typeof window === "undefined") return;

  localStorage.setItem(TOKEN_KEY, auth.token);
  localStorage.setItem(USER_KEY, JSON.stringify(auth.user));
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;

  return localStorage.getItem(TOKEN_KEY);
}

export function getUser(): AuthUser | null {
  if (typeof window === "undefined") return null;

  const value = localStorage.getItem(USER_KEY);

  if (!value) return null;

  try {
    return JSON.parse(value) as AuthUser;
  } catch {
    return null;
  }
}

export function logout(): void {
  if (typeof window === "undefined") return;

  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function authenticatedFetch(
  endpoint: string,
  options: RequestInit = {}
): Promise<Response> {
  const token = getToken();

  return fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers: {
      ...options.headers,
      ...(token
        ? { Authorization: `Bearer ${token}` }
        : {}),
    },
    cache: "no-store",
  });
}

export { API_URL };
