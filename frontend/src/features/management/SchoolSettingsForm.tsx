"use client";

import { useEffect, useState, type FormEvent } from "react";

import { ApiError, apiRequest } from "@/services/api";

type SchoolProfile = {
  name: string;
  email: string;
  phone_number: string;
  address: string;
  city: string;
  state: string;
  country: string;
};

type SchoolProfileResponse = Partial<{
  [Field in keyof SchoolProfile]: string | null;
}>;

type SchoolSettings = {
  currency: string;
  timezone: string;
  payment_grace_period: number;
  invoice_number_prefix: string;
  invoice_due_days: number;
  admission_number_prefix: string;
  auto_generate_admission_numbers: boolean;
};

const initialProfile: SchoolProfile = {
  name: "",
  email: "",
  phone_number: "",
  address: "",
  city: "",
  state: "",
  country: "",
};

const initialSettings: SchoolSettings = {
  currency: "NGN",
  timezone: "Africa/Lagos",
  payment_grace_period: 0,
  invoice_number_prefix: "INV",
  invoice_due_days: 14,
  admission_number_prefix: "",
  auto_generate_admission_numbers: true,
};

function normalizeProfile(profile: SchoolProfileResponse): SchoolProfile {
  return {
    name: profile.name ?? "",
    email: profile.email ?? "",
    phone_number: profile.phone_number ?? "",
    address: profile.address ?? "",
    city: profile.city ?? "",
    state: profile.state ?? "",
    country: profile.country ?? "",
  };
}

export function SchoolSettingsForm() {
  const [profile, setProfile] = useState(initialProfile);
  const [settings, setSettings] = useState(initialSettings);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [logo, setLogo] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void Promise.all([
      apiRequest<SchoolProfileResponse>("/schools/profile/"),
      apiRequest<SchoolSettings>("/schools/settings/"),
    ])
      .then(([school, schoolSettings]) => {
        if (active) {
          setProfile(normalizeProfile(school));
          setSettings(schoolSettings);
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load school settings.",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const profileBody = new FormData();
      Object.entries(profile).forEach(([key, value]) =>
        profileBody.append(key, value),
      );
      if (logo) profileBody.append("logo", logo);
      const profilePayload = logo ? profileBody : JSON.stringify(profile);
      await apiRequest("/schools/profile/", {
        method: "PATCH",
        body: profilePayload,
      });
      await apiRequest("/schools/settings/", {
        method: "PATCH",
        body: JSON.stringify(settings),
      });
      setMessage("School profile and settings saved.");
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to save school settings.",
      );
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <p role="status">Loading school settings…</p>;

  return (
    <form className="space-y-6" onSubmit={save}>
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          Administration
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          School settings
        </h1>
      </header>
      {error && (
        <p className="rounded-md bg-red-50 p-3 text-red-800" role="alert">
          {error}
        </p>
      )}
      {message && (
        <p
          className="rounded-md bg-emerald-50 p-3 text-emerald-800"
          role="status"
        >
          {message}
        </p>
      )}
      <fieldset className="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 sm:grid-cols-2">
        <legend className="px-2 font-semibold">School profile</legend>
        {Object.keys(profile).map((field) => (
          <label className="grid gap-1 text-sm font-medium" key={field}>
            {field.replaceAll("_", " ")}
            <input
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
              value={profile[field as keyof SchoolProfile]}
              onChange={(event) =>
                setProfile((current) => ({
                  ...current,
                  [field]: event.target.value,
                }))
              }
            />
          </label>
        ))}
        <label className="grid gap-1 text-sm font-medium">
          School logo
          <input
            accept="image/*"
            onChange={(event) => setLogo(event.target.files?.[0] ?? null)}
            type="file"
          />
        </label>
      </fieldset>
      <fieldset className="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 sm:grid-cols-2">
        <legend className="px-2 font-semibold">Operational settings</legend>
        {(
          [
            "currency",
            "timezone",
            "payment_grace_period",
            "invoice_number_prefix",
            "invoice_due_days",
            "admission_number_prefix",
          ] as const
        ).map((field) => (
          <label className="grid gap-1 text-sm font-medium" key={field}>
            {field.replaceAll("_", " ")}
            <input
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
              type={
                field.includes("days") || field.includes("period")
                  ? "number"
                  : "text"
              }
              value={settings[field]}
              onChange={(event) =>
                setSettings((current) => ({
                  ...current,
                  [field]:
                    field.includes("days") || field.includes("period")
                      ? Number(event.target.value)
                      : event.target.value,
                }))
              }
            />
          </label>
        ))}
        <label className="flex items-center gap-2 text-sm font-medium">
          <input
            checked={settings.auto_generate_admission_numbers}
            onChange={(event) =>
              setSettings((current) => ({
                ...current,
                auto_generate_admission_numbers: event.target.checked,
              }))
            }
            type="checkbox"
          />
          Automatically generate admission numbers
        </label>
      </fieldset>
      <button
        className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
        disabled={saving}
        type="submit"
      >
        {saving ? "Saving…" : "Save settings"}
      </button>
    </form>
  );
}
