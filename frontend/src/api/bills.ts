import type { Bill, BillImpactEstimate, BillSummary } from "../types/bill";
import { API_BASE_URL, parseOrThrow } from "./http";

export interface BillFilters {
  topic?: string;
  state?: string;
  district?: number;
}

export const BILLS_PAGE_SIZE = 100;

export async function fetchBills(
  filters: BillFilters = {},
  page: { limit?: number; offset?: number } = {},
): Promise<Bill[]> {
  const params = new URLSearchParams();
  if (filters.topic) params.set("topic", filters.topic);
  if (filters.state) params.set("state", filters.state);
  if (filters.district !== undefined) params.set("district", String(filters.district));
  params.set("limit", String(page.limit ?? BILLS_PAGE_SIZE));
  params.set("offset", String(page.offset ?? 0));

  const response = await fetch(`${API_BASE_URL}/api/bills?${params.toString()}`);
  return (await parseOrThrow(response)) as Bill[];
}

export async function fetchTopics(): Promise<string[]> {
  const response = await fetch(`${API_BASE_URL}/api/bills/topics`);
  return (await parseOrThrow(response)) as string[];
}

export async function fetchBillSummary(billId: string): Promise<BillSummary> {
  const response = await fetch(`${API_BASE_URL}/api/bills/${encodeURIComponent(billId)}/summary`);
  return (await parseOrThrow(response)) as BillSummary;
}

export async function fetchBillImpact(
  billId: string,
  profileId: string,
): Promise<BillImpactEstimate> {
  const params = new URLSearchParams({ profile_id: profileId });
  const response = await fetch(
    `${API_BASE_URL}/api/bills/${encodeURIComponent(billId)}/impact?${params.toString()}`,
  );
  return (await parseOrThrow(response)) as BillImpactEstimate;
}
