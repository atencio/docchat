import type { DocumentItem } from "../types";
import { getSessionId } from "./session";

export const API_URL = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export function baseHeaders(): Record<string, string> {
  return { "X-Session-Id": getSessionId() };
}

export async function toApiError(response: Response): Promise<ApiError> {
  try {
    const body = await response.json();
    const error = body?.error;
    return new ApiError(error?.message ?? response.statusText, response.status, error?.code);
  } catch {
    return new ApiError(response.statusText || "Request failed", response.status);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_URL}/api/v1${path}`, {
    ...init,
    headers: { ...baseHeaders(), ...(init.headers as Record<string, string> | undefined) },
  });
  if (!response.ok) throw await toApiError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const listDocuments = () => request<DocumentItem[]>("/documents");

export function uploadDocument(file: File): Promise<DocumentItem> {
  const form = new FormData();
  form.append("file", file);
  return request<DocumentItem>("/documents", { method: "POST", body: form });
}

export const deleteDocument = (id: string) => request<void>(`/documents/${id}`, { method: "DELETE" });
