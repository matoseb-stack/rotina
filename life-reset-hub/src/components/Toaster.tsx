import { X } from "lucide-react";
import { useToasts } from "@/lib/notify";

export function Toaster() {
  const { toasts, dismiss } = useToasts();
  return (
    <div className="pointer-events-none fixed inset-x-0 top-3 z-[60] flex flex-col items-center gap-2 px-3 md:left-auto md:right-4 md:top-4 md:items-end">
      {toasts.map((t) => (
        <div key={t.id} role="status" className="pop-in pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-2xl border border-line bg-surface p-3 shadow-xl">
          <span className="text-xl leading-none">{t.icon ?? "🔔"}</span>
          <div className="min-w-0 flex-1">
            <div className="text-sm font-semibold">{t.title}</div>
            {t.body && <div className="text-xs text-muted">{t.body}</div>}
          </div>
          <button onClick={() => dismiss(t.id)} className="cursor-pointer text-faint hover:text-ink" aria-label="Fechar aviso"><X className="size-4" /></button>
        </div>
      ))}
    </div>
  );
}
