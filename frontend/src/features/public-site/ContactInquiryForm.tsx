"use client";

import { useState, type FormEvent } from "react";

export function ContactInquiryForm() {
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage(null);
    setError(null);
    const recipient = process.env.NEXT_PUBLIC_CONTACT_EMAIL?.trim();
    if (!recipient || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(recipient)) {
      setError(
        "Online enquiry delivery is not configured with a valid contact email. Please try again later or contact your school administrator.",
      );
      return;
    }

    const data = new FormData(event.currentTarget);
    const subject = `ScholVault enquiry: ${String(data.get("enquiryType"))}`;
    const body = [
      `Name: ${String(data.get("name"))}`,
      `Email: ${String(data.get("email"))}`,
      `School or organisation: ${String(data.get("organisation"))}`,
      `Role: ${String(data.get("role"))}`,
      "",
      String(data.get("message")),
    ].join("\n");
    const query = new URLSearchParams({ subject, body });
    window.location.href = `mailto:${recipient}?${query.toString()}`;
    setMessage(
      "An email draft is ready in your mail app. Send it there to complete your enquiry.",
    );
  }

  return (
    <form
      className="rounded-2xl border border-slate-100 bg-white p-5 shadow-sm sm:p-7"
      onSubmit={submit}
    >
      <div>
        <h2 className="text-xl font-semibold">Send us an enquiry</h2>
        <p className="mt-1 text-sm text-sv-muted">
          Required fields are marked with an asterisk.
        </p>
      </div>
      {error && (
        <p
          className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-800"
          role="alert"
        >
          {error}
        </p>
      )}
      {message && (
        <p
          className="mt-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900"
          role="status"
        >
          {message}
        </p>
      )}
      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <label
          className="grid gap-1.5 text-sm font-medium"
          htmlFor="contact-name"
        >
          Full name *
          <input
            autoComplete="name"
            className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
            id="contact-name"
            name="name"
            required
          />
        </label>
        <label
          className="grid gap-1.5 text-sm font-medium"
          htmlFor="contact-email"
        >
          Work email *
          <input
            autoComplete="email"
            className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
            id="contact-email"
            name="email"
            required
            type="email"
          />
        </label>
        <label
          className="grid gap-1.5 text-sm font-medium"
          htmlFor="contact-organisation"
        >
          School or organisation *
          <input
            autoComplete="organization"
            className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
            id="contact-organisation"
            name="organisation"
            required
          />
        </label>
        <label
          className="grid gap-1.5 text-sm font-medium"
          htmlFor="contact-role"
        >
          Your role *
          <select
            className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
            id="contact-role"
            name="role"
            required
            defaultValue=""
          >
            <option disabled value="">
              Select a role
            </option>
            <option>School administrator</option>
            <option>Accountant or bursar</option>
            <option>Parent or guardian</option>
            <option>Other</option>
          </select>
        </label>
        <label
          className="grid gap-1.5 text-sm font-medium sm:col-span-2"
          htmlFor="contact-type"
        >
          Enquiry type *
          <select
            className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
            id="contact-type"
            name="enquiryType"
            required
            defaultValue=""
          >
            <option disabled value="">
              Select an enquiry type
            </option>
            <option>Sales and onboarding</option>
            <option>Technical support</option>
            <option>Partnership</option>
            <option>Product demonstration</option>
            <option>General enquiry</option>
          </select>
        </label>
        <label
          className="grid gap-1.5 text-sm font-medium sm:col-span-2"
          htmlFor="contact-message"
        >
          Message *
          <textarea
            className="min-h-32 resize-y rounded-lg bg-sv-wash p-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
            id="contact-message"
            maxLength={4000}
            name="message"
            required
          />
        </label>
        <label className="flex items-start gap-2 text-sm leading-5 text-sv-muted sm:col-span-2">
          <input
            className="mt-1 size-4 accent-sv-blue"
            name="consent"
            required
            type="checkbox"
          />
          <span>
            I agree to have the details in this enquiry used to respond to my
            request.
          </span>
        </label>
      </div>
      <div className="mt-6 flex justify-end">
        <button
          className="min-h-11 rounded-lg bg-sv-navy px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue"
          type="submit"
        >
          Prepare Enquiry
        </button>
      </div>
    </form>
  );
}
