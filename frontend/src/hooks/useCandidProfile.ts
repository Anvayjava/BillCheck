import { useEffect, useState } from "react";
import { fetchProfile, getStoredProfileId } from "../api/userProfile";
import type { UserProfile } from "../types/userProfile";

export function useCandidProfile() {
  const [profile, setProfile] = useState<UserProfile | null>(null);

  useEffect(() => {
    const id = getStoredProfileId();
    if (!id) return;
    fetchProfile(id)
      .then(setProfile)
      .catch(() => setProfile(null));
  }, []);

  return { profile };
}
