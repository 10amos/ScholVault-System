"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Image from "next/image";

import { API_BASE_URL, ApiError, apiRequest } from "@/services/api";

type UserProfile = {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  phone_number: string;
  profile_photo: string | null;
  email_verified: boolean;
  is_active: boolean;
  is_superuser: boolean;
  active_school: { id: string; name: string } | null;
  roles: string[];
};

type ProfileFormValues = Pick<
  UserProfile,
  "first_name" | "last_name" | "phone_number"
>;

const emptyProfile: ProfileFormValues = {
  first_name: "",
  last_name: "",
  phone_number: "",
};

function profilePhotoUrl(path: string | null) {
  if (!path) return null;
  return new URL(path, API_BASE_URL).toString();
}

function formatRole(role: string) {
  return role
    .toLowerCase()
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function ParentProfileForm() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [form, setForm] = useState<ProfileFormValues>(emptyProfile);
  const [photo, setPhoto] = useState<File | null>(null);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [reload, setReload] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const photoInput = useRef<HTMLInputElement>(null);
  const photoPreviewUrl = useRef<string | null>(null);

  useEffect(() => {
    let active = true;
    void apiRequest<UserProfile>("/auth/me/")
      .then((data) => {
        if (active) {
          setProfile(data);
          setForm({
            first_name: data.first_name ?? "",
            last_name: data.last_name ?? "",
            phone_number: data.phone_number ?? "",
          });
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load your profile.",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [reload]);

  useEffect(
    () => () => {
      if (photoPreviewUrl.current) URL.revokeObjectURL(photoPreviewUrl.current);
    },
    [],
  );

  function selectPhoto(file: File | null) {
    if (photoPreviewUrl.current) {
      URL.revokeObjectURL(photoPreviewUrl.current);
    }
    photoPreviewUrl.current = file ? URL.createObjectURL(file) : null;
    setPhotoPreview(photoPreviewUrl.current);
    setPhoto(file);
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);

    try {
      const body = new FormData();
      body.append("first_name", form.first_name.trim());
      body.append("last_name", form.last_name.trim());
      body.append("phone_number", form.phone_number.trim());
      if (photo) body.append("profile_photo", photo);

      const updated = await apiRequest<UserProfile>("/auth/me/", {
        method: "PATCH",
        body,
      });
      setProfile(updated);
      setForm({
        first_name: updated.first_name ?? "",
        last_name: updated.last_name ?? "",
        phone_number: updated.phone_number ?? "",
      });
      selectPhoto(null);
      if (photoInput.current) photoInput.current.value = "";
      setMessage("Your profile has been updated.");
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to save your profile.",
      );
    } finally {
      setSaving(false);
    }
  }

  function discardChanges() {
    if (!profile) return;
    setForm({
      first_name: profile.first_name ?? "",
      last_name: profile.last_name ?? "",
      phone_number: profile.phone_number ?? "",
    });
    selectPhoto(null);
    if (photoInput.current) photoInput.current.value = "";
    setError(null);
    setMessage(null);
  }

  if (loading) {
    return (
      <p className="text-sm text-slate-600" role="status">
        Loading your profile…
      </p>
    );
  }

  if (!profile) {
    return (
      <section className="space-y-4">
        <h1 className="text-3xl font-semibold tracking-tight text-slate-950">
          My profile
        </h1>
        <p
          className="rounded-lg bg-red-50 p-4 text-sm text-red-800"
          role="alert"
        >
          {error ?? "Unable to load your profile."}
        </p>
        <button
          className="rounded-md border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          onClick={() => {
            setLoading(true);
            setReload((current) => current + 1);
          }}
          type="button"
        >
          Retry
        </button>
      </section>
    );
  }

  const savedPhotoUrl = profilePhotoUrl(profile.profile_photo);
  const initials =
    `${profile.first_name.charAt(0)}${profile.last_name.charAt(0)}`.toUpperCase() ||
    "P";
  const hasChanges =
    form.first_name !== profile.first_name ||
    form.last_name !== profile.last_name ||
    form.phone_number !== profile.phone_number ||
    photo !== null;
  const roles = profile.roles.map(formatRole).join(", ");
  const accountType = profile.is_superuser
    ? "Platform administrator"
    : roles || "Parent";

  return (
    <section className="space-y-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          Account settings
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          My profile
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-slate-600">
          Update your personal details and profile photo. Your email address and
          account access are managed separately.
        </p>
      </header>

      {error && (
        <p
          className="rounded-lg bg-red-50 p-4 text-sm text-red-800"
          role="alert"
        >
          {error}
        </p>
      )}
      {message && (
        <p
          className="rounded-lg bg-emerald-50 p-4 text-sm text-emerald-800"
          role="status"
        >
          {message}
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(18rem,0.8fr)]">
        <form
          className="space-y-5 rounded-xl border border-slate-200 bg-white p-5 sm:p-6"
          onSubmit={(event) => void save(event)}
        >
          <div>
            <h2 className="text-lg font-semibold text-slate-950">
              Personal information
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Keep your contact details up to date.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4 border-b border-slate-100 pb-5">
            <div className="flex size-16 shrink-0 items-center justify-center overflow-hidden rounded-full bg-blue-100 text-lg font-semibold text-blue-800">
              {photoPreview || savedPhotoUrl ? (
                <Image
                  alt="Profile"
                  className="size-full object-cover"
                  height={64}
                  src={photoPreview ?? savedPhotoUrl ?? ""}
                  unoptimized
                  width={64}
                />
              ) : (
                initials
              )}
            </div>
            <label className="grid gap-1 text-sm font-medium text-slate-700">
              Profile photo
              <input
                accept="image/*"
                className="max-w-full text-sm font-normal file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:font-medium file:text-slate-700 hover:file:bg-slate-200"
                onChange={(event) =>
                  selectPhoto(event.currentTarget.files?.[0] ?? null)
                }
                ref={photoInput}
                type="file"
              />
            </label>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <label
              className="grid gap-1.5 text-sm font-medium text-slate-700"
              htmlFor="profile-first-name"
            >
              First name
              <input
                autoComplete="given-name"
                className="rounded-md border border-slate-300 px-3 py-2 font-normal focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
                id="profile-first-name"
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    first_name: event.target.value,
                  }))
                }
                required
                value={form.first_name}
              />
            </label>
            <label
              className="grid gap-1.5 text-sm font-medium text-slate-700"
              htmlFor="profile-last-name"
            >
              Last name
              <input
                autoComplete="family-name"
                className="rounded-md border border-slate-300 px-3 py-2 font-normal focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
                id="profile-last-name"
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    last_name: event.target.value,
                  }))
                }
                required
                value={form.last_name}
              />
            </label>
            <label
              className="grid gap-1.5 text-sm font-medium text-slate-700 sm:col-span-2"
              htmlFor="profile-email"
            >
              Email address
              <input
                autoComplete="email"
                className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 font-normal text-slate-600"
                id="profile-email"
                readOnly
                value={profile.email}
              />
              <span className="text-xs font-normal text-slate-500">
                {profile.email_verified
                  ? "Verified email"
                  : "Email not verified"}
              </span>
            </label>
            <label
              className="grid gap-1.5 text-sm font-medium text-slate-700 sm:col-span-2"
              htmlFor="profile-phone-number"
            >
              Phone number
              <input
                autoComplete="tel"
                className="rounded-md border border-slate-300 px-3 py-2 font-normal focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
                id="profile-phone-number"
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    phone_number: event.target.value,
                  }))
                }
                type="tel"
                value={form.phone_number}
              />
            </label>
          </div>

          <div className="flex flex-wrap gap-3 border-t border-slate-100 pt-5">
            <button
              className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={saving || !hasChanges}
              type="submit"
            >
              {saving ? "Saving…" : "Save changes"}
            </button>
            <button
              className="rounded-md border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={saving || !hasChanges}
              onClick={discardChanges}
              type="button"
            >
              Discard changes
            </button>
          </div>
        </form>

        <aside className="h-fit space-y-4 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
          <div>
            <h2 className="text-lg font-semibold text-slate-950">
              Account details
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Your school access and account status.
            </p>
          </div>
          <dl className="divide-y divide-slate-100">
            <div className="py-3">
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Account type
              </dt>
              <dd className="mt-1 text-sm text-slate-900">{accountType}</dd>
            </div>
            <div className="py-3">
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                School
              </dt>
              <dd className="mt-1 text-sm text-slate-900">
                {profile.active_school?.name ?? "No active school"}
              </dd>
            </div>
            <div className="py-3">
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Account status
              </dt>
              <dd className="mt-1 text-sm text-slate-900">
                {profile.is_active ? "Active" : "Inactive"}
              </dd>
            </div>
          </dl>
        </aside>
      </div>
    </section>
  );
}
