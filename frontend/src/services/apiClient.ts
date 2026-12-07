let currentCsrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  currentCsrfToken = token;
}

export class ApiError extends Error {
  status: number;
  errorCode: string;

  constructor(message: string, status: number, errorCode = "API_ERROR") {
    super(message);
    this.status = status;
    this.errorCode = errorCode;
  }
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const method = (options.method || "GET").toUpperCase();
  if (!["GET", "HEAD", "OPTIONS"].includes(method) && currentCsrfToken) {
    headers.set("X-CSRF-Token", currentCsrfToken);
  }

  const response = await fetch(path, {
    ...options,
    headers,
    credentials: "include",
  });

  if (!response.ok) {
    let detail = `Erro HTTP ${response.status}`;
    let errorCode = "HTTP_ERROR";
    try {
      const body = (await response.json()) as { detail?: string; error_code?: string };
      if (body.detail) detail = body.detail;
      if (body.error_code) errorCode = body.error_code;
    } catch {
      // mantém mensagem padrão
    }
    throw new ApiError(detail, response.status, errorCode);
  }

  return (await response.json()) as T;
}
