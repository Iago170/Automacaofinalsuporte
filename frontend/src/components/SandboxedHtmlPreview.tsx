interface SandboxedHtmlPreviewProps {
  /** HTML vindo da API (template de e-mail, relatório). Nunca é inserido no DOM da aplicação. */
  html: string;
  /** Nome acessível do quadro, lido por leitores de tela. */
  title: string;
  /** Altura e bordas do quadro (o iframe não cresce com o conteúdo). */
  className?: string;
}

/**
 * Exibe HTML de terceiros/usuários sem executar código no contexto da aplicação.
 *
 * Por quê: o template de e-mail é HTML livre editado por COORDENADOR. Com
 * dangerouslySetInnerHTML, um <img onerror> rodava na sessão de quem abrisse a prévia
 * (ex.: ADMIN) e podia chamar a API em nome dele. O atributo sandbox vazio bloqueia
 * scripts, formulários e navegação, e coloca o conteúdo numa origem opaca, sem acesso
 * ao cookie de sessão nem ao token CSRF. Não adicione "allow-scripts" nem "allow-same-origin".
 */
export function SandboxedHtmlPreview({ html, title, className = "" }: SandboxedHtmlPreviewProps) {
  return (
    <iframe
      sandbox=""
      srcDoc={html}
      title={title}
      referrerPolicy="no-referrer"
      className={`block w-full border-0 bg-white ${className}`}
    />
  );
}
