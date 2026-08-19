import type { QuestionListFilters } from "@conceptdna/shared-types";

const FILTER_KEYS = [
  "subject",
  "chapter",
  "topic",
  "difficulty",
  "status",
  "search",
  "sort_by",
  "sort_dir",
] as const;

/** Builds a query string carrying the review-queue's current filters (+ page)
 * so it survives navigating list -> detail -> back, and so Next/Previous on
 * the detail page can be computed against the exact same filtered set. */
export function filtersToQueryString(filters: QuestionListFilters, page?: number): string {
  const params = new URLSearchParams();
  for (const key of FILTER_KEYS) {
    const value = filters[key];
    if (value !== undefined && value !== null && value !== "") {
      params.set(key, String(value));
    }
  }
  if (page && page > 1) params.set("page", String(page));
  return params.toString();
}

/** Inverse of filtersToQueryString — reads filters back out of a plain
 * string-keyed params object (works with both URLSearchParams and Next's
 * searchParams). */
export function queryToFilters(
  searchParams: Record<string, string | string[] | undefined>,
): QuestionListFilters {
  const filters: QuestionListFilters = {};
  for (const key of FILTER_KEYS) {
    const raw = searchParams[key];
    const value = Array.isArray(raw) ? raw[0] : raw;
    if (value) (filters as Record<string, string>)[key] = value;
  }
  return filters;
}
