import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import type { DocumentStatus } from "../types";

const CONFIG = {
  PROCESSING: { label: "Procesando", icon: Loader2, className: "bg-amber-50 text-amber-700", spin: true },
  READY: { label: "Listo", icon: CheckCircle2, className: "bg-emerald-50 text-emerald-700", spin: false },
  FAILED: { label: "Falló", icon: AlertCircle, className: "bg-rose-50 text-rose-700", spin: false },
} as const;

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const { label, icon: Icon, className, spin } = CONFIG[status];
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${className}`}>
      <Icon className={`h-3 w-3 ${spin ? "animate-spin" : ""}`} aria-hidden />
      {label}
    </span>
  );
}
