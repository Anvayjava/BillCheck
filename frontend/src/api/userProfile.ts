import type { UserProfile, UserProfileWrite } from "../types/userProfile";
import { API_BASE_URL, parseOrThrow } from "./http";

const PROFILE_ID_STORAGE_KEY = "billcheck:profile-id";

export function getStoredProfileId(): string | null {
  return localStorage.getItem(PROFILE_ID_STORAGE_KEY);
}

export function storeProfileId(id: string): void {
  localStorage.setItem(PROFILE_ID_STORAGE_KEY, id);
}

export function clearStoredProfileId(): void {
  localStorage.removeItem(PROFILE_ID_STORAGE_KEY);
}

export async function createProfile(payload: UserProfileWrite): Promise<UserProfile> {
  const response = await fetch(`${API_BASE_URL}/api/profiles`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return (await parseOrThrow(response)) as UserProfile;
}

export async function fetchProfile(profileId: string): Promise<UserProfile> {
  const response = await fetch(`${API_BASE_URL}/api/profiles/${encodeURIComponent(profileId)}`);
  return (await parseOrThrow(response)) as UserProfile;
}

export async function updateProfile(
  profileId: string,
  payload: UserProfileWrite,
): Promise<UserProfile> {
  const response = await fetch(`${API_BASE_URL}/api/profiles/${encodeURIComponent(profileId)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return (await parseOrThrow(response)) as UserProfile;
}
