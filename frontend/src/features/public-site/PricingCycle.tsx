"use client";

import { useState } from "react";
import Link from "next/link";

const plans = [
  {
    name: "Starter",
    label: "For schools beginning their digital transition",
    features: [
      "School administration",
      "Student and parent records",
      "Academic sessions and terms",
      "Fee categories and structures",
      "Invoice generation",
      "Basic financial reporting",
    ],
  },
  {
    name: "Professional",
    label: "For schools coordinating fee collection",
    features: [
      "Everything in Starter",
      "Parent wallet management",
      "Online payment integration",
      "Invoice and payment history",
      "Reconciliation tools",
      "Consent-based collection plans",
    ],
  },
  {
    name: "Enterprise",
    label: "For school groups with wider requirements",
    features: [
      "Everything in Professional",
      "Multi-school administration",
      "Advanced roles and controls",
      "Financial reporting",
      "Guided onboarding",
      "Custom requirements review",
    ],
  },
];

export function PricingCycle() {
  const [cycle, setCycle] = useState<"monthly" | "annual">("monthly");

  return (
    <>
      <fieldset className="mx-auto mt-7 inline-flex rounded-xl bg-sv-wash p-1">
        <legend className="sr-only">Billing presentation</legend>
        {(["monthly", "annual"] as const).map((option) => (
          <label
            className={`cursor-pointer rounded-lg px-4 py-2 text-sm font-medium capitalize ${
              cycle === option
                ? "bg-white text-sv-ink shadow-sm"
                : "text-sv-muted"
            }`}
            key={option}
          >
            <input
              checked={cycle === option}
              className="sr-only"
              name="billing-cycle"
              onChange={() => setCycle(option)}
              type="radio"
              value={option}
            />
            {option}
          </label>
        ))}
      </fieldset>
      <p className="mt-2 text-center text-xs text-sv-muted">
        {cycle === "monthly" ? "Monthly" : "Annual"} billing selected. Final
        subscription pricing has not been approved; contact the team for a
        quote.
      </p>
      <div className="mt-10 grid gap-5 lg:grid-cols-3">
        {plans.map((plan, index) => (
          <article
            className={`flex flex-col rounded-2xl border bg-white p-6 shadow-sm ${
              index === 1
                ? "border-indigo-200 ring-1 ring-indigo-100"
                : "border-slate-100"
            }`}
            key={plan.name}
          >
            <div className="flex items-start justify-between gap-3">
              <h2 className="text-xl font-semibold">{plan.name}</h2>
              {index === 1 && (
                <span className="rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold text-sv-ink">
                  Recommended
                </span>
              )}
            </div>
            <p className="mt-2 min-h-12 text-sm leading-6 text-sv-muted">
              {plan.label}
            </p>
            <p className="mt-5 text-lg font-semibold">Contact for pricing</p>
            <p className="mt-1 text-xs text-sv-muted">
              {cycle === "monthly" ? "Monthly" : "Annual"} billing option
            </p>
            <ul className="mt-6 flex-1 space-y-3 text-sm text-sv-ink">
              {plan.features.map((feature) => (
                <li className="flex gap-2" key={feature}>
                  <span
                    aria-hidden="true"
                    className="font-semibold text-sv-teal"
                  >
                    ✓
                  </span>
                  <span>{feature}</span>
                </li>
              ))}
            </ul>
            <Link
              className={`mt-7 inline-flex min-h-11 items-center justify-center rounded-lg px-4 py-2 text-sm font-semibold ${
                index === 1
                  ? "bg-sv-navy text-white hover:bg-slate-800"
                  : "bg-sv-wash text-sv-ink hover:bg-indigo-100"
              }`}
              href="/contact"
            >
              {index === 2 ? "Contact Sales" : "Get Started"}
            </Link>
          </article>
        ))}
      </div>
    </>
  );
}
