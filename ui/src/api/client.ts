import type { ModuleId } from "@/types";
import type { ModuleResult } from "@/types/store";
import { API_ENDPOINTS } from "@/config/api";

const SUPPORTED_REAL_MODULES = new Set<ModuleId>([
  "metadata-analysis",
  "font-analysis",
  "spacing-detection",
  "reconciliation",
  "language",
]);

function resolveApiModule(moduleId: ModuleId) {
  if (moduleId === "language") return "language-tool";
  if (moduleId === "reconciliation") return "fraud-detection-recon";
  return moduleId;
}

interface AnalyzeResponse {
  result: ModuleResult;
  debugPdfUrl: string | null;
}

const BOUNDARY_RE = /boundary=("?)([^";]+)\1/i;

function indexOfSequence(haystack: Uint8Array, needle: Uint8Array, start = 0): number {
  for (let i = start; i <= haystack.length - needle.length; i += 1) {
    let matched = true;
    for (let j = 0; j < needle.length; j += 1) {
      if (haystack[i + j] !== needle[j]) {
        matched = false;
        break;
      }
    }
    if (matched) return i;
  }
  return -1;
}

function parseMultipartMixed(contentType: string, buffer: ArrayBuffer) {
  const match = contentType.match(BOUNDARY_RE);
  if (!match) {
    throw new Error("Missing multipart boundary in response");
  }
  const boundary = match[2];
  const boundaryBytes = new TextEncoder().encode(`--${boundary}`);
  const bytes = new Uint8Array(buffer);

  const headerSeparator = new Uint8Array([13, 10, 13, 10]);
  const lineBreak = new Uint8Array([13, 10]);

  const parts: { headers: string; body: Uint8Array }[] = [];
  let cursor = indexOfSequence(bytes, boundaryBytes, 0);

  while (cursor !== -1) {
    const partStart = cursor + boundaryBytes.length;
    const isClosing =
      bytes[partStart] === 45 &&
      bytes[partStart + 1] === 45;
    if (isClosing) break;

    let contentStart = partStart;
    if (indexOfSequence(bytes, lineBreak, contentStart) === contentStart) {
      contentStart += lineBreak.length;
    }

    const nextBoundary = indexOfSequence(bytes, boundaryBytes, contentStart);
    if (nextBoundary === -1) break;

    let partEnd = nextBoundary;
    if (partEnd >= 2 && bytes[partEnd - 2] === 13 && bytes[partEnd - 1] === 10) {
      partEnd -= 2;
    }

    const partBytes = bytes.slice(contentStart, partEnd);
    const headerEnd = indexOfSequence(partBytes, headerSeparator, 0);
    if (headerEnd === -1) {
      cursor = nextBoundary;
      continue;
    }

    const headers = new TextDecoder().decode(partBytes.slice(0, headerEnd));
    const body = partBytes.slice(headerEnd + headerSeparator.length);
    parts.push({ headers, body });

    cursor = nextBoundary;
  }

  let jsonPayload: ModuleResult | null = null;
  let pdfBytes: Uint8Array | null = null;

  for (const part of parts) {
    if (/content-type:\s*application\/json/i.test(part.headers)) {
      const text = new TextDecoder().decode(part.body);
      jsonPayload = JSON.parse(text) as ModuleResult;
    } else if (/content-type:\s*application\/pdf/i.test(part.headers)) {
      pdfBytes = part.body;
    }
  }

  if (!jsonPayload) {
    throw new Error("Multipart response missing JSON payload");
  }

  return { json: jsonPayload, pdfBytes };
}

export async function analyzeModule(moduleId: ModuleId, file: File): Promise<AnalyzeResponse> {
  if (!SUPPORTED_REAL_MODULES.has(moduleId)) {
    throw new Error(`Real API not implemented for module: ${moduleId}`);
  }

  const formData = new FormData();
  const apiModule = resolveApiModule(moduleId);

  formData.append("file", file);
  formData.append("module", apiModule);

  const response = await fetch(API_ENDPOINTS.fraudDocumentAnalysis, {
    method: "POST",
    headers: {
      accept: "application/json, multipart/mixed",
    },
    body: formData,
  });

  if (!response.ok) {
    let details = "";
    try {
      details = await response.text();
    } catch {
      details = "";
    }

    const suffix = details ? `: ${details}` : "";
    throw new Error(`API request failed (${response.status}${suffix})`);
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (moduleId === "font-analysis" && contentType.includes("multipart/mixed")) {
    const buffer = await response.arrayBuffer();
    const { json, pdfBytes } = parseMultipartMixed(contentType, buffer);
    const debugPdfUrl = pdfBytes ? URL.createObjectURL(new Blob([pdfBytes], { type: "application/pdf" })) : null;
    console.log("[analyzeModule] api response", { moduleId, response: json, debugPdfUrl });
    return { result: json, debugPdfUrl };
  }

  const payload = (await response.json()) as ModuleResult;
  console.log("[analyzeModule] api response", { moduleId, response: payload });
  return { result: payload, debugPdfUrl: null };
}
