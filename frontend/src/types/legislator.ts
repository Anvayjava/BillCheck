export interface LegislatorSource {
  title: string;
  url: string;
  source_type: string;
  accessed_date: string;
}

export interface Legislator {
  name: string;
  party: string;
  bio: string;
  photo_url: string;
  website: string;
  phone: string;
  email: string;
  social: Record<string, string>;
  top_priorities: string[];
  budget_stance: Record<string, number>;
  platform_summary: string;
  experience: string[];
  endorsements: string[];
  sources: LegislatorSource[];
  chamber: string;
  district: number | null;
}
