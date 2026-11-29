import { useState, type ReactNode } from "react";
import { ExternalLink, GraduationCap } from "lucide-react";
import { useProfile } from "@/store/profile";
import { Button, Field, Input, Modal } from "@/components/ui";

export function normalizeUrl(u: string) {
  const t = u.trim();
  if (!t) return "";
  return /^https?:\/\//i.test(t) ? t : `https://${t}`;
}

/**
 * Abre o Logic Academy em uma nova aba. Se o endereço ainda não foi configurado,
 * pede o link uma única vez (fica salvo no perfil/triagem).
 */
export function useLogicAcademy() {
  const url = useProfile((s) => s.profile.study.logicAcademyUrl);
  const update = useProfile((s) => s.update);
  const [asking, setAsking] = useState(false);
  const [draft, setDraft] = useState(url);

  const open = () => {
    if (!url) {
      setDraft("");
      setAsking(true);
      return;
    }
    window.open(normalizeUrl(url), "_blank", "noopener,noreferrer");
  };

  const modal = (
    <Modal
      open={asking}
      onClose={() => setAsking(false)}
      title="Conectar ao Logic Academy"
      footer={
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setAsking(false)}>Cancelar</Button>
          <Button
            disabled={!draft.trim()}
            onClick={() => {
              const clean = normalizeUrl(draft);
              update((p) => ({ ...p, study: { ...p.study, logicAcademyUrl: clean } }));
              setAsking(false);
              window.open(clean, "_blank", "noopener,noreferrer");
            }}
          >
            Salvar e abrir <ExternalLink className="size-4" />
          </Button>
        </div>
      }
    >
      <p className="mb-4 text-sm text-muted">Cole o endereço da sua área de aluno do Logic Academy. Ele fica salvo e o botão passa a abrir o site direto.</p>
      <Field label="Endereço do Logic Academy" hint="Você pode alterar depois em Perfil → Estudos.">
        <Input autoFocus placeholder="https://..." value={draft} onChange={(e) => setDraft(e.target.value)} inputMode="url" />
      </Field>
    </Modal>
  );

  return { url, open, modal };
}

export function LogicAcademyButton({ children, className, variant = "primary", size = "md" }: { children?: ReactNode; className?: string; variant?: "primary" | "soft" | "outline"; size?: "sm" | "md" | "lg" }) {
  const la = useLogicAcademy();
  return (
    <>
      <Button className={className} variant={variant} size={size} onClick={la.open}>
        {children ?? (
          <>
            <GraduationCap className="size-4" /> Abrir Logic Academy <ExternalLink className="size-3.5 opacity-70" />
          </>
        )}
      </Button>
      {la.modal}
    </>
  );
}
