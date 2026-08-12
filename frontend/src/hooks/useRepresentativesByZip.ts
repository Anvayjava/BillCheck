import useSWR from "swr";
import { fetchRepresentatives } from "../api/representatives";
import type { Legislator } from "../types/legislator";

export function useRepresentativesByZip(zip: string | null) {
  const { data, error, isLoading } = useSWR<Legislator[]>(
    zip ? ["representatives", zip] : null,
    () => fetchRepresentatives(zip!),
    { shouldRetryOnError: false },
  );
  return { legislators: Array.isArray(data) ? data : [], isLoading, error };
}
