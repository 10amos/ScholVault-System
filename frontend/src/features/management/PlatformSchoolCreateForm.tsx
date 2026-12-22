"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { ApiError } from "@/services/api";
import {
  createPlatformSchool,
  type NewPlatformSchool,
  type PlatformSchool,
} from "@/services/platform";

const initialSchool: NewPlatformSchool = {
  name: "",
  school_code: "",
  email: "",
  phone_number: "",
  address: "",
  city: "",
  state: "",
  country: "Nigeria",
};

const optionalFields: Array<{
  key: keyof Omit<NewPlatformSchool, "name" | "school_code">;
  label: string;
  type: "email" | "tel" | "text";
}> = [
  { key: "email", label: "School email", type: "email" },
  { key: "phone_number", label: "Phone number", type: "tel" },
  { key: "city", label: "City", type: "text" },
  { key: "state", label: "State", type: "text" },
  { key: "country", label: "Country", type: "text" },
];

export function PlatformSchoolCreateForm() {
  const [school, setSchool] = useState(initialSchool);
  const [createdSchool, setCreatedSchool] = useState<PlatformSchool | null>(
    null,
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function updateField(key: keyof NewPlatformSchool, value: string) {
    setSchool((current) => ({ ...current, [key]: value }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setCreatedSchool(null);
    try {
      const created = await createPlatformSchool({
        ...school,
        name: school.name.trim(),
        school_code: school.school_code.trim().toUpperCase(),
      });
      setCreatedSchool(created);
      setSchool(initialSchool);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : caught instanceof Error
            ? caught.message
            : "Unable to create the school.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="mx-auto w-full max-w-3xl space-y-6">
      <header>
        <nav aria-label="Breadcrumb" className="text-sm text-sv-muted">
          Platform Admin <span aria-hidden="true">›</span>{" "}
          <Link className="hover:underline" href="/super-admin/schools">
            Schools &amp; tenants
          </Link>{" "}
          <span aria-hidden="true">›</span>{" "}
          <span className="text-sv-ink">Add school</span>
        </nav>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight text-sv-ink sm:text-3xl">
          Add a school
        </h1>
        <p className="mt-2 text-sm leading-6 text-sv-muted">
          Create a school tenant and its default NGN and Africa/Lagos settings.
          A school administrator can be invited separately after creation.
        </p>
      </header>

      <form
        className="space-y-5 rounded-2xl bg-white p-5 shadow-sm sm:p-7"
        onSubmit={(event) => void submit(event)}
      >
        {error && (
          <p
            className="rounded-lg bg-red-50 p-3 text-sm text-red-800"
            role="alert"
          >
            {error}
          </p>
        )}
        {createdSchool && (
          <div
            className="rounded-lg bg-emerald-50 p-4 text-sm text-emerald-900"
            role="status"
          >
            <p className="font-semibold">
              {createdSchool.name} was added successfully.
            </p>
            <p className="mt-1">
              School code: {createdSchool.school_code}. Default school settings
              are ready.
            </p>
            <Link
              className="mt-2 inline-flex font-medium underline"
              href="/super-admin/schools"
            >
              Return to the school directory
            </Link>
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <label
            className="grid gap-1.5 text-sm font-medium sm:col-span-2"
            htmlFor="school-name"
          >
            School name
            <input
              autoComplete="organization"
              className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
              id="school-name"
              maxLength={200}
              onChange={(event) => updateField("name", event.target.value)}
              required
              value={school.name}
            />
          </label>

          <label
            className="grid gap-1.5 text-sm font-medium"
            htmlFor="school-code"
          >
            School code
            <input
              autoCapitalize="characters"
              className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal uppercase outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
              id="school-code"
              maxLength={32}
              onChange={(event) =>
                updateField("school_code", event.target.value)
              }
              pattern="[A-Za-z0-9][A-Za-z0-9_-]*"
              required
              title="Start with a letter or number; use only letters, numbers, hyphens, and underscores."
              value={school.school_code}
            />
          </label>

          {optionalFields.map((field) => (
            <label
              className="grid gap-1.5 text-sm font-medium"
              htmlFor={`school-${field.key}`}
              key={field.key}
            >
              {field.label}
              <input
                autoComplete={
                  field.key === "email"
                    ? "email"
                    : field.key === "phone_number"
                      ? "tel"
                      : field.key === "state"
                        ? "address-level1"
                        : field.key === "country"
                          ? "country-name"
                          : "address-level2"
                }
                className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
                id={`school-${field.key}`}
                maxLength={
                  field.key === "email"
                    ? 254
                    : field.key === "phone_number"
                      ? 30
                      : 100
                }
                onChange={(event) => updateField(field.key, event.target.value)}
                type={field.type}
                value={school[field.key]}
              />
            </label>
          ))}

          <label
            className="grid gap-1.5 text-sm font-medium sm:col-span-2"
            htmlFor="school-address"
          >
            Street address
            <textarea
              className="min-h-24 rounded-lg bg-sv-wash px-3 py-2 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
              id="school-address"
              maxLength={255}
              onChange={(event) => updateField("address", event.target.value)}
              rows={3}
              value={school.address}
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-5">
          <button
            className="min-h-11 rounded-lg bg-sv-navy px-5 py-2.5 text-sm font-semibold text-white hover:opacity-90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue disabled:cursor-not-allowed disabled:opacity-60"
            disabled={saving}
            type="submit"
          >
            {saving ? "Creating school…" : "Create school"}
          </button>
          <Link
            className="min-h-11 rounded-lg px-4 py-2.5 text-sm font-medium text-sv-muted hover:bg-sv-canvas focus-visible:outline focus-visible:outline-2 focus-visible:outline-sv-blue"
            href="/super-admin/schools"
          >
            Cancel
          </Link>
        </div>
      </form>
    </section>
  );
}
