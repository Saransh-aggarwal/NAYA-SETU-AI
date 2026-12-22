export const token = (sessionStorage.nyaya ??= Array.from(
  crypto.getRandomValues(new Uint8Array(32)),
  (n) => n.toString(16).padStart(2, "0"),
).join(""));

export function readSessionJson<T>(key: string, fallback: T): T {
  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    sessionStorage.removeItem(key);
    return fallback;
  }
}

export function newId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

export async function api(path: string, data?: object) {
  const form = data instanceof FormData;
  const response = await fetch("/api/v1/" + path, {
    method: data ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + token,
      ...(form ? {} : { "Content-Type": "application/json" }),
    },
    body: form ? data : JSON.stringify(data),
  });
  if (!response.ok)
    throw Error(
      (await response.json().catch(() => ({}))).detail ||
        "Service unavailable. Please retry.",
    );
  return response.headers.has("content-disposition") ||
    path.endsWith("/download")
    ? response.blob()
    : response.json();
}

export function downloadBlob(blob: Blob, filename: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
}
