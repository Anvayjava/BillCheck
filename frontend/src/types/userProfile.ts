export type HousingStatus = "renter" | "owner" | "other";

export type CommuteMethod = "drive" | "transit" | "bike_walk" | "wfh";

export type AgeBracket = "under_25" | "25_34" | "35_49" | "50_64" | "65_plus";

export type HouseholdIncomeBracket = "under_50k" | "50_100k" | "100_200k" | "over_200k";

export const HOUSING_STATUS_LABELS: Record<HousingStatus, string> = {
  renter: "Renter",
  owner: "Homeowner",
  other: "Other",
};

export const COMMUTE_METHOD_LABELS: Record<CommuteMethod, string> = {
  drive: "I drive",
  transit: "I take public transit",
  bike_walk: "I bike or walk",
  wfh: "I work from home",
};

export const AGE_BRACKET_LABELS: Record<AgeBracket, string> = {
  under_25: "Under 25",
  "25_34": "25–34",
  "35_49": "35–49",
  "50_64": "50–64",
  "65_plus": "65+",
};

export const HOUSEHOLD_INCOME_BRACKET_LABELS: Record<HouseholdIncomeBracket, string> = {
  under_50k: "Under $50,000",
  "50_100k": "$50,000 – $100,000",
  "100_200k": "$100,000 – $200,000",
  over_200k: "Over $200,000",
};

export interface UserProfileWrite {
  zip_code: string;
  housing_status: HousingStatus;
  commute_method: CommuteMethod;
  has_children: boolean;
  age_bracket: AgeBracket;
  household_income_bracket: HouseholdIncomeBracket;
  topic_interests: string[];
  about_me: string;
}

export interface UserProfile extends UserProfileWrite {
  id: string;
  created_at: string;
  updated_at: string;
}
