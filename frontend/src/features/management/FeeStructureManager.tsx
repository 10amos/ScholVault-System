"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { useAuth } from "@/features/authentication/hooks/useAuth";
import { ResourcePage } from "@/features/management/ResourcePage";
import type { ResourceField } from "@/features/management/ResourcePage";
import { ApiError, apiRequest } from "@/services/api";

type SessionOption = {
  id: string;
  name: string;
  start_date: string;
  end_date: string;
};

type TermOption = {
  id: string;
  name: string;
  academic_session: string;
  start_date: string;
  end_date: string;
};

type ClassOption = {
  id: string;
  name: string;
  level: number;
  is_active: boolean;
};

type CategoryOption = {
  id: string;
  name: string;
};

type ListResponse<T> = T[] | { results: T[] };

type LoadedOptions = {
  schoolId: string | null;
  reload: number;
  sessions: SessionOption[];
  terms: TermOption[];
  classes: ClassOption[];
  categories: CategoryOption[];
  error: string | null;
};

function getRecords<T>(response: ListResponse<T>) {
  return Array.isArray(response) ? response : response.results;
}

export function FeeStructureManager() {
  const { user } = useAuth();
  const activeSchoolId = user?.active_school?.id ?? null;
  const [reload, setReload] = useState(0);
  const [loadedOptions, setLoadedOptions] = useState<LoadedOptions>({
    schoolId: null,
    reload: -1,
    sessions: [],
    terms: [],
    classes: [],
    categories: [],
    error: null,
  });

  useEffect(() => {
    let active = true;
    void Promise.all([
      apiRequest<ListResponse<SessionOption>>("/academics/sessions/"),
      apiRequest<ListResponse<TermOption>>("/academics/terms/"),
      apiRequest<ListResponse<ClassOption>>("/academics/classes/"),
      apiRequest<ListResponse<CategoryOption>>("/fees/categories/?active=true"),
    ])
      .then(([sessions, terms, classes, categories]) => {
        if (active) {
          setLoadedOptions({
            schoolId: activeSchoolId,
            reload,
            sessions: getRecords(sessions),
            terms: getRecords(terms),
            classes: getRecords(classes),
            categories: getRecords(categories),
            error: null,
          });
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setLoadedOptions({
            schoolId: activeSchoolId,
            reload,
            sessions: [],
            terms: [],
            classes: [],
            categories: [],
            error:
              caught instanceof ApiError
                ? caught.message
                : "Unable to load fee structure options.",
          });
        }
      });

    return () => {
      active = false;
    };
  }, [activeSchoolId, reload]);

  const optionsAreCurrent =
    loadedOptions.schoolId === activeSchoolId &&
    loadedOptions.reload === reload;
  const loading = !optionsAreCurrent;
  const error = optionsAreCurrent ? loadedOptions.error : null;
  const sessions = loading || error ? [] : loadedOptions.sessions;
  const terms = loading || error ? [] : loadedOptions.terms;
  const classes =
    loading || error
      ? []
      : loadedOptions.classes.filter((schoolClass) => schoolClass.is_active);
  const categories = loading || error ? [] : loadedOptions.categories;
  const prerequisites = [
    ...(sessions.length
      ? []
      : [
          {
            label: "Create an academic session",
            href: "/admin/academics/sessions",
          },
        ]),
    ...(terms.length
      ? []
      : [{ label: "Create an academic term", href: "/admin/academics/terms" }]),
    ...(classes.length
      ? []
      : [{ label: "Create a class", href: "/admin/academics/classes" }]),
    ...(categories.length
      ? []
      : [{ label: "Create a fee category", href: "/admin/fees" }]),
  ];

  const fields: ResourceField[] = [
    {
      key: "academic_session",
      label: "Academic session",
      type: "select",
      required: true,
      placeholder: "Choose an academic session",
      options: sessions.map((session) => ({
        value: session.id,
        label: `${session.name} (${session.start_date} to ${session.end_date})`,
      })),
    },
    {
      key: "term",
      label: "Term",
      type: "select",
      required: true,
      dependsOn: "academic_session",
      placeholder: "Choose a term for the selected session",
      options: terms.map((term) => ({
        value: term.id,
        label: `${term.name} (${term.start_date} to ${term.end_date})`,
        parentValue: term.academic_session,
      })),
    },
    {
      key: "class_level",
      label: "Class",
      type: "select",
      required: true,
      placeholder: "Choose a class",
      options: classes.map((schoolClass) => ({
        value: schoolClass.id,
        label: `${schoolClass.name} (Level ${schoolClass.level})`,
      })),
    },
    {
      key: "fee_category",
      label: "Fee category",
      type: "select",
      required: true,
      placeholder: "Choose a fee category",
      options: categories.map((category) => ({
        value: category.id,
        label: category.name,
      })),
    },
    {
      key: "amount",
      label: "Amount (NGN)",
      type: "number",
      required: true,
      min: "0",
      step: "0.01",
      placeholder: "0.00",
    },
    {
      key: "effective_from",
      label: "Effective from",
      type: "date",
      required: true,
    },
  ];

  return (
    <div className="space-y-4">
      {loading && (
        <p
          className="rounded-lg bg-white p-4 text-sm text-slate-600"
          role="status"
        >
          Loading fee options for the active school…
        </p>
      )}
      {error && (
        <div
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-red-50 p-4 text-sm text-red-800"
          role="alert"
        >
          <span>{error}</span>
          <button
            className="rounded-md border border-red-200 px-3 py-1.5 font-medium hover:bg-red-100"
            onClick={() => setReload((current) => current + 1)}
            type="button"
          >
            Retry
          </button>
        </div>
      )}
      {!loading && !error && prerequisites.length > 0 && (
        <aside
          className="rounded-lg bg-blue-50 p-4 text-sm text-blue-950"
          role="note"
        >
          <p>Complete these active-school setup steps before adding a fee:</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {prerequisites.map((prerequisite) => (
              <li key={prerequisite.href}>
                <Link
                  className="font-medium underline"
                  href={prerequisite.href}
                >
                  {prerequisite.label}
                </Link>
              </li>
            ))}
          </ul>
        </aside>
      )}
      <ResourcePage
        key={`${activeSchoolId ?? "no-school"}:${reload}`}
        columns={[
          { key: "academic_session_name", label: "Session" },
          { key: "term_name", label: "Term" },
          { key: "class_level_name", label: "Class" },
          { key: "fee_category_name", label: "Category" },
          { key: "amount", label: "Amount (NGN)" },
          { key: "is_mandatory", label: "Mandatory" },
          { key: "effective_from", label: "Effective from" },
          { key: "effective_until", label: "Effective until" },
        ]}
        description="Choose the active school's session, term, class, and fee category. Amounts support two decimal places."
        endpoint="/fees/structures/"
        fields={!loading && !error && prerequisites.length === 0 ? fields : []}
        title="Fee structures"
      />
    </div>
  );
}
