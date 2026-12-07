import { EditorContent, useEditor, useEditorState } from "@tiptap/react";
import {
  Bold,
  Code,
  Heading2,
  Italic,
  Link2,
  List,
  ListOrdered,
  Redo2,
  Underline,
  Undo2,
  Unlink,
} from "lucide-react";
import { useEffect, useId, useImperativeHandle, useRef, useState, type ReactNode, type Ref } from "react";
import {
  SUPPORT_LINK_TARGETS,
  fromEditorHtml,
  isAllowedEmailHref,
  normalizeLinkInput,
  toEditorHtml,
} from "../utils/emailTemplateHtml";
import { emailEditorExtensions } from "./emailEditorExtensions";
import { btnPrimary, btnSecondary, btnSmall, focusRing, inputBase } from "./ui";

export interface RichEmailEditorHandle {
  insertVariable: (key: string) => void;
}

interface RichEmailEditorProps {
  /** Modelo no formato salvo: HTML com {{variavel}}. */
  value: string;
  onChange: (value: string) => void;
  editable: boolean;
  /** id do rótulo visível do campo. */
  labelId: string;
  onFocus?: () => void;
  ref?: Ref<RichEmailEditorHandle>;
}

function ToolbarButton({
  label,
  active = false,
  disabled = false,
  onClick,
  children,
}: {
  label: string;
  active?: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      aria-pressed={active}
      disabled={disabled}
      onMouseDown={(e) => e.preventDefault()}
      onClick={onClick}
      className={`inline-flex h-8 w-8 items-center justify-center rounded-[var(--radius-ndd)] transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-40 ${focusRing} ${
        active ? "bg-ink text-white" : "text-ink hover:bg-select"
      }`}
    >
      {children}
    </button>
  );
}

export function RichEmailEditor({ value, onChange, editable, labelId, onFocus, ref }: RichEmailEditorProps) {
  const [mode, setMode] = useState<"visual" | "html">("visual");
  const [linkOpen, setLinkOpen] = useState(false);
  const [linkInput, setLinkInput] = useState("");
  const [linkError, setLinkError] = useState<string | null>(null);
  const lastEmitted = useRef(value);
  const linkInputId = useId();

  const editor = useEditor({
    extensions: emailEditorExtensions(),
    content: toEditorHtml(value),
    editable,
    editorProps: {
      attributes: {
        "aria-labelledby": labelId,
        "aria-multiline": "true",
        role: "textbox",
        class: "email-editor-content",
      },
    },
    onFocus: () => onFocus?.(),
    onUpdate: ({ editor: ed }) => {
      const next = fromEditorHtml(ed.getHTML());
      lastEmitted.current = next;
      onChange(next);
    },
  });

  const state = useEditorState({
    editor,
    selector: ({ editor: ed }) =>
      ed
        ? {
            bold: ed.isActive("bold"),
            italic: ed.isActive("italic"),
            underline: ed.isActive("underline"),
            heading: ed.isActive("heading", { level: 2 }),
            bulletList: ed.isActive("bulletList"),
            orderedList: ed.isActive("orderedList"),
            link: ed.isActive("link"),
            canUndo: ed.can().undo(),
            canRedo: ed.can().redo(),
          }
        : null,
  });

  // Valor trocado por fora (configurações recarregadas após salvar): recarrega o editor.
  useEffect(() => {
    if (!editor || value === lastEmitted.current) return;
    lastEmitted.current = value;
    editor.commands.setContent(toEditorHtml(value), { emitUpdate: false });
  }, [editor, value]);

  useEffect(() => {
    editor?.setEditable(editable);
  }, [editor, editable]);

  useImperativeHandle(
    ref,
    () => ({
      insertVariable: (key: string) => {
        if (!editor) return;
        if (mode === "html") {
          onChange(`${value}{{${key}}}`);
          return;
        }
        editor.chain().focus().insertContent({ type: "templateVariable", attrs: { name: key } }).run();
      },
    }),
    [editor, mode, onChange, value]
  );

  const switchMode = () => {
    if (!editor) return;
    if (mode === "html") {
      lastEmitted.current = value;
      editor.commands.setContent(toEditorHtml(value), { emitUpdate: false });
      setMode("visual");
    } else {
      setLinkOpen(false);
      setMode("html");
    }
  };

  const openLinkPanel = () => {
    if (!editor) return;
    setLinkInput(String(editor.getAttributes("link").href ?? ""));
    setLinkError(null);
    setLinkOpen(true);
  };

  const applyLink = (rawHref: string, textForEmptySelection?: string) => {
    if (!editor) return;
    const href = normalizeLinkInput(rawHref);
    if (!href || !isAllowedEmailHref(href)) {
      setLinkError("Use um endereço completo (https://...), um e-mail ou um telefone.");
      return;
    }
    const chain = editor.chain().focus();
    if (editor.state.selection.empty && !editor.isActive("link")) {
      chain
        .insertContent({ type: "text", text: textForEmptySelection ?? href, marks: [{ type: "link", attrs: { href } }] })
        .run();
    } else {
      chain.extendMarkRange("link").setLink({ href }).run();
    }
    setLinkOpen(false);
  };

  const removeLink = () => {
    editor?.chain().focus().extendMarkRange("link").unsetLink().run();
    setLinkOpen(false);
  };

  const visual = mode === "visual";

  return (
    <div
      className={`overflow-hidden rounded-[var(--radius-ndd)] border border-line bg-white focus-within:border-ndd-violet ${
        editable ? "" : "bg-ground"
      }`}
    >
      {editable && (
        <div
          role="toolbar"
          aria-label="Formatação do e-mail"
          className="flex flex-wrap items-center gap-0.5 border-b border-line bg-ground px-1.5 py-1"
        >
          <ToolbarButton label="Negrito" active={state?.bold} disabled={!visual} onClick={() => editor?.chain().focus().toggleBold().run()}>
            <Bold className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <ToolbarButton label="Itálico" active={state?.italic} disabled={!visual} onClick={() => editor?.chain().focus().toggleItalic().run()}>
            <Italic className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <ToolbarButton label="Sublinhado" active={state?.underline} disabled={!visual} onClick={() => editor?.chain().focus().toggleUnderline().run()}>
            <Underline className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <span className="mx-1 h-5 w-px bg-line" aria-hidden="true" />
          <ToolbarButton label="Título" active={state?.heading} disabled={!visual} onClick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()}>
            <Heading2 className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <ToolbarButton label="Lista com marcadores" active={state?.bulletList} disabled={!visual} onClick={() => editor?.chain().focus().toggleBulletList().run()}>
            <List className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <ToolbarButton label="Lista numerada" active={state?.orderedList} disabled={!visual} onClick={() => editor?.chain().focus().toggleOrderedList().run()}>
            <ListOrdered className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <span className="mx-1 h-5 w-px bg-line" aria-hidden="true" />
          <ToolbarButton label="Inserir ou editar link" active={state?.link || linkOpen} disabled={!visual} onClick={openLinkPanel}>
            <Link2 className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <ToolbarButton label="Remover link" disabled={!visual || !state?.link} onClick={removeLink}>
            <Unlink className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <span className="mx-1 h-5 w-px bg-line" aria-hidden="true" />
          <ToolbarButton label="Desfazer" disabled={!visual || !state?.canUndo} onClick={() => editor?.chain().focus().undo().run()}>
            <Undo2 className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <ToolbarButton label="Refazer" disabled={!visual || !state?.canRedo} onClick={() => editor?.chain().focus().redo().run()}>
            <Redo2 className="h-4 w-4" aria-hidden="true" />
          </ToolbarButton>
          <button
            type="button"
            onClick={switchMode}
            aria-pressed={!visual}
            className={`ml-auto inline-flex items-center gap-1.5 rounded-[var(--radius-ndd)] px-2 py-1 text-xs font-semibold text-muted hover:bg-select hover:text-ink ${focusRing}`}
          >
            <Code className="h-3.5 w-3.5" aria-hidden="true" />
            {visual ? "Ver HTML" : "Voltar ao editor"}
          </button>
        </div>
      )}

      {editable && linkOpen && visual && (
        <div className="space-y-2 border-b border-line bg-white p-2.5">
          <label htmlFor={linkInputId} className="block text-xs font-semibold text-ink">
            Endereço do link
          </label>
          <div className="flex flex-wrap gap-2">
            <input
              id={linkInputId}
              type="text"
              autoFocus
              value={linkInput}
              placeholder="https://... ou e-mail"
              onChange={(e) => {
                setLinkInput(e.target.value);
                setLinkError(null);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  applyLink(linkInput);
                }
                if (e.key === "Escape") setLinkOpen(false);
              }}
              aria-invalid={linkError ? true : undefined}
              aria-describedby={linkError ? `${linkInputId}-erro` : undefined}
              className={`${inputBase} min-w-[220px] flex-1`}
            />
            <button type="button" onClick={() => applyLink(linkInput)} className={`${btnPrimary} ${btnSmall}`}>
              Aplicar
            </button>
            <button type="button" onClick={() => setLinkOpen(false)} className={`${btnSecondary} ${btnSmall}`}>
              Cancelar
            </button>
          </div>
          {linkError && (
            <p id={`${linkInputId}-erro`} className="text-xs text-rose-800">
              {linkError}
            </p>
          )}
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs text-muted">Ou ligar a:</span>
            {SUPPORT_LINK_TARGETS.map((target) => (
              <button
                key={target.href}
                type="button"
                onClick={() => applyLink(target.href, target.label)}
                className={`rounded-[var(--radius-ndd)] border border-line bg-ground px-2 py-0.5 text-xs text-ink hover:border-ink ${focusRing}`}
              >
                {target.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {visual ? (
        <EditorContent editor={editor} className="email-editor" />
      ) : (
        <textarea
          aria-labelledby={labelId}
          rows={18}
          value={value}
          onFocus={() => onFocus?.()}
          onChange={(e) => onChange(e.target.value)}
          className="block w-full border-0 p-3 font-mono text-xs text-ink focus:outline-none"
        />
      )}
    </div>
  );
}
