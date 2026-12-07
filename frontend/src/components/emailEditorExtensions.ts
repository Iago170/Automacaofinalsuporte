import { Node as TiptapNode, type Extensions } from "@tiptap/core";
import StarterKit from "@tiptap/starter-kit";
import { isAllowedEmailHref, variableLabel } from "../utils/emailTemplateHtml";

/** Variável como etiqueta: um bloco só, que se move e apaga inteiro. */
const TemplateVariable = TiptapNode.create({
  name: "templateVariable",
  group: "inline",
  inline: true,
  atom: true,
  selectable: true,

  addAttributes() {
    return {
      name: {
        default: null,
        parseHTML: (el) => el.getAttribute("data-variable"),
        renderHTML: (attrs) => ({ "data-variable": attrs.name }),
      },
    };
  },

  parseHTML() {
    return [{ tag: "span[data-variable]" }];
  },

  renderHTML({ node, HTMLAttributes }) {
    return ["span", HTMLAttributes, `{{${node.attrs.name}}}`];
  },

  renderText({ node }) {
    return `{{${node.attrs.name}}}`;
  },

  addNodeView() {
    return ({ node }) => {
      const dom = document.createElement("span");
      dom.className = "email-var";
      dom.contentEditable = "false";
      dom.textContent = variableLabel(String(node.attrs.name));
      dom.title = `Preenchido no envio: {{${node.attrs.name}}}`;
      return { dom };
    };
  },
});

/** Só o que o backend aceita: sem código, sem imagens, títulos h2/h3 e links seguros. */
export function emailEditorExtensions(): Extensions {
  return [
    StarterKit.configure({
      code: false,
      codeBlock: false,
      heading: { levels: [2, 3] },
      link: {
        openOnClick: false,
        autolink: true,
        protocols: ["mailto", "tel"],
        defaultProtocol: "https",
        HTMLAttributes: { target: "_blank", rel: "noopener noreferrer nofollow", class: null },
        isAllowedUri: (url) => isAllowedEmailHref(url),
      },
    }),
    TemplateVariable,
  ];
}
