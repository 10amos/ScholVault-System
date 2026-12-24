"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { useAuth } from "@/features/authentication/hooks/useAuth";
import {
  getAvailableSchools,
  selectActiveSchool,
  type SchoolOption,
} from "@/features/authentication/services/auth";

export function PortalSessionControls() {
  const { user, logout, reload } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [platformSchools, setPlatformSchools] = useState<SchoolOption[]>([]);
  const [loadingSchools, setLoadingSchools] = useState(true);

  useEffect(() => {
    if (!user?.is_superuser) {
      return;
    }

    let active = true;
    void getAvailableSchools()
      .then((availableSchools) => {
        if (active) {
          setPlatformSchools(availableSchools);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof Error
              ? caught.message
              : "Unable to load schools.",
          );
        }
      })
      .finally(() => {
        if (active) {
          setLoadingSchools(false);
        }
      });

    return () => {
      active = false;
    };
  }, [user?.is_superuser]);

  async function handleSchoolChange(schoolId: string) {
    setError(null);
    try {
      await selectActiveSchool(schoolId);
      await reload();
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Unable to switch school.",
      );
    }
  }

  async function handleLogout() {
    try {
      await logout();
      router.replace("/login");
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Unable to sign out.",
      );
    }
  }

  if (!user) {
    return null;
  }

  const schools = [
    ...new Map(
      user.memberships
        .filter((membership) => membership.is_active)
        .map((membership) => [membership.school, membership.school_name]),
    ),
  ].map(([id, name]) => ({ id, name }));
  const schoolOptions = user.is_superuser ? platformSchools : schools;
  const showSchoolSelector = user.is_superuser || schools.length > 1;

  return (
    <div className="flex flex-wrap items-center gap-3">
      {showSchoolSelector && (
        <label className="flex items-center gap-2 text-sm text-slate-600">
          <span className="sr-only">Active school</span>
          <select
            aria-label="Active school"
            className="max-w-48 rounded-md border border-slate-300 bg-white px-2 py-1.5 disabled:cursor-wait disabled:opacity-60"
            disabled={
              user.is_superuser &&
              (loadingSchools || schoolOptions.length === 0)
            }
            onChange={(event) => void handleSchoolChange(event.target.value)}
            value={user.active_school?.id ?? ""}
          >
            <option value="">
              {loadingSchools
                ? "Loading schools…"
                : schoolOptions.length === 0
                  ? "No schools available"
                  : "Choose school"}
            </option>
            {schoolOptions.map((school) => (
              <option key={school.id} value={school.id}>
                {school.name}
              </option>
            ))}
          </select>
        </label>
      )}
      <span className="text-sm text-slate-600">{user.email}</span>
      <button
        className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium hover:bg-slate-100"
        onClick={() => void handleLogout()}
        type="button"
      >
        Sign out
      </button>
      {error && (
        <p className="w-full text-right text-xs text-red-700" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
