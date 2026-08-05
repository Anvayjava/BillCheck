export interface Bill {
  id: string;
  congress: number;
  bill_type: string;
  number: number;
  title: string;
  policy_area: string | null;
  sponsor_state: string | null;
  sponsor_district: number | null;
  sponsor_name: string | null;
  latest_action_text: string | null;
  latest_action_date: string | null;
  introduced_date: string | null;
  url: string;
}

export interface BillSummary {
  bill_id: string;
  summary: string;
  section_numbers: string[];
  disclaimer: string;
  generated_at: string;
}

export interface ImpactPoint {
  reasoning: string;
  section_number: string;
}

export interface BillImpactEstimate {
  bill_id: string;
  profile_id: string;
  applies: boolean;
  points: ImpactPoint[];
  disclaimer: string;
  generated_at: string;
}
