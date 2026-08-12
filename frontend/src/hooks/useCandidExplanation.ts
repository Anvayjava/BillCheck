import useSWR from "swr";
import { API_BASE_URL } from "../api/http";
import type { ExplainResponse } from "../types/ballot";
import type { UserProfile } from "../types/userProfile";

export function useCandidExplanation(measureId: string, profile: UserProfile | null, zip?: string) {
  return useSWR<ExplainResponse>(
    profile && measureId ? ["explain", measureId, profile.id, profile.housing_status, zip ?? null] : null,
    async () => {
      const r = await fetch(`${API_BASE_URL}/api/ballot/explain`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          measure_id: measureId,
          profile_id: profile!.id,
          voter_context: { housing_status: profile!.housing_status, has_children: profile!.has_children },
          ...(zip ? { zip } : {}),
        }),
      });
      if (!r.ok) {
        const detail = await r.text();
        throw new Error(`${r.status}: ${detail}`);
      }
      return r.json();
    },
    { revalidateOnFocus: false, dedupingInterval: 60000 },
  );
}
