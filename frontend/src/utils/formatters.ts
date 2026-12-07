export function formatDateTimeBr(isoString: string | null | undefined): string {
  if (!isoString) {
    return "—";
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return isoString;
  }
  return date.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatEligibleElapsed(eligibleSince: string | null): string {
  if (!eligibleSince) {
    return "—";
  }
  const start = new Date(eligibleSince).getTime();
  if (Number.isNaN(start)) {
    return "—";
  }
  const diffHours = Math.max(0, Math.floor((Date.now() - start) / 3_600_000));
  if (diffHours < 1) {
    return "há < 1h";
  }
  if (diffHours < 24) {
    return `há ${diffHours}h`;
  }
  const days = Math.floor(diffHours / 24);
  return `há ${days}d ${diffHours % 24}h`;
}
