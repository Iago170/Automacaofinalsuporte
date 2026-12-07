import { Plus } from "lucide-react";
import { Suspense, lazy, useEffect, useId, useMemo, useRef, useState } from "react";
import type { SystemSettings } from "../types/domain";
import { renderEmailPreview } from "../utils/emailPreview";
import { TEMPLATE_VARIABLES } from "../utils/emailTemplateHtml";
import type { RichEmailEditorHandle } from "./RichEmailEditor";
import { SandboxedHtmlPreview } from "./SandboxedHtmlPreview";
import { btnPrimary, focusRing, hintBase, inputBase, labelBase, sectionCard, sectionTitle } from "./ui";

// O editor (Tiptap) é pesado e só aparece aqui: carrega à parte, fora do pacote principal.
const RichEmailEditor = lazy(() => import("./RichEmailEditor").then((m) => ({ default: m.RichEmailEditor })));

interface EmailTemplateEditorProps {
  settings: SystemSettings;
  saving: boolean;
  canEdit: boolean;
  onSave: (patch: Partial<SystemSettings>) => Promise<void>;
}

export function EmailTemplateEditor({ settings, saving, canEdit, onSave }: EmailTemplateEditorProps) {
  const [subject, setSubject] = useState(settings.email_subject_template);
  const [body, setBody] = useState(settings.email_body_template);
  const [supportEmail, setSupportEmail] = useState(settings.support_contact_info.email || "");
  const [supportPhone, setSupportPhone] = useState(settings.support_contact_info.telefone || "");
  const [supportPortal, setSupportPortal] = useState(settings.support_contact_info.portal || "");
  const [supportHelpCenter, setSupportHelpCenter] = useState(settings.support_contact_info.central_ajuda || "");
  const bodyRef = useRef<RichEmailEditorHandle>(null);
  const subjectRef = useRef<HTMLInputElement>(null);
  const lastFocused = useRef<"subject" | "body">("body");
  const fid = useId();

  useEffect(() => {
    setSubject(settings.email_subject_template);
    setBody(settings.email_body_template);
    setSupportEmail(settings.support_contact_info.email || "");
    setSupportPhone(settings.support_contact_info.telefone || "");
    setSupportPortal(settings.support_contact_info.portal || "");
    setSupportHelpCenter(settings.support_contact_info.central_ajuda || "");
  }, [settings]);

  const preview = useMemo(
    () =>
      renderEmailPreview(subject, body, {
        email: supportEmail,
        telefone: supportPhone,
        portal: supportPortal,
        central_ajuda: supportHelpCenter,
      }),
    [subject, body, supportEmail, supportPhone, supportPortal, supportHelpCenter]
  );

  const insertVariable = (key: string) => {
    if (lastFocused.current === "body") {
      bodyRef.current?.insertVariable(key);
      return;
    }
    const target = subjectRef.current;
    if (!target) return;
    const token = `{{${key}}}`;
    const start = target.selectionStart ?? subject.length;
    const end = target.selectionEnd ?? subject.length;
    setSubject(subject.slice(0, start) + token + subject.slice(end));
    requestAnimationFrame(() => {
      target.focus();
      const pos = start + token.length;
      target.setSelectionRange(pos, pos);
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSave({
      email_subject_template: subject,
      email_body_template: body,
      support_contact_info: {
        email: supportEmail,
        telefone: supportPhone,
        portal: supportPortal,
        central_ajuda: supportHelpCenter,
      },
    });
  };

  const textField = (
    key: string,
    label: string,
    value: string,
    onChange: (v: string) => void,
    type: "text" | "email" | "tel" | "url" = "text"
  ) => (
    <div>
      <label htmlFor={`${fid}-${key}`} className={labelBase}>
        {label}
      </label>
      <input
        id={`${fid}-${key}`}
        type={type}
        disabled={!canEdit}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={inputBase}
      />
    </div>
  );

  return (
    <form onSubmit={(e) => void handleSubmit(e)} className={`${sectionCard} space-y-4 text-xs`}>
      <div>
        <h2 className={sectionTitle}>E-mail ao cliente e canais do suporte</h2>
        <p className="text-xs text-slate-600">
          Mensagem enviada a cada cliente tombado. A prévia ao lado mostra o resultado com um cliente de exemplo.
          {!canEdit && " Somente ADMIN ou COORDENADOR pode alterar."}
        </p>
      </div>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-4">
          <div>
            <label htmlFor={`${fid}-subject`} className={labelBase}>
              Assunto
            </label>
            <input
              id={`${fid}-subject`}
              ref={subjectRef}
              type="text"
              maxLength={250}
              disabled={!canEdit}
              value={subject}
              onFocus={() => (lastFocused.current = "subject")}
              onChange={(e) => setSubject(e.target.value)}
              className={inputBase}
            />
          </div>

          <div>
            <p id={`${fid}-body-label`} className={labelBase}>
              Mensagem
            </p>
            {canEdit && (
              <div className="mb-2 flex flex-wrap items-center gap-1" role="group" aria-label="Inserir dado do cliente">
                <span className="mr-1 text-xs text-muted">Inserir dado:</span>
                {TEMPLATE_VARIABLES.map((v) => (
                  <button
                    key={v.key}
                    type="button"
                    title={v.hint}
                    onMouseDown={(e) => e.preventDefault()}
                    onClick={() => insertVariable(v.key)}
                    className={`inline-flex items-center gap-1 rounded-[var(--radius-ndd)] border border-ndd-violet/25 bg-ndd-violet-tint px-2 py-0.5 text-xs font-semibold text-ndd-violet-ink hover:border-ndd-violet ${focusRing}`}
                  >
                    <Plus className="h-3 w-3" aria-hidden="true" />
                    {v.label}
                  </button>
                ))}
              </div>
            )}
            <Suspense
              fallback={
                <div className="flex h-[400px] items-center justify-center rounded-[var(--radius-ndd)] border border-line text-xs text-muted">
                  Carregando editor...
                </div>
              }
            >
              <RichEmailEditor
                ref={bodyRef}
                value={body}
                onChange={setBody}
                editable={canEdit}
                labelId={`${fid}-body-label`}
                onFocus={() => (lastFocused.current = "body")}
              />
            </Suspense>
            <p className={hintBase}>
              Escreva como num e-mail comum. Os dados em destaque são trocados pelas informações de cada cliente no
              envio. Para usar um dado no assunto, clique no assunto antes de escolher o dado.
            </p>
          </div>
        </div>

        <div className="min-w-0">
          <p className={labelBase}>Prévia</p>
          <div className="overflow-hidden rounded-[var(--radius-ndd)] border border-line">
            <div className="border-b border-line bg-ground px-3 py-2">
              <p className="text-xs text-muted">Assunto</p>
              <p className="truncate text-xs font-semibold text-ink" title={preview.subject}>
                {preview.subject || "(sem assunto)"}
              </p>
            </div>
            <SandboxedHtmlPreview html={preview.html} title="Prévia do e-mail ao cliente" className="h-[520px]" />
          </div>
          <p className={hintBase}>Cliente fictício. Em modo TESTE, o envio real ainda ganha o prefixo [TESTE] no assunto.</p>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {textField("sup-email", "E-mail do suporte", supportEmail, setSupportEmail)}
        {textField("sup-phone", "Telefone do suporte", supportPhone, setSupportPhone, "tel")}
        {textField("sup-portal", "Portal de Suporte Integrado (link)", supportPortal, setSupportPortal, "url")}
        {textField("sup-help", "Central de Ajuda (link)", supportHelpCenter, setSupportHelpCenter, "url")}
      </div>

      {canEdit && (
        <div className="flex justify-end">
          <button type="submit" disabled={saving} className={btnPrimary}>
            {saving ? "Salvando..." : "Salvar e-mail e canais"}
          </button>
        </div>
      )}
    </form>
  );
}
