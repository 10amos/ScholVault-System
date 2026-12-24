"use client";

import { useEffect, useState } from "react";

import { useAuth } from "@/features/authentication/hooks/useAuth";
import { ResourcePage } from "@/features/management/ResourcePage";
import type { ResourceField } from "@/features/management/ResourcePage";
import { ApiError, apiRequest } from "@/services/api";

type AcademicSessionOption = {
  id: string;
  name: string;
  start_date: string;
  end_date: string;
};

type SessionList =
  | AcademicSessionOption[]
  | {
      results: AcademicSessionOption[];
    };

type LoadedSessions = {
  schoolId: string | null;
  reload: number;
  sessions: AcademicSessionOption[];
  error: string | null;
};

export function AcademicTermsManager() {
  const { user } = useAuth();
  const activeSchoolId = user?.active_school?.id ?? null;
  const [reload, setReload] = useState(0);
  const [loadedSessions, setLoadedSessions] = useState<LoadedSessions>({
    schoolId: null,
    reload: -1,
    sessions: [],
    error: null,
  });

  useEffect(() => {
    let active = true;
    void apiRequest<SessionList>("/academics/sessions/")
      .then((response) => {
        if (active) {
          setLoadedSessions({
            schoolId: activeSchoolId,
            reload,
            sessions: Array.isArray(response) ? response : response.results,
            error: null,
          });
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setLoadedSessions({
            schoolId: activeSchoolId,
            reload,
            sessions: [],
            error:
              caught instanceof ApiError
                ? caught.message
                : "Unable to load academic sessions.",
          });
        }
      });

    return () => {
      active = false;
    };
  }, [activeSchoolId, reload]);

  const isCurrentSessionResult =
    loadedSessions.schoolId === activeSchoolId &&
    loadedSessions.reload === reload;
  const sessions = isCurrentSessionResult ? loadedSessions.sessions : [];
  const sessionError = isCurrentSessionResult ? loadedSessions.error : null;
  const sessionLoading = !isCurrentSessionResult;
  const termFields: ResourceField[] = [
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
    { key: "name", label: "Term name", required: true },
    { key: "start_date", label: "Start date", type: "date", required: true },
    { key: "end_date", label: "End date", type: "date", required: true },
    {
      key: "fee_collection_date",
      label: "Fee collection date",
      type: "date",
    },
  ];

  return (
    <div className="space-y-4">
      {sessionLoading && (
        <p
          className="rounded-lg bg-white p-4 text-sm text-slate-600"
          role="status"
        >
          Loading academic sessions for the active school…
        </p>
      )}
      {sessionError && (
        <div
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-red-50 p-4 text-sm text-red-800"
          role="alert"
        >
          <span>{sessionError}</span>
          <button
            className="rounded-md border border-red-200 px-3 py-1.5 font-medium hover:bg-red-100"
            onClick={() => setReload((current) => current + 1)}
            type="button"
          >
            Retry
          </button>
        </div>
      )}
      {!sessionLoading && !sessionError && sessions.length === 0 && (
        <p
          className="rounded-lg bg-blue-50 p-4 text-sm text-blue-900"
          role="note"
        >
          Create an academic session for the active school before adding a term.
        </p>
      )}
      <ResourcePage
        columns={[
          { key: "name", label: "Term" },
          { key: "academic_session_name", label: "Academic session" },
          { key: "start_date", label: "Starts" },
          { key: "end_date", label: "Ends" },
          { key: "fee_collection_date", label: "Fee date" },
          { key: "status", label: "Status" },
        ]}
        description="Choose an academic session from the active school. Term dates must fall within that session."
        endpoint="/academics/terms/"
        fields={sessions.length > 0 && !sessionError ? termFields : []}
        title="Terms"
      />
    </div>
  );
}
