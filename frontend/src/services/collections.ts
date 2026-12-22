import { apiRequest } from "@/services/api";
import type { Page } from "@/services/wallet";

export type FeeCollectionPolicy = {
  id: string;
  school: string;
  name: string;
  description: string;
  academic_session: string;
  term: string;
  fee_category: string | null;
  applicable_classes: string[];
  collection_start_date: string;
  collection_due_date: string;
  first_collection_date: string;
  collection_frequency: "ONE_TIME" | "WEEKLY" | "MONTHLY" | "CUSTOM";
  allow_partial_collection: boolean;
  allow_installments: boolean;
  maximum_retry_attempts: number;
  retry_interval_days: number;
  notification_enabled: boolean;
  status: "DRAFT" | "SCHEDULED" | "ACTIVE" | "PAUSED" | "COMPLETED" | "CANCELLED";
  created_by: string | null;
  created_at: string;
  updated_at: string;
};

export type PaymentInstalment = {
  id: string;
  instalment_number: number;
  amount_due: string;
  amount_paid: string;
  due_date: string;
  status:
    | "PENDING"
    | "PARTIALLY_PAID"
    | "PAID"
    | "OVERDUE"
    | "FAILED"
    | "CANCELLED";
  paid_at: string | null;
};

export type ParentPaymentPlan = {
  id: string;
  school: string;
  parent: string;
  parent_name: string;
  student: string;
  student_name: string;
  invoice: string;
  invoice_number: string;
  invoice_status: string;
  collection_policy: string;
  policy_name: string;
  total_amount: string;
  amount_paid: string;
  outstanding_amount: string;
  currency: string;
  instalment_count: number;
  frequency: "ONE_TIME" | "WEEKLY" | "MONTHLY" | "CUSTOM";
  start_date: string;
  end_date: string;
  next_collection_date: string | null;
  status:
    | "PENDING"
    | "ACTIVE"
    | "PAUSED"
    | "COMPLETED"
    | "DEFAULTED"
    | "CANCELLED";
  authorization_id: string | null;
  authorization_status: string | null;
  instalments: PaymentInstalment[];
  created_at: string;
  updated_at: string;
};

export type AuthorizationTerms = {
  terms_version: string;
  terms: string;
  payment_plan_id: string;
  invoice_id: string;
  invoice_number: string;
  authorized_amount: string;
  currency: string;
  frequency: string;
  instalments: Array<{
    number: number;
    due_date: string;
    amount_due: string;
  }>;
};

export type PaymentAuthorization = {
  id: string;
  school: string;
  parent: string;
  parent_name: string;
  wallet: string;
  payment_plan: string;
  payment_plan_status: string;
  invoice_number: string;
  student_name: string;
  authorization_reference: string;
  authorization_status: "AUTHORIZED" | "WITHDRAWN" | "EXPIRED";
  authorized_amount: string;
  currency: string;
  collection_frequency: string;
  authorization_date: string;
  expiry_date: string;
  withdrawn_at: string | null;
  authorization_method: string;
  terms_version: string;
};

export type CollectionAttempt = {
  id: string;
  school: string;
  parent: string;
  parent_name: string;
  student: string;
  student_name: string;
  invoice: string;
  invoice_number: string;
  wallet: string;
  payment_plan: string;
  instalment: string;
  instalment_number: number;
  wallet_payment: string | null;
  wallet_payment_reference: string | null;
  attempt_reference: string;
  amount: string;
  currency: string;
  status: "PENDING" | "PROCESSING" | "SUCCESSFUL" | "FAILED";
  failure_reason: string;
  attempt_number: number;
  scheduled_for: string;
  attempted_at: string | null;
  completed_at: string | null;
  created_at: string;
};

export type ParentCollectionDashboard = {
  school_id: string;
  currency: string;
  wallet: {
    id: string;
    currency: string;
    status: string;
    available_balance: string;
  } | null;
  plans: {
    total: number;
    active: number;
    pending: number;
    paused: number;
    completed: number;
    defaulted: number;
    total_scheduled_amount: string;
    total_paid_amount: string;
    total_outstanding_amount: string;
  };
  next_collection: {
    id: string;
    payment_plan_id: string;
    invoice_id: string;
    invoice_number: string;
    student_name: string;
    instalment_number: number;
    due_date: string;
    amount_due: string;
    amount_paid: string;
    remaining_amount: string;
    currency: string;
    status: string;
    plan_status: string;
  } | null;
  upcoming_instalments: Array<{
    id: string;
    payment_plan_id: string;
    invoice_id: string;
    invoice_number: string;
    student_name: string;
    instalment_number: number;
    due_date: string;
    amount_due: string;
    amount_paid: string;
    remaining_amount: string;
    currency: string;
    status: string;
    plan_status: string;
  }>;
  recent_attempts: CollectionAttempt[];
};

export type SchoolCollectionDashboard = {
  school_id: string;
  currency: string;
  policies: {
    total: number;
    active: number;
    paused: number;
    draft: number;
    cancelled: number;
  };
  plans: {
    total: number;
    active: number;
    pending: number;
    paused: number;
    completed: number;
    defaulted: number;
    cancelled: number;
    total_scheduled_amount: string;
    total_collected_amount: string;
    total_outstanding_amount: string;
  };
  attempts: {
    total: number;
    successful: number;
    failed: number;
    pending: number;
    processing: number;
    successful_amount: string;
    failed_by_reason: Array<{ failure_reason: string; count: number }>;
  };
  invoices: {
    overdue_count: number;
    overdue_amount: string;
  };
  recent_attempts: CollectionAttempt[];
};

export function getCollectionPolicies() {
  return apiRequest<Page<FeeCollectionPolicy>>("/collections/?limit=100");
}

export function createCollectionPolicy(payload: {
  name: string;
  description?: string;
  academic_session: string;
  term: string;
  fee_category?: string | null;
  applicable_classes?: string[];
  collection_start_date: string;
  collection_due_date: string;
  first_collection_date: string;
  collection_frequency: FeeCollectionPolicy["collection_frequency"];
  allow_partial_collection: boolean;
  allow_installments: boolean;
  maximum_retry_attempts: number;
  retry_interval_days: number;
  notification_enabled: boolean;
}) {
  return apiRequest<FeeCollectionPolicy>("/collections/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function scheduleCollectionPolicy(policyId: string) {
  return apiRequest<FeeCollectionPolicy>(`/collections/${policyId}/`, {
    method: "PATCH",
    body: JSON.stringify({ status: "SCHEDULED" }),
  });
}

export function activateCollectionPolicy(policyId: string) {
  return apiRequest<FeeCollectionPolicy>(`/collections/${policyId}/`, {
    method: "PATCH",
    body: JSON.stringify({ status: "ACTIVE" }),
  });
}

export function pauseCollectionPolicy(policyId: string) {
  return apiRequest<FeeCollectionPolicy>(`/collections/${policyId}/pause/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function resumeCollectionPolicy(policyId: string) {
  return apiRequest<FeeCollectionPolicy>(`/collections/${policyId}/resume/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function getSchoolCollectionDashboard() {
  return apiRequest<SchoolCollectionDashboard>("/collections/dashboard/");
}

export function getParentPaymentPlans(status?: string) {
  const query = new URLSearchParams({ limit: "100" });
  if (status) query.set("status", status);
  return apiRequest<Page<ParentPaymentPlan>>(
    `/payment-plans/?${query.toString()}`,
  );
}

export function getParentPaymentDashboard() {
  return apiRequest<ParentCollectionDashboard>("/payment-plans/dashboard/");
}

export function createParentPaymentPlan(payload: {
  invoice_id: string;
  collection_policy_id: string;
  frequency: ParentPaymentPlan["frequency"];
  instalment_count?: number;
  instalments?: Array<{ due_date: string; amount_due: string }>;
}) {
  return apiRequest<ParentPaymentPlan>("/payment-plans/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getAuthorizationTerms(planId: string) {
  return apiRequest<AuthorizationTerms>(
    `/payment-plans/${planId}/authorization-terms/`,
  );
}

export function authorizePaymentPlan(
  planId: string,
  confirmed: boolean,
  termsVersion: string,
) {
  return apiRequest<PaymentAuthorization>(
    `/payment-plans/${planId}/authorize/`,
    {
      method: "POST",
      body: JSON.stringify({ confirmed, terms_version: termsVersion }),
    },
  );
}

export function getPaymentAuthorizations() {
  return apiRequest<Page<PaymentAuthorization>>(
    "/payment-authorizations/?limit=100",
  );
}

export function withdrawPaymentAuthorization(authorizationId: string) {
  return apiRequest<PaymentAuthorization>(
    `/payment-authorizations/${authorizationId}/withdraw/`,
    {
      method: "POST",
      body: JSON.stringify({}),
    },
  );
}

export function getCollectionAttempts(filters: {
  status?: string;
  failure_reason?: string;
  payment_plan?: string;
} = {}) {
  const query = new URLSearchParams({ limit: "100" });
  if (filters.status) query.set("status", filters.status);
  if (filters.failure_reason) query.set("failure_reason", filters.failure_reason);
  if (filters.payment_plan) query.set("payment_plan", filters.payment_plan);
  return apiRequest<Page<CollectionAttempt>>(
    `/collection-attempts/?${query.toString()}`,
  );
}
