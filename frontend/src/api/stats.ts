import { API_BASE_URL, parseOrThrow } from "./http";

export interface BillStats {
  total_bills: number;
  total_topics: number;
  total_states: number;
}

export async function fetchStats(): Promise<BillStats> {
  const response = await fetch(`${API_BASE_URL}/api/bills/stats`);
  return (await parseOrThrow(response)) as BillStats;
}
