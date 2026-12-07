/**
 * Logo da ndd em vetor.
 *
 * Reconstruído geometricamente a partir do PNG oficial (public/brand/ndd-logo.png, 262×148),
 * medindo cada forma no pixel: as cores do símbolo são as do arquivo original. O PNG era
 * pequeno demais para ampliar sem serrilhar, por isso a versão vetorial.
 *
 * O wordmark usa currentColor: branco sobre o trilho/painel escuro (padrão), e pode virar
 * tinta escura com `className="text-ink"` em superfícies claras. O símbolo mantém as cores.
 */
interface NddLogoProps {
  className?: string;
}

export function NddLogo({ className = "h-8 text-white" }: NddLogoProps) {
  return (
    <svg
      viewBox="0 0 125.01 39.02"
      role="img"
      aria-label="ndd"
      className={`block w-auto shrink-0 ${className}`}
      xmlns="http://www.w3.org/2000/svg"
    >
      <rect x="0" y="11.05" width="13.1" height="13.1" fill="#00EECE" />
      <path
        fill="#8C00FF"
        d="M21.27 11.05H27.82V17.59A6.55 6.55 0 0 1 21.27 24.14H14.72V17.59A6.55 6.55 0 0 1 21.27 11.05ZM6.55 25.77H13.1V32.32A6.55 6.55 0 0 1 6.55 38.87H0V32.32A6.55 6.55 0 0 1 6.55 25.77Z"
      />
      <circle cx="21.27" cy="32.32" r="6.55" fill="#FF0198" />
      <path
        fill="currentColor"
        d="M32.48 38.82V24.57A13.58 13.58 0 0 1 59.64 24.57V38.82H52.26V24.57A6.2 6.2 0 0 0 39.86 24.57V38.82ZM64.01 24.88A14.14 14.14 0 0 1 92.29 24.88A14.14 14.14 0 0 1 64.01 24.88ZM85.56 0H92.29V24.88H85.56ZM70.75 24.88A7.41 7.41 0 0 0 85.56 24.88A7.41 7.41 0 0 0 70.75 24.88ZM96.73 24.88A14.14 14.14 0 0 1 125.01 24.88A14.14 14.14 0 0 1 96.73 24.88ZM118.27 0H125.01V24.88H118.27ZM103.46 24.88A7.41 7.41 0 0 0 118.27 24.88A7.41 7.41 0 0 0 103.46 24.88Z"
      />
    </svg>
  );
}
