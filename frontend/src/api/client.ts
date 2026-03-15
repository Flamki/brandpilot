import {
  AuthSessionResponse,
  AuthUser,
  DashboardPayload,
  DeliveryStatusResponse,
  OnboardingConfig,
  Persona,
  RunTriggerResponse,
  RunSummary,
  IntegrationsResponse,
  OAuthStartResponse,
  StrategyPlan,
  SystemStatus,
  TimelineCreateRequest,
  TimelineItem,
  TimelinePatchRequest,
  TimelinePayload,
} from "../types/api";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const API_KEY = import.meta.env.VITE_API_KEY ?? "";
const TOKEN_STORAGE_KEY = "bp_access_token";

let authToken = typeof window !== "undefined" ? window.localStorage.getItem(TOKEN_STORAGE_KEY) ?? "" : "";

function setAuthToken(token: string) {
  authToken = token;
  if (typeof window !== "undefined") {
    if (token) window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

function clearAuthToken() {
  setAuthToken("");
}

function getAuthToken(): string {
  return authToken;
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(API_KEY ? { "X-API-Key": API_KEY } : {}),
      ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    const fallback = `Request failed with status ${response.status}`;
    const cloned = response.clone();
    let detail = "";

    try {
      const data = (await response.json()) as { detail?: unknown; message?: unknown };
      detail =
        (typeof data.detail === "string" && data.detail) ||
        (typeof data.message === "string" && data.message) ||
        "";
    } catch {
      const text = await cloned.text();
      detail = text;
    }

    throw new Error(detail || fallback);
  }

  return (await response.json()) as T;
}

export const api = {
  setAuthToken,
  getAuthToken,
  clearAuthToken,
  register: (email: string, password: string, fullName = "") =>
    fetchJson<AuthSessionResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name: fullName }),
    }),
  login: (email: string, password: string) =>
    fetchJson<AuthSessionResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => fetchJson<{ user: AuthUser }>("/api/auth/me"),
  getGoogleLoginUrl: (frontendRedirect: string, authMode: "login" | "register") =>
    fetchJson<{ authorization_url: string }>(
      `/api/auth/google/start?frontend_redirect=${encodeURIComponent(frontendRedirect)}&auth_mode=${encodeURIComponent(authMode)}`,
    ),
  getSystemStatus: () => fetchJson<SystemStatus>("/api/system/status"),
  getRuns: (limit = 12) => fetchJson<RunSummary[]>(`/api/runs?limit=${limit}`),
  getDeliveryStatus: () => fetchJson<DeliveryStatusResponse>("/api/notifications/delivery-status"),
  getOnboarding: () => fetchJson<OnboardingConfig>("/api/onboarding"),
  saveOnboarding: (payload: OnboardingConfig) =>
    fetchJson<OnboardingConfig>("/api/onboarding", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getDashboard: (persona: Persona) => fetchJson<DashboardPayload>(`/api/dashboard/${persona}`),
  getLatestStrategy: () => fetchJson<StrategyPlan>("/api/strategy/latest"),
  getTimeline: () => fetchJson<TimelinePayload>("/api/timeline"),
  saveTimeline: (payload: TimelinePayload) =>
    fetchJson<TimelinePayload>("/api/timeline", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  createTimelineItem: (payload: TimelineCreateRequest) =>
    fetchJson<TimelineItem>("/api/timeline/item", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateTimelineItem: (itemId: string, payload: TimelinePatchRequest) =>
    fetchJson<TimelineItem>(`/api/timeline/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  getIntegrations: () => fetchJson<IntegrationsResponse>("/api/integrations"),
  startOAuth: (provider: string, frontendRedirect: string) =>
    fetchJson<OAuthStartResponse>(
      `/api/integrations/oauth/${provider}/start?frontend_redirect=${encodeURIComponent(frontendRedirect)}`,
    ),
  disconnectIntegration: (provider: string) =>
    fetchJson<{ provider: string; status: string }>(`/api/integrations/${provider}/disconnect`, {
      method: "POST",
    }),
  runAgents: () =>
    fetchJson<RunTriggerResponse>("/api/run", {
      method: "POST",
    }),
};
