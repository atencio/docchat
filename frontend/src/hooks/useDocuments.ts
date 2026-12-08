import { useCallback, useEffect, useState } from "react";
import { deleteDocument, listDocuments, uploadDocument } from "../lib/api";
import type { DocumentItem } from "../types";

const POLL_INTERVAL_MS = 2500;

const messageOf = (error: unknown) => (error instanceof Error ? error.message : "Unexpected error");

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setDocuments(await listDocuments());
      setError(null);
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // Light polling that only runs while at least one document is still PROCESSING.
  const hasProcessing = documents.some((d) => d.status === "PROCESSING");
  useEffect(() => {
    if (!hasProcessing) return;
    const id = window.setInterval(() => void refresh(), POLL_INTERVAL_MS);
    return () => window.clearInterval(id);
  }, [hasProcessing, refresh]);

  const upload = useCallback(async (files: File[]) => {
    for (const file of files) {
      try {
        const created = await uploadDocument(file);
        setDocuments((prev) => [created, ...prev]);
        setError(null);
      } catch (e) {
        setError(`${file.name}: ${messageOf(e)}`);
      }
    }
  }, []);

  const remove = useCallback(async (id: string) => {
    try {
      await deleteDocument(id);
      setDocuments((prev) => prev.filter((d) => d.id !== id));
    } catch (e) {
      setError(messageOf(e));
    }
  }, []);

  return { documents, loading, error, upload, remove };
}
