import useSWR from "swr";
import { API_BASE_URL } from "../api/http";
import type { FollowMoneyResponse } from "../lib/candidTypes";

const fetcher = (url: string) =>
  fetch(url).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  });

export function useFollowMoney(zip: string | null) {
  const { data, error, isLoading } = useSWR<FollowMoneyResponse>(
    zip ? `${API_BASE_URL}/api/follow-the-money?zip=${zip}` : null,
    fetcher,
    { shouldRetryOnError: false },
  );
  return { data: data ?? null, isLoading, error };
}
