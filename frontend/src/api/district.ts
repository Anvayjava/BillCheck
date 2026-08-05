import { API_BASE_URL, parseOrThrow } from "./http";
import type { DistrictResult } from "../types/district";

export async function fetchDistrict(zipCode: string): Promise<DistrictResult> {
  const response = await fetch(`${API_BASE_URL}/api/districts/${encodeURIComponent(zipCode)}`);
  return (await parseOrThrow(response)) as DistrictResult;
}
