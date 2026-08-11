import { API_BASE_URL, parseOrThrow } from "./http";
import type { ExplainResponse, Measure, Topic, VoterContext } from "../types/ballot";

export async function fetchBallotTopics(): Promise<Topic[]> {
  const response = await fetch(`${API_BASE_URL}/api/ballot/topics`);
  return (await parseOrThrow(response)) as Topic[];
}

export async function fetchBallotMeasures(zip: string, topic?: string): Promise<Measure[]> {
  const params = new URLSearchParams({ zip });
  if (topic) params.set("topic", topic);
  const response = await fetch(`${API_BASE_URL}/api/ballot/measures?${params.toString()}`);
  return (await parseOrThrow(response)) as Measure[];
}

export async function postBallotExplain(
  measureId: string,
  profileId: string,
  voterContext?: VoterContext,
): Promise<ExplainResponse> {
  const response = await fetch(`${API_BASE_URL}/api/ballot/explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      measure_id: measureId,
      profile_id: profileId,
      ...(voterContext ? { voter_context: voterContext } : {}),
    }),
  });
  return (await parseOrThrow(response)) as ExplainResponse;
}
