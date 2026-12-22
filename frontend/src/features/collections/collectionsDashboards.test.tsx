import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ParentPaymentDashboard } from "@/features/collections/ParentPaymentDashboard";
import { SchoolCollectionDashboard } from "@/features/collections/SchoolCollectionDashboard";

const mockApiRequest = vi.fn();

vi.mock("@/services/api", async () => {
  const actual = await vi.importActual<typeof import("@/services/api")>(
    "@/services/api",
  );
  return {
    ...actual,
    apiRequest: (...args: unknown[]) => mockApiRequest(...args),
  };
});

describe("Collection dashboards", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders parent payment dashboard summary, plans, and attempts", async () => {
    mockApiRequest.mockImplementation((path: string) => {
      if (path === "/payment-plans/dashboard/") {
        return Promise.resolve({
          school_id: "s1",
          currency: "NGN",
          wallet: {
            id: "w1",
            currency: "NGN",
            status: "ACTIVE",
            available_balance: "5000.00",
          },
          plans: {
            total: 1,
            active: 1,
            pending: 0,
            paused: 0,
            completed: 0,
            defaulted: 0,
            total_scheduled_amount: "3000.00",
            total_paid_amount: "1000.00",
            total_outstanding_amount: "2000.00",
          },
          next_collection: {
            id: "inst-2",
            payment_plan_id: "plan-1",
            invoice_id: "inv-1",
            invoice_number: "INV-2026-001",
            student_name: "Ada Obi",
            instalment_number: 2,
            due_date: "2026-02-15",
            amount_due: "1000.00",
            amount_paid: "0.00",
            remaining_amount: "1000.00",
            currency: "NGN",
            status: "PENDING",
            plan_status: "ACTIVE",
          },
          upcoming_instalments: [],
          recent_attempts: [
            {
              id: "att-1",
              school: "s1",
              parent: "p1",
              parent_name: "Chinedu Obi",
              student: "st1",
              student_name: "Ada Obi",
              invoice: "inv-1",
              invoice_number: "INV-2026-001",
              wallet: "w1",
              payment_plan: "plan-1",
              instalment: "inst-1",
              instalment_number: 1,
              wallet_payment: "wp-1",
              wallet_payment_reference: "WLP-001",
              attempt_reference: "COL-001",
              amount: "1000.00",
              currency: "NGN",
              status: "SUCCESSFUL",
              failure_reason: "",
              attempt_number: 1,
              scheduled_for: "2026-01-15T00:00:00Z",
              attempted_at: "2026-01-15T00:05:00Z",
              completed_at: "2026-01-15T00:05:01Z",
              created_at: "2026-01-15T00:05:00Z",
            },
          ],
        });
      }
      if (path.startsWith("/payment-plans/?")) {
        return Promise.resolve({ count: 0, next: null, previous: null, results: [] });
      }
      if (path.startsWith("/payment-authorizations/?")) {
        return Promise.resolve({ count: 0, next: null, previous: null, results: [] });
      }
      if (path.startsWith("/collections/?")) {
        return Promise.resolve({ count: 0, next: null, previous: null, results: [] });
      }
      if (path.startsWith("/invoices/?")) {
        return Promise.resolve({ count: 0, next: null, previous: null, results: [] });
      }
      return Promise.resolve({});
    });

    render(<ParentPaymentDashboard />);
    expect(
      await screen.findByText(/Payment plans & automatic collections/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/1 active · 0 pending/i)).toBeInTheDocument();
    expect(screen.getByText("COL-001")).toBeInTheDocument();
  });

  it("renders school/accountant collections dashboard KPIs and failure breakdown", async () => {
    mockApiRequest.mockImplementation((path: string) => {
      if (path === "/collections/dashboard/") {
        return Promise.resolve({
          school_id: "s1",
          currency: "NGN",
          policies: { total: 2, active: 1, paused: 0, draft: 1, cancelled: 0 },
          plans: {
            total: 4,
            active: 3,
            pending: 1,
            paused: 0,
            completed: 0,
            defaulted: 0,
            cancelled: 0,
            total_scheduled_amount: "12000.00",
            total_collected_amount: "4000.00",
            total_outstanding_amount: "8000.00",
          },
          attempts: {
            total: 3,
            successful: 2,
            failed: 1,
            pending: 0,
            processing: 0,
            successful_amount: "4000.00",
            failed_by_reason: [{ failure_reason: "INSUFFICIENT_FUNDS", count: 1 }],
          },
          invoices: { overdue_count: 1, overdue_amount: "2500.00" },
          recent_attempts: [],
        });
      }
      return Promise.resolve({ count: 0, next: null, previous: null, results: [] });
    });

    render(<SchoolCollectionDashboard portalLabel="School finance" />);
    expect(
      await screen.findByText(/Automated fee collections/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/INSUFFICIENT_FUNDS: 1/i)).toBeInTheDocument();
    expect(screen.getByText(/1 active/i)).toBeInTheDocument();
  });
});
