function getBackendUrl(): string {
  const configured = import.meta.env.VITE_BACKEND_URL?.trim();
  if (configured) return configured;

  const protocol = window.location.protocol === "https:" ? "https:" : "http:";
  const hostname = window.location.hostname || "localhost";
  return `${protocol}//${hostname}:8000`;
}

export function getWebSocketUrl(): string {
  const override = import.meta.env.VITE_BACKEND_WS_URL?.trim();
  const url = new URL(override || getBackendUrl());

  if (url.protocol === "http:") {
    url.protocol = "ws:";
  } else if (url.protocol === "https:") {
    url.protocol = "wss:";
  } else if (url.protocol !== "ws:" && url.protocol !== "wss:") {
    throw new Error("Backend URL must use http, https, ws, or wss.");
  }

  url.pathname = "/ws";
  url.search = "";
  url.hash = "";
  return url.toString();
}

export function getInactivityTimeoutSeconds(): number {
  const configured = Number(import.meta.env.VITE_FLOW_INACTIVITY_TIMEOUT_SECONDS || "300");
  return Number.isFinite(configured) && configured > 0 ? configured : 300;
}

export const apiToken = import.meta.env.VITE_BACKEND_TOKEN?.trim() || "";
