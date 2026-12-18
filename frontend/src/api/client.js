/**
 * Centralized HTTP client for the NEXUS AI FastAPI backend.
 * Uses VITE_API_BASE_URL when provided, or relative /api/v1 paths via Vite proxy.
 */

const RAW_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");
export const API_V1_BASE = `${RAW_BASE_URL}/api/v1`;

export class ApiError extends Error {
  constructor(message, status = 500) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function extractErrorMessage(payload, fallbackMessage) {
  if (!payload) return fallbackMessage;
  if (typeof payload.detail === "string") return payload.detail;
  if (Array.isArray(payload.detail) && payload.detail.length > 0) {
    return payload.detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  if (typeof payload.message === "string") return payload.message;
  return fallbackMessage;
}

export async function apiRequest(path, options = {}) {
  const url = `${API_V1_BASE}${path}`;
  const response = await fetch(url, {
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(options.headers || {}),
    },
    ...options,
  });

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    throw new ApiError(
      extractErrorMessage(payload, `Request failed with status ${response.status}`),
      response.status
    );
  }

  return payload;
}

/**
 * Upload multipart FormData with real browser upload progress events.
 */
export function uploadWithProgress(path, formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_V1_BASE}${path}`);

    xhr.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable && typeof onProgress === "function") {
        const percent = Math.round((event.loaded / event.total) * 100);
        onProgress(percent);
      }
    });

    xhr.addEventListener("load", () => {
      let payload = null;
      try {
        payload = JSON.parse(xhr.responseText);
      } catch {
        payload = null;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        if (typeof onProgress === "function") onProgress(100);
        resolve(payload);
      } else {
        reject(
          new ApiError(
            extractErrorMessage(payload, `Upload failed with status ${xhr.status}`),
            xhr.status
          )
        );
      }
    });

    xhr.addEventListener("error", () => {
      reject(new ApiError("Network error while connecting to the NEXUS AI backend.", 0));
    });

    xhr.send(formData);
  });
}
