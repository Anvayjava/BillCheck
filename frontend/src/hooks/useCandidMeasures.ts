import useSWR from "swr";
import { API_BASE_URL } from "../api/http";
import type { Measure } from "../types/ballot";
import type { UserProfile } from "../types/userProfile";

const fetcher = (url: string) =>
  fetch(url).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  });

export function useCandidMeasures(profile: UserProfile | null, topic?: string) {
  let url = profile ? `${API_BASE_URL}/api/ballot/measures?zip=${profile.zip_code}` : null;
  if (url && topic) url += `&topic=${encodeURIComponent(topic)}`;

  const { data, error, isLoading } = useSWR<Measure[]>(url, fetcher, {
    shouldRetryOnError: false,
  });
  const measures = Array.isArray(data) ? data : [];
  return { measures, isLoading, error };
}
