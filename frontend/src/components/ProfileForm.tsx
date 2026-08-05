import { useEffect, useState } from "react";
import { BILLS_PAGE_SIZE, fetchBills, fetchTopics } from "../api/bills";
import { fetchDistrict } from "../api/district";
import { ApiError } from "../api/http";
import {
  clearStoredProfileId,
  createProfile,
  fetchProfile,
  getStoredProfileId,
  storeProfileId,
  updateProfile,
} from "../api/userProfile";
import type { Bill } from "../types/bill";
import type { DistrictResult } from "../types/district";
import {
  FILING_STATUS_LABELS,
  INCOME_RANGE_LABELS,
  LOAN_STATUS_LABELS,
  STUDENT_STATUS_LABELS,
  type FilingStatus,
  type IncomeRange,
  type LoanStatus,
  type StudentStatus,
  type UserProfileWrite,
} from "../types/userProfile";
import { billCallNumber } from "../utils/billLabel";
import { hueForTopic } from "../utils/tagHue";
import { HouseholdImpactPanel } from "./HouseholdImpactPanel";

const EMPTY_FORM: UserProfileWrite = {
  zip_code: "",
  income_range: "under_25k",
  filing_status: "single",
  student_status: "not_a_student",
  loan_status: "no_loans",
  topic_interests: [],
};

const STEPS = ["zip", "income", "filing", "student", "loans", "topics"] as const;
type StepKey = (typeof STEPS)[number];

type LoadState = "loading" | "ready";
type Mode = "wizard" | "review";
type SaveState = "idle" | "saving" | "error";
type DistrictState = "idle" | "loading" | "ready" | "error";
type BallotBillsState = "idle" | "loading" | "ready" | "error";

interface ProfileFormProps {
  onViewDelegation?: (stateAbbr: string, district: number) => void;
}

export function ProfileForm({ onViewDelegation }: ProfileFormProps) {
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [mode, setMode] = useState<Mode>("wizard");
  const [stepIndex, setStepIndex] = useState(0);
  const [profileId, setProfileId] = useState<string | null>(null);
  const [form, setForm] = useState<UserProfileWrite>(EMPTY_FORM);
  const [topics, setTopics] = useState<string[]>([]);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [districtState, setDistrictState] = useState<DistrictState>("idle");
  const [district, setDistrict] = useState<DistrictResult | null>(null);
  const [districtError, setDistrictError] = useState<string | null>(null);
  const [ballotBills, setBallotBills] = useState<Bill[]>([]);
  const [ballotBillsState, setBallotBillsState] = useState<BallotBillsState>("idle");

  useEffect(() => {
    if (mode !== "review" || districtState !== "ready" || !district) return;

    let cancelled = false;
    setBallotBillsState("loading");

    fetchBills(
      { state: district.state_abbr, district: Number(district.district_number) },
      { limit: BILLS_PAGE_SIZE },
    )
      .then((bills) => {
        if (cancelled) return;
        setBallotBills(bills);
        setBallotBillsState("ready");
      })
      .catch(() => {
        if (cancelled) return;
        setBallotBillsState("error");
      });

    return () => {
      cancelled = true;
    };
  }, [mode, districtState, district]);

  async function resolveDistrict(zipCode: string) {
    setDistrictState("loading");
    setDistrictError(null);
    try {
      const result = await fetchDistrict(zipCode);
      setDistrict(result);
      setDistrictState("ready");
    } catch (error: unknown) {
      setDistrictError(error instanceof ApiError ? error.message : "Unexpected error");
      setDistrictState("error");
    }
  }

  useEffect(() => {
    let cancelled = false;

    async function load() {
      const availableTopics = await fetchTopics().catch(() => []);
      if (cancelled) return;
      setTopics(availableTopics);

      const storedId = getStoredProfileId();
      if (storedId) {
        try {
          const profile = await fetchProfile(storedId);
          if (cancelled) return;
          setProfileId(profile.id);
          setForm({
            zip_code: profile.zip_code,
            income_range: profile.income_range,
            filing_status: profile.filing_status,
            student_status: profile.student_status,
            loan_status: profile.loan_status,
            topic_interests: profile.topic_interests,
          });
          setMode("review");
          void resolveDistrict(profile.zip_code);
        } catch {
          // Stale/invalid id (e.g. the backend DB was reset) — start fresh.
          clearStoredProfileId();
        }
      }
      if (!cancelled) setLoadState("ready");
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  function goNext() {
    setStepIndex((i) => Math.min(i + 1, STEPS.length - 1));
  }

  function goBack() {
    setStepIndex((i) => Math.max(i - 1, 0));
  }

  function selectSingleChoice<K extends keyof UserProfileWrite>(key: K, value: UserProfileWrite[K]) {
    setForm((prev) => ({ ...prev, [key]: value }));
    goNext();
  }

  function toggleTopic(topic: string) {
    setForm((prev) => ({
      ...prev,
      topic_interests: prev.topic_interests.includes(topic)
        ? prev.topic_interests.filter((t) => t !== topic)
        : [...prev.topic_interests, topic],
    }));
  }

  function startEditing() {
    setMode("wizard");
    setStepIndex(0);
  }

  async function handleFinish() {
    setSaveState("saving");
    setErrorMessage(null);
    try {
      const saved = profileId ? await updateProfile(profileId, form) : await createProfile(form);
      storeProfileId(saved.id);
      setProfileId(saved.id);
      setSaveState("idle");
      setMode("review");
      void resolveDistrict(saved.zip_code);
    } catch (error: unknown) {
      setErrorMessage(error instanceof ApiError ? error.message : "Unexpected error");
      setSaveState("error");
    }
  }

  if (loadState === "loading") {
    return (
      <div className="bill-browser__panel">
        <span className="bill-browser__spinner" aria-hidden="true" />
        Loading your ballot…
      </div>
    );
  }

  if (mode === "review") {
    return (
      <>
        <div className="profile-page">
          <div className="profile-review">
            <div className="profile-review__header">
              <h2>Your ballot</h2>
              <button type="button" className="bill-summary__toggle" onClick={startEditing}>
                Edit
              </button>
            </div>

            <dl className="profile-review__list">
              <div className="profile-review__row">
                <dt>ZIP code</dt>
                <dd>{form.zip_code}</dd>
              </div>
              <div className="profile-review__row">
                <dt>Income range</dt>
                <dd>{INCOME_RANGE_LABELS[form.income_range]}</dd>
              </div>
              <div className="profile-review__row">
                <dt>Filing status</dt>
                <dd>{FILING_STATUS_LABELS[form.filing_status]}</dd>
              </div>
              <div className="profile-review__row">
                <dt>Student status</dt>
                <dd>{STUDENT_STATUS_LABELS[form.student_status]}</dd>
              </div>
              <div className="profile-review__row">
                <dt>Student loans</dt>
                <dd>{LOAN_STATUS_LABELS[form.loan_status]}</dd>
              </div>
              <div className="profile-review__row">
                <dt>Topics you care about</dt>
                <dd>
                  {form.topic_interests.length > 0
                    ? form.topic_interests.join(", ")
                    : "None selected"}
                </dd>
              </div>
            </dl>
          </div>

          <aside className="profile-aside">
            <div className="profile-aside__card profile-aside__card--district">
              <h2>Your representation</h2>

              {districtState === "loading" && (
                <p className="profile-aside__hint">
                  <span className="bill-browser__spinner" aria-hidden="true" />
                  Looking up your district…
                </p>
              )}

              {districtState === "error" && districtError && (
                <p className="profile-aside__hint profile-aside__hint--error">
                  Couldn't resolve your district: {districtError}
                </p>
              )}

              {districtState === "ready" && district && (
                <>
                  <p className="profile-aside__district-label">
                    {district.state_name}
                    {district.district_number === "00"
                      ? " — at-large district"
                      : ` — ${district.district_label}`}
                  </p>
                  {onViewDelegation && (
                    <button
                      type="button"
                      className="bill-summary__toggle"
                      onClick={() =>
                        onViewDelegation(district.state_abbr, Number(district.district_number))
                      }
                    >
                      View bills from my delegation
                    </button>
                  )}
                </>
              )}
            </div>
          </aside>
        </div>

        {districtState === "ready" && district && (
          <section className="ballot-impact">
            <h2 className="ballot-impact__title">
              If these bills become law, here's what they could mean for your salary and finances
            </h2>
            <p className="ballot-impact__subtitle">
              Every bill from your delegation — {district.state_name}
              {district.district_number === "00" ? "" : `, ${district.district_label}`} — checked
              against your ballot profile.
            </p>

            {ballotBillsState === "loading" && (
              <p className="bill-browser__panel">
                <span className="bill-browser__spinner" aria-hidden="true" />
                Loading bills from your delegation…
              </p>
            )}

            {ballotBillsState === "error" && (
              <p className="bill-browser__panel bill-browser__panel--error">
                Couldn't load bills for your delegation.
              </p>
            )}

            {ballotBillsState === "ready" && ballotBills.length === 0 && (
              <p className="bill-browser__panel">No synced bills from your delegation yet.</p>
            )}

            {ballotBillsState === "ready" && ballotBills.length > 0 && (
              <div className="ballot-impact__list">
                {ballotBills.map((bill) => (
                  <article key={bill.id} className="ballot-impact__item">
                    <div className="ballot-impact__item-top">
                      <span className="bill-card__call-number">{billCallNumber(bill)}</span>
                      {bill.policy_area && (
                        <span className={`tag tag-hue-${hueForTopic(bill.policy_area)}`}>
                          {bill.policy_area}
                        </span>
                      )}
                    </div>
                    <h3 className="ballot-impact__item-title">{bill.title}</h3>
                    <HouseholdImpactPanel bill={bill} />
                  </article>
                ))}
              </div>
            )}
          </section>
        )}
      </>
    );
  }

  const step: StepKey = STEPS[stepIndex];

  return (
    <div className="profile-page profile-page--single">
      <div className="poll">
        <div className="poll__progress-track" aria-hidden="true">
          <div
            className="poll__progress-fill"
            style={{ width: `${((stepIndex + 1) / STEPS.length) * 100}%` }}
          />
        </div>
        <p className="poll__step-count">
          Question {stepIndex + 1} of {STEPS.length}
        </p>

        {step === "zip" && (
          <div className="poll__question-block">
            <h2 className="poll__question">What's your ZIP code?</h2>
            <input
              className="poll__zip-input"
              type="text"
              inputMode="numeric"
              pattern="\d{5}"
              maxLength={5}
              placeholder="94105"
              autoFocus
              value={form.zip_code}
              onChange={(e) => setForm({ ...form, zip_code: e.target.value })}
            />
            <div className="poll__nav">
              <button
                type="button"
                className="bill-summary__toggle"
                disabled={!/^\d{5}$/.test(form.zip_code)}
                onClick={goNext}
              >
                Next
              </button>
            </div>
          </div>
        )}

        {step === "income" && (
          <div className="poll__question-block">
            <h2 className="poll__question">What's your household income range?</h2>
            <div className="poll__options">
              {Object.entries(INCOME_RANGE_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.income_range === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("income_range", value as IncomeRange)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "filing" && (
          <div className="poll__question-block">
            <h2 className="poll__question">What's your tax filing status?</h2>
            <div className="poll__options">
              {Object.entries(FILING_STATUS_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.filing_status === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("filing_status", value as FilingStatus)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "student" && (
          <div className="poll__question-block">
            <h2 className="poll__question">Are you currently a student?</h2>
            <div className="poll__options">
              {Object.entries(STUDENT_STATUS_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.student_status === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("student_status", value as StudentStatus)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "loans" && (
          <div className="poll__question-block">
            <h2 className="poll__question">Do you have student loans?</h2>
            <div className="poll__options">
              {Object.entries(LOAN_STATUS_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.loan_status === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("loan_status", value as LoanStatus)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "topics" && (
          <div className="poll__question-block">
            <h2 className="poll__question">What topics do you care about?</h2>
            {topics.length === 0 && (
              <p className="profile-form__topics-empty">
                No topics available yet — sync some bills first.
              </p>
            )}
            <div className="poll__options poll__options--multi">
              {topics.map((topic) => (
                <button
                  key={topic}
                  type="button"
                  className={`poll__option ${form.topic_interests.includes(topic) ? "poll__option--selected" : ""}`}
                  onClick={() => toggleTopic(topic)}
                >
                  {topic}
                </button>
              ))}
            </div>
            <div className="poll__nav">
              <button
                type="button"
                className="bill-summary__toggle"
                disabled={saveState === "saving"}
                onClick={handleFinish}
              >
                {saveState === "saving" ? "Saving…" : "Update my ballot"}
              </button>
            </div>
            {saveState === "error" && errorMessage && (
              <p className="profile-form__status profile-form__status--error">{errorMessage}</p>
            )}
          </div>
        )}

        {stepIndex > 0 && (
          <button type="button" className="poll__back" onClick={goBack}>
            ← Back
          </button>
        )}
      </div>

      <p className="poll__privacy-note">
        This isn't shared with anyone — it's saved locally in your browser and used only to
        localize bills to your district and estimate how they might affect you.
      </p>
    </div>
  );
}
