"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "@/lib/api";

export interface UseAdminQueryResult<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

/**
 * Shared client-side data-fetching hook (ADMIN_PANEL_BUILD.md Phase 2) —
 * loading/error/refetch boilerplate every future client-component admin page
 * would otherwise hand-roll around a raw useEffect. Server-component pages
 * (most of this admin panel) don't need this — they just `await` the api.ts
 * call directly; this is for client components with polling, pagination, or
 * filter state that must refetch without a full navigation.
 */
export function useAdminQuery<T>(fetcher: () => Promise<T>, deps: React.DependencyList): UseAdminQueryResult<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    // Resetting loading/error at the start of every fetch (deps change or
    // refetch()) is the point of this effect, not an accidental cascade —
    // there is no derived-state alternative that avoids it here.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true);
    setError(null);
    fetcher()
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  const refetch = useCallback(() => setTick((t) => t + 1), []);

  return { data, loading, error, refetch };
}
