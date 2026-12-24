"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";

import { useAuth } from "@/features/authentication/hooks/useAuth";
import {
  getAvailableSchools,
  selectActiveSchool,
  type SchoolOption,
} from "@/features/authentication/services/auth";
import type { SchoolMembership } from "@/features/authentication/types/auth";

type ProtectedPortalProps = {
  allowedRoles: SchoolMembership["role"][];
  children: ReactNode;
  requirePlatformAdmin?: boolean;
};

export function ProtectedPortal({
  allowedRoles,
  children,
  requirePlatformAdmin = false,
}: ProtectedPortalProps) {
  const { user, loading, error, reload } = useAuth();
  const router = useRouter();
  const [selecting, setSelecting] = useState(false);
  const [selectionError, setSelectionError] = useState<string | null>(null);
  const [platformSchools, setPlatformSchools] = useState<SchoolOption[]>([]);
  const [loadingPlatformSchools, setLoadingPlatformSchools] = useState(true);

  const schools = useMemo(() => {
    const uniqueSchools = new Map<string, SchoolMembership["school_name"]>();
    for (const membership of user?.memberships ?? []) {
      if (membership.is_active) {
        uniqueSchools.set(membership.school, membership.school_name);
      }
    }
    return [...uniqueSchools].map(([id, name]) => ({ id, name }));
  }, [user?.memberships]);

  useEffect(() => {
    if (requirePlatformAdmin || !user?.is_superuser || user.active_school) {
      return;
    }

    let active = true;
    void getAvailableSchools()
      .then((availableSchools) => {
        if (active) {
          setPlatformSchools(availableSchools);
          setSelectionError(null);
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setSelectionError(
            caught instanceof Error
              ? caught.message
              : "Unable to load schools.",
          );
        }
      })
      .finally(() => {
        if (active) {
          setLoadingPlatformSchools(false);
        }
      });

    return () => {
      active = false;
    };
  }, [requirePlatformAdmin, user?.active_school, user?.is_superuser]);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
      return;
    }
    if (user && requirePlatformAdmin && !user.is_superuser) {
      router.replace("/unauthorized");
      return;
    }
    if (
      user &&
      !requirePlatformAdmin &&
      !user.is_superuser &&
      user.active_school &&
      !user.roles.some((role) => allowedRoles.includes(role))
    ) {
      router.replace("/unauthorized");
    }
  }, [allowedRoles, loading, requirePlatformAdmin, router, user]);

  async function handleSelectSchool(schoolId: string) {
    setSelecting(true);
    setSelectionError(null);
    try {
      await selectActiveSchool(schoolId);
      await reload();
    } catch (caught) {
      setSelectionError(
        caught instanceof Error ? caught.message : "Unable to select school.",
      );
    } finally {
      setSelecting(false);
    }
  }

  if (loading) {
    return <p className="p-8 text-slate-600">Restoring your secure session…</p>;
  }
  if (error) {
    return (
      <section className="p-8" role="alert">
        <p>{error}</p>
        <button
          className="mt-3 rounded-md bg-slate-900 px-4 py-2 text-white"
          onClick={() => void reload()}
          type="button"
        >
          Try again
        </button>
      </section>
    );
  }
  if (!user) {
    return <p className="p-8 text-slate-600">Redirecting to sign in…</p>;
  }
  if (requirePlatformAdmin && !user.is_superuser) {
    return <p className="p-8 text-slate-600">Redirecting…</p>;
  }
  if (!requirePlatformAdmin && user.is_superuser && !user.active_school) {
    return (
      <main className="mx-auto max-w-xl p-8">
        <h1 className="text-2xl font-semibold">Choose a school</h1>
        <p className="mt-2 text-slate-600">
          Select the school you want to manage. School records will be created
          only for the selected school.
        </p>
        {selectionError && (
          <p className="mt-4 text-sm text-red-700" role="alert">
            {selectionError}
          </p>
        )}
        {platformSchools.length > 0 && (
          <>
            <label
              className="mt-6 block text-sm font-medium"
              htmlFor="active-school"
            >
              School
            </label>
            <select
              className="mt-2 w-full rounded-md border border-slate-300 bg-white p-3"
              disabled={selecting || loadingPlatformSchools}
              id="active-school"
              onChange={(event) => void handleSelectSchool(event.target.value)}
              value=""
            >
              <option disabled value="">
                Select a school
              </option>
              {platformSchools.map((school) => (
                <option key={school.id} value={school.id}>
                  {school.name}
                </option>
              ))}
            </select>
          </>
        )}
        {loadingPlatformSchools && (
          <p className="mt-3 text-sm text-slate-600">Loading schools…</p>
        )}
        {!loadingPlatformSchools &&
          !selectionError &&
          platformSchools.length === 0 && (
            <p className="mt-4 text-sm text-slate-600">
              No schools are available to manage yet.
            </p>
          )}
        {selecting && <p className="mt-3 text-sm">Switching school…</p>}
      </main>
    );
  }
  if (!user.is_superuser && !user.active_school && schools.length > 0) {
    return (
      <main className="mx-auto max-w-xl p-8">
        <h1 className="text-2xl font-semibold">Choose a school</h1>
        <p className="mt-2 text-slate-600">
          Select an active membership to continue to this portal.
        </p>
        {selectionError && (
          <p className="mt-4 text-sm text-red-700" role="alert">
            {selectionError}
          </p>
        )}
        <label
          className="mt-6 block text-sm font-medium"
          htmlFor="active-school"
        >
          School
        </label>
        <select
          className="mt-2 w-full rounded-md border border-slate-300 bg-white p-3"
          disabled={selecting}
          id="active-school"
          onChange={(event) => void handleSelectSchool(event.target.value)}
          value=""
        >
          <option disabled value="">
            Select a school
          </option>
          {schools.map((school) => (
            <option key={school.id} value={school.id}>
              {school.name}
            </option>
          ))}
        </select>
        {selecting && <p className="mt-3 text-sm">Switching school…</p>}
      </main>
    );
  }
  if (
    !requirePlatformAdmin &&
    !user.is_superuser &&
    user.active_school &&
    !user.roles.some((role) => allowedRoles.includes(role))
  ) {
    return <p className="p-8 text-slate-600">Redirecting…</p>;
  }
  if (!user.is_superuser && schools.length === 0) {
    return (
      <main className="p-8" role="alert">
        <h1 className="text-2xl font-semibold">No active school membership</h1>
        <p className="mt-2 text-slate-600">
          Contact your school administrator for access.
        </p>
      </main>
    );
  }
  return <>{children}</>;
}

export function portalPathForUser(
  user: Pick<AuthUserLike, "is_superuser" | "memberships">,
) {
  if (user.is_superuser) {
    return "/super-admin/dashboard";
  }
  const roles = new Set(user.memberships.map((membership) => membership.role));
  if (roles.has("SCHOOL_ADMIN") || roles.has("SUPER_ADMIN")) {
    return "/admin/dashboard";
  }
  if (roles.has("SCHOOL_ACCOUNTANT")) {
    return "/accountant/dashboard";
  }
  if (roles.has("TEACHER")) {
    return "/teacher/dashboard";
  }
  return "/parent/dashboard";
}

type AuthUserLike = {
  is_superuser: boolean;
  memberships: SchoolMembership[];
};
