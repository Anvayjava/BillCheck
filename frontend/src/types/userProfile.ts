export type IncomeRange =
  | "under_25k"
  | "25k_to_50k"
  | "50k_to_75k"
  | "75k_to_100k"
  | "100k_to_150k"
  | "150k_to_250k"
  | "over_250k";

export type FilingStatus =
  | "single"
  | "married_filing_jointly"
  | "married_filing_separately"
  | "head_of_household";

export type StudentStatus = "not_a_student" | "part_time_student" | "full_time_student";

export type LoanStatus = "no_loans" | "federal_loans" | "private_loans" | "federal_and_private_loans";

export const INCOME_RANGE_LABELS: Record<IncomeRange, string> = {
  under_25k: "Under $25,000",
  "25k_to_50k": "$25,000 – $50,000",
  "50k_to_75k": "$50,000 – $75,000",
  "75k_to_100k": "$75,000 – $100,000",
  "100k_to_150k": "$100,000 – $150,000",
  "150k_to_250k": "$150,000 – $250,000",
  over_250k: "Over $250,000",
};

export const FILING_STATUS_LABELS: Record<FilingStatus, string> = {
  single: "Single",
  married_filing_jointly: "Married filing jointly",
  married_filing_separately: "Married filing separately",
  head_of_household: "Head of household",
};

export const STUDENT_STATUS_LABELS: Record<StudentStatus, string> = {
  not_a_student: "Not a student",
  part_time_student: "Part-time student",
  full_time_student: "Full-time student",
};

export const LOAN_STATUS_LABELS: Record<LoanStatus, string> = {
  no_loans: "No student loans",
  federal_loans: "Federal student loans",
  private_loans: "Private student loans",
  federal_and_private_loans: "Federal and private student loans",
};

export interface UserProfileWrite {
  zip_code: string;
  income_range: IncomeRange;
  filing_status: FilingStatus;
  student_status: StudentStatus;
  loan_status: LoanStatus;
  topic_interests: string[];
}

export interface UserProfile extends UserProfileWrite {
  id: string;
  created_at: string;
  updated_at: string;
}
