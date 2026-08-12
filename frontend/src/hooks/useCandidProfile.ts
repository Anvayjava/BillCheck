import { useEffect, useState } from "react";
import { fetchProfile, getStoredProfileId } from "../api/userProfile";
import type { UserProfile } from "../types/userProfile";

export function useCandidProfile() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(() => getStoredProfileId() !== null);

  useEffect(() => {
    const id = getStoredProfileId();
    if (!id) {
      setIsLoading(false);
      return;
    }
    fetchProfile(id)
      .then(setProfile)
      .catch(() => setProfile(null))
      .finally(() => setIsLoading(false));
  }, []);

  return { profile, isLoading };
}
