import type { components } from "./schema";
export type Models = components["schemas"];
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try { response = await fetch("/api/v1" + path, init); }
  catch { throw new Error("Cannot reach the local API. Start the backend and retry."); }
  let data;
  try { data = await response.json(); }
  catch { throw new Error(`The local API returned an unreadable response (HTTP ${response.status}). Check that the backend is running and retry.`); }
  if (!response.ok) throw new Error(`${data.message || "Request failed"}${data.request_id ? " (request " + data.request_id + ")" : ""}`);
  return data as T;
}
