"use client";

import { useState, type FormEvent } from "react";

import { ApiError, apiRequest } from "@/services/api";

export function ContactInquiryForm() {
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage(null);
    setError(null);
    setSubmitting(true);
    const form = event.currentTarget;
    const data = new FormData(form);

    try {
      await apiRequest("/contact/", {
        method: "POST",
        body: JSON.stringify({
          name: data.get("name"),
          email: data.get("email"),
          organisation: data.get("organisation"),
          role: data.get("role"),
          enquiry_type: data.get("enquiryType"),
          message: data.get("message"),
          consent: data.has("consent"),
        }),
      });
      form.reset();
      setMessage("Your enquiry has been sent. We’ll be in touch.");
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to send your enquiry right now. Please try again later.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      className="rounded-2xl border border-slate-100 bg-white p-5 shadow-sm sm:p-7"
      onSubmit={(event) => void submit(event)}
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
          className="min-h-11 rounded-lg bg-sv-navy px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue disabled:cursor-not-allowed disabled:opacity-60"
          disabled={submitting}
          type="submit"
        >
          {submitting ? "Sending…" : "Send Enquiry"}
        </button>
      </div>
    </form>
  );
}
