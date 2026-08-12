import useSWR from "swr";
import { API_BASE_URL } from "../api/http";
import type { Measure } from "../types/ballot";

const fetcher = (url: string) =>
  fetch(url).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  });

export interface UseCandidMeasuresOptions {
  topic?: string;
  housingStatus?: string;
  incomeBracket?: string;
}

export function useCandidMeasures(zip: string | null, options: UseCandidMeasuresOptions = {}) {
  const { topic, housingStatus, incomeBracket } = options;
  let url = zip ? `${API_BASE_URL}/api/ballot/measures?zip=${zip}` : null;
  if (url && topic) url += `&topic=${encodeURIComponent(topic)}`;
  if (url && housingStatus) url += `&housing_status=${encodeURIComponent(housingStatus)}`;
  if (url && incomeBracket) url += `&household_income_bracket=${encodeURIComponent(incomeBracket)}`;

  const { data, error, isLoading } = useSWR<Measure[]>(url, fetcher, {
    shouldRetryOnError: false,
  });
  const measures = Array.isArray(data) ? data : [];
  return { measures, isLoading, error };
}
