import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, BookOpen, Check, Download, Dumbbell, KeyRound, Monitor, Moon, Palette, RefreshCcw, Server, Sparkles, Sun, Upload, UserRound, Utensils } from "lucide-react";
import type { Profile } from "@/types";
import { useProfile } from "@/store/profile";
import { useSettings, type ThemePref } from "@/store/settings";
import { useTraining } from "@/store/training";
import { useNutrition } from "@/store/nutrition";
import { useStudy } from "@/store/study";
import { useRoutine } from "@/store/routine";
import { useWellbeing } from "@/store/wellbeing";
import { notificationsSupported, notify, requestNotificationPermission } from "@/lib/notify";
import { useToggleTheme } from "@/theme/useTheme";
import { Badge, Button, Card, CardTitle, ChoiceCard, Field, Input, PageHeader, Segmented, Select } from "@/components/ui";
import { StepBody, StepFitness, StepNutrition, StepStudy } from "./onboardingSteps";

type Section = "body" | "study" | "fitness" | "nutrition";
const STORAGE_KEYS = ["lrh-profile", "lrh-training", "lrh-nutrition", "lrh-study", "lrh-routine", "lrh-wellbeing", "lrh-focus", "lrh-settings"];

function TriageEditor() {
  const stored = useProfile((s) => s.profile);
  const save = useProfile((s) => s.save);
  const [draft, setDraftState] = useState<Profile>(stored);
  const [section, setSection] = useState<Section>("body");
  const [saved, setSaved] = useState(false);
  const navigate = useNavigate();
  useEffect(() => setDraftState(stored), [stored]);
  const setDraft = (fn: (p: Profile) => Profile) => { setSaved(false); setDraftState((p) => fn(p)); };
  const dirty = JSON.stringify(draft) !== JSON.stringify(stored);

  return (
    <Card>
      <CardTitle icon={<Sparkles className="size-4" />} title="Triagem e metas" subtitle="Edite seus objetivos a qualquer momento — as metas são recalculadas na hora." action={
        <Button size="sm" variant="ghost" onClick={() => navigate("/triagem")}><RefreshCcw className="size-4" /> Refazer passo a passo</Button>
      } />
      <Segmented
        className="mb-5"
        value={section}
        onChange={setSection}
        options={[
          { value: "body", label: <><UserRound className="size-4" /> Você</> },
          { value: "study", label: <><BookOpen className="size-4" /> Estudos</> },
          { value: "fitness", label: <><Dumbbell className="size-4" /> Treinos</> },
          { value: "nutrition", label: <><Utensils className="size-4" /> Alimentação</> },
        ]}
      />
      <div key={section} className="page-in">
        {section === "body" && <StepBody draft={draft} setDraft={setDraft} />}
        {section === "study" && <StepStudy draft={draft} setDraft={setDraft} />}
        {section === "fitness" && <StepFitness draft={draft} setDraft={setDraft} />}
        {section === "nutrition" && <StepNutrition draft={draft} setDraft={setDraft} />}
      </div>
      <div className="sticky bottom-20 mt-5 flex justify-end gap-2 md:bottom-4">
        {dirty && <Button variant="outline" onClick={() => setDraftState(stored)}>Descartar</Button>}
        <Button disabled={!dirty} onClick={() => { save(draft); setSaved(true); }}>{saved && !dirty ? <><Check className="size-4" /> Salvo</> : "Salvar alterações"}</Button>
      </div>
    </Card>
  );
}

function Appearance() {
  const { theme, setTheme } = useToggleTheme();
  const opts: Array<{ v: ThemePref; t: string; i: typeof Sun }> = [
    { v: "light", t: "Claro", i: Sun },
    { v: "dark", t: "Escuro", i: Moon },
    { v: "system", t: "Automático", i: Monitor },
  ];
  return (
    <Card>
      <CardTitle icon={<Palette className="size-4" />} title="Aparência" subtitle="A preferência fica salva neste dispositivo." />
      <div className="grid grid-cols-3 gap-2">
        {opts.map((o) => <ChoiceCard key={o.v} selected={theme === o.v} onClick={() => setTheme(o.v)} icon={<o.i className="size-4" />} title={o.t} />)}
      </div>
    </Card>
  );
}

function AISettings() {
  const { anthropicKey, apiBase, usdaKey, set } = useSettings();
  const [health, setHealth] = useState<null | { ok: boolean; ai?: boolean; usda?: boolean; error?: string }>(null);
  const test = async () => {
    setHealth(null);
    try {
      const r = await fetch(`${apiBase}/api/health`);
      if (!r.headers.get("content-type")?.includes("json")) throw new Error("Nenhuma API neste endereço.");
      setHealth(await r.json());
    } catch (e) {
      setHealth({ ok: false, error: (e as Error).message });
    }
  };
  return (
    <Card>
      <CardTitle icon={<Server className="size-4" />} title="Inteligência Artificial e bases nutricionais" subtitle="Como a análise de fotos e as buscas são feitas" />
      <div className="space-y-4">
        <Field label="URL da API (servidor)" hint="Vazio = mesmo domínio do site (/api). Use a URL da Vercel se o site estiver no GitHub Pages.">
          <div className="flex gap-2">
            <Input value={apiBase} onChange={(e) => set({ apiBase: e.target.value.replace(/\/$/, "") })} placeholder="https://seu-projeto.vercel.app" inputMode="url" />
            <Button variant="outline" onClick={test}>Testar</Button>
          </div>
        </Field>
        {health && (
          <div className="flex flex-wrap gap-1.5">
            {health.ok ? (
              <>
                <Badge tone="success">Servidor online</Badge>
                <Badge tone={health.ai ? "success" : "warning"}>{health.ai ? "IA configurada" : "Sem ANTHROPIC_API_KEY"}</Badge>
                <Badge tone={health.usda ? "success" : "neutral"}>{health.usda ? "USDA com chave" : "USDA com DEMO_KEY"}</Badge>
              </>
            ) : (
              <Badge tone="danger">{health.error ?? "Servidor indisponível"}</Badge>
            )}
          </div>
        )}
        <Field label={<span className="flex items-center gap-1.5"><KeyRound className="size-3.5" /> Chave pessoal da Anthropic (opcional)</span>} hint="Modo 'traga sua chave': a análise é feita direto do navegador e a chave fica salva só neste aparelho. Prefira configurar a chave no servidor.">
          <Input type="password" value={anthropicKey} onChange={(e) => set({ anthropicKey: e.target.value.trim() })} placeholder="sk-ant-..." autoComplete="off" />
        </Field>
        <Field label="Chave USDA FoodData Central (opcional)" hint="Gratuita em fdc.nal.usda.gov. Sem ela, usamos o servidor ou o DEMO_KEY (limite baixo).">
          <Input type="password" value={usdaKey} onChange={(e) => set({ usdaKey: e.target.value.trim() })} placeholder="Chave da USDA" autoComplete="off" />
        </Field>
      </div>
    </Card>
  );
}

function Reminders() {
  const { notify: enabled, waterEveryMin, routineReminders, focusSound, set } = useSettings();
  const [perm, setPerm] = useState(notificationsSupported() ? Notification.permission : "denied");
  return (
    <Card>
      <CardTitle icon={<Bell className="size-4" />} title="Lembretes" subtitle="Avisos de água, tarefas da rotina e fim do foco." />
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-3 rounded-xl bg-surface-2 p-3">
          <div className="text-sm">
            <div className="font-semibold">Notificações do sistema</div>
            <div className="text-xs text-muted">{!notificationsSupported() ? "Este navegador não suporta." : perm === "granted" ? "Permitidas neste aparelho." : perm === "denied" ? "Bloqueadas — libere nas configurações do navegador." : "Ainda não permitidas."}</div>
          </div>
          <Button size="sm" variant={enabled && perm === "granted" ? "soft" : "primary"} disabled={!notificationsSupported() || perm === "denied"} onClick={async () => {
            const ok = await requestNotificationPermission();
            setPerm(notificationsSupported() ? Notification.permission : "denied");
            set({ notify: ok ? !enabled || perm !== "granted" : false });
            if (ok) notify("Lembretes ativados", "Você será avisado enquanto o app estiver aberto.", "🔔");
          }}>{enabled && perm === "granted" ? "Ativadas ✓" : "Ativar"}</Button>
        </div>
        <Field label="Lembrete de água" hint="Só dentro do seu horário acordado e enquanto faltar água para a meta.">
          <Select value={waterEveryMin} onChange={(e) => set({ waterEveryMin: +e.target.value })}>
            <option value={0}>Desligado</option>
            <option value={45}>A cada 45 min</option>
            <option value={60}>A cada 1 hora</option>
            <option value={90}>A cada 1h30</option>
            <option value={120}>A cada 2 horas</option>
          </Select>
        </Field>
        <label className="flex cursor-pointer items-center justify-between gap-3 text-sm"><span>Avisar as tarefas da rotina no horário</span><input type="checkbox" className="size-4 accent-[var(--c-primary)]" checked={routineReminders} onChange={(e) => set({ routineReminders: e.target.checked })} /></label>
        <label className="flex cursor-pointer items-center justify-between gap-3 text-sm"><span>Som ao terminar foco/pausa</span><input type="checkbox" className="size-4 accent-[var(--c-primary)]" checked={focusSound} onChange={(e) => set({ focusSound: e.target.checked })} /></label>
        <p className="text-[11px] text-faint">Os avisos funcionam com o app aberto (em uma aba ou instalado). No celular, adicione à tela inicial para usar como app.</p>
      </div>
    </Card>
  );
}

function DataSettings() {
  const resetProfile = useProfile((s) => s.reset);
  const clearTraining = useTraining((s) => s.clearAll);
  const clearNutrition = useNutrition((s) => s.clearAll);
  const clearStudy = useStudy((s) => s.clearAll);
  const clearRoutine = useRoutine((s) => s.clearAll);
  const clearWellbeing = useWellbeing((s) => s.clearAll);
  const navigate = useNavigate();

  const exportData = () => {
    const data: Record<string, unknown> = {};
    for (const k of STORAGE_KEYS) {
      if (k === "lrh-settings") continue; // não exporta chaves de API
      const v = localStorage.getItem(k);
      if (v) data[k] = JSON.parse(v);
    }
    const blob = new Blob([JSON.stringify({ app: "life-reset-hub", exportedAt: new Date().toISOString(), data }, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `life-reset-hub-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  const importData = (file?: File) => {
    if (!file) return;
    file.text().then((t) => {
      try {
        const parsed = JSON.parse(t) as { data?: Record<string, unknown> };
        for (const [k, v] of Object.entries(parsed.data ?? {})) if (STORAGE_KEYS.includes(k)) localStorage.setItem(k, JSON.stringify(v));
        location.reload();
      } catch {
        alert("Arquivo inválido.");
      }
    });
  };

  return (
    <Card>
      <CardTitle title="Seus dados" subtitle="Tudo fica salvo no seu navegador. Faça backup para levar a outro aparelho." />
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={exportData}><Download className="size-4" /> Exportar backup</Button>
        <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl border border-line bg-surface px-4 text-sm font-medium hover:bg-surface-2">
          <Upload className="size-4" /> Importar backup
          <input type="file" accept="application/json" className="hidden" onChange={(e) => importData(e.target.files?.[0])} />
        </label>
        <Button
          variant="danger"
          onClick={() => {
            if (!confirm("Apagar todos os dados e recomeçar a triagem?")) return;
            clearTraining(); clearNutrition(); clearStudy(); clearRoutine(); clearWellbeing(); resetProfile();
            navigate("/triagem", { replace: true });
          }}
        >
          Apagar tudo
        </Button>
      </div>
    </Card>
  );
}

export function ProfilePage() {
  return (
    <>
      <PageHeader title="Perfil e configurações" subtitle="Triagem, metas, aparência, IA e backup." />
      <div className="grid gap-5 xl:grid-cols-3">
        <div className="xl:col-span-2"><TriageEditor /></div>
        <div className="space-y-5">
          <Appearance />
          <Reminders />
          <AISettings />
          <DataSettings />
        </div>
      </div>
    </>
  );
}
