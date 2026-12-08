export type DocumentStatus = "PROCESSING" | "READY" | "FAILED";

export interface DocumentItem {
  id: string;
  filename: string;
  size_bytes: number;
  status: DocumentStatus;
  error_message: string | null;
  page_count: number | null;
  chunk_count: number | null;
  created_at: string;
  updated_at: string;
}

export interface Source {
  index: number;
  document_id: string;
  document_name: string;
  page_number: number;
  content: string;
  similarity: number | null;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  status: "streaming" | "done" | "error";
  error?: string;
}
