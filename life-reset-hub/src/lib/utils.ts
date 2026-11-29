export const cn = (...c: Array<string | false | null | undefined>) => c.filter(Boolean).join(" ");

export const uid = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2) + Date.now().toString(36);

/** Chave AAAA-MM-DD no fuso local. */
export function dayKey(d = new Date()): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export const WEEKDAYS = ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"];
export const WEEKDAYS_SHORT = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];

export const fmtMl = (ml: number) => (Math.abs(ml) >= 1000 ? `${(ml / 1000).toFixed(ml % 1000 === 0 ? 0 : 2).replace(".", ",")} L` : `${Math.round(ml)} ml`);
export const fmtInt = (n: number) => Math.round(n).toLocaleString("pt-BR");

export const clamp = (n: number, min: number, max: number) => Math.min(max, Math.max(min, n));

export function greeting(d = new Date()): string {
  const h = d.getHours();
  if (h < 12) return "Bom dia";
  if (h < 18) return "Boa tarde";
  return "Boa noite";
}

/** Últimos N dias (chaves), do mais antigo para o mais recente. */
export function lastDays(n: number, from = new Date()): string[] {
  return Array.from({ length: n }, (_, i) => {
    const d = new Date(from);
    d.setDate(d.getDate() - (n - 1 - i));
    return dayKey(d);
  });
}

/** Início da semana (domingo) da data. */
export function weekKeys(from = new Date()): string[] {
  const start = new Date(from);
  start.setDate(start.getDate() - start.getDay());
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date(start);
    d.setDate(start.getDate() + i);
    return dayKey(d);
  });
}
