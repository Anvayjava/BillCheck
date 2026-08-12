import { useEffect, useState } from "react";
import { fetchTopics } from "../api/bills";
import { ApiError } from "../api/http";
import {
  clearStoredProfileId,
  createProfile,
  fetchProfile,
  getStoredProfileId,
  storeProfileId,
  updateProfile,
} from "../api/userProfile";
import {
  AGE_BRACKET_LABELS,
  COMMUTE_METHOD_LABELS,
  HOUSEHOLD_INCOME_BRACKET_LABELS,
  HOUSING_STATUS_LABELS,
  type AgeBracket,
  type CommuteMethod,
  type HousingStatus,
  type HouseholdIncomeBracket,
  type UserProfileWrite,
} from "../types/userProfile";

const EMPTY_FORM: UserProfileWrite = {
  zip_code: "",
  housing_status: "renter",
  commute_method: "transit",
  has_children: false,
  age_bracket: "25_34",
  household_income_bracket: "under_50k",
  topic_interests: [],
  about_me: "",
};

const STEPS = ["about", "zip", "housing", "commute", "children", "age", "income", "topics"] as const;
type StepKey = (typeof STEPS)[number];

type LoadState = "loading" | "ready";
type SaveState = "idle" | "saving" | "error";

interface ProfileFormProps {
  onComplete?: () => void;
}

export function ProfileForm({ onComplete }: ProfileFormProps) {
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [stepIndex, setStepIndex] = useState(0);
  const [profileId, setProfileId] = useState<string | null>(null);
  const [form, setForm] = useState<UserProfileWrite>(EMPTY_FORM);
  const [topics, setTopics] = useState<string[]>([]);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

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
            housing_status: profile.housing_status,
            commute_method: profile.commute_method,
            has_children: profile.has_children,
            age_bracket: profile.age_bracket,
            household_income_bracket: profile.household_income_bracket,
            topic_interests: profile.topic_interests,
            about_me: profile.about_me,
          });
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

  async function handleFinish() {
    setSaveState("saving");
    setErrorMessage(null);
    try {
      const saved = profileId ? await updateProfile(profileId, form) : await createProfile(form);
      storeProfileId(saved.id);
      setProfileId(saved.id);
      setSaveState("idle");
      onComplete?.();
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

        {step === "about" && (
          <div className="poll__question-block">
            <h2 className="poll__question">Tell us about yourself</h2>
            <p className="poll__question-hint">
              Share anything that helps us personalize your guide — your job, concerns, or goals.
              Totally optional.
            </p>
            <textarea
              className="poll__textarea"
              placeholder="e.g. I'm a teacher in Irvine, concerned about school funding and traffic on my commute. I rent an apartment and want to know how local taxes will affect me..."
              autoFocus
              rows={5}
              value={form.about_me}
              onChange={(e) => setForm({ ...form, about_me: e.target.value })}
            />
            <div className="poll__nav poll__nav--split">
              <button type="button" className="poll__skip" onClick={goNext}>
                Skip for now →
              </button>
              <button type="button" className="bill-summary__toggle" onClick={goNext}>
                Continue
              </button>
            </div>
          </div>
        )}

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

        {step === "housing" && (
          <div className="poll__question-block">
            <h2 className="poll__question">Do you rent or own your home?</h2>
            <div className="poll__options">
              {Object.entries(HOUSING_STATUS_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.housing_status === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("housing_status", value as HousingStatus)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "commute" && (
          <div className="poll__question-block">
            <h2 className="poll__question">How do you usually get around?</h2>
            <div className="poll__options">
              {Object.entries(COMMUTE_METHOD_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.commute_method === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("commute_method", value as CommuteMethod)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "children" && (
          <div className="poll__question-block">
            <h2 className="poll__question">Do you have children?</h2>
            <div className="poll__options">
              <button
                type="button"
                className={`poll__option ${form.has_children ? "poll__option--selected" : ""}`}
                onClick={() => selectSingleChoice("has_children", true)}
              >
                Yes
              </button>
              <button
                type="button"
                className={`poll__option ${!form.has_children ? "poll__option--selected" : ""}`}
                onClick={() => selectSingleChoice("has_children", false)}
              >
                No
              </button>
            </div>
          </div>
        )}

        {step === "age" && (
          <div className="poll__question-block">
            <h2 className="poll__question">What's your age bracket?</h2>
            <div className="poll__options">
              {Object.entries(AGE_BRACKET_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.age_bracket === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("age_bracket", value as AgeBracket)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "income" && (
          <div className="poll__question-block">
            <h2 className="poll__question">What's your household income range?</h2>
            <div className="poll__options">
              {Object.entries(HOUSEHOLD_INCOME_BRACKET_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.household_income_bracket === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("household_income_bracket", value as HouseholdIncomeBracket)}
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
