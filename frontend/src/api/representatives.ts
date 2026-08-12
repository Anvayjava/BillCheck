import { API_BASE_URL, parseOrThrow } from "./http";
import type { Legislator } from "../types/legislator";

export async function fetchRepresentatives(zip: string): Promise<Legislator[]> {
  const response = await fetch(`${API_BASE_URL}/api/representatives?zip=${encodeURIComponent(zip)}`);
  return (await parseOrThrow(response)) as Legislator[];
}
