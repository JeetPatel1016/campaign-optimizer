// Typed API client. Types come from FastAPI's OpenAPI schema: `campopt api-schema && npm run gen:api`.
import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

export type Schemas = components["schemas"];

export const api = createClient<paths>({
  baseUrl: globalThis.location?.origin ?? "",
  fetch: (request) => globalThis.fetch(request), // looked up per call, so tests can stub it
});

/** Request params for CM-scoped endpoints; the API reads the CM from X-CM-Id (no real login). */
export function asCm(cmId: number) {
  return { header: { "x-cm-id": cmId } };
}

/** The data of an API call, or an error carrying FastAPI's `detail` message. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.data !== undefined) return result.data;
  const detail = (result.error as { detail?: unknown } | undefined)?.detail;
  throw new Error(typeof detail === "string" ? detail : `request failed (${result.response.status})`);
}
