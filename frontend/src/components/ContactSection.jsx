import React, { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  Mail,
  MapPin,
  Send,
  Tag,
  User,
} from "lucide-react";
import { submitContactInquiry } from "../services/api";
import { Reveal } from "./Reveal";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const INITIAL_FORM = {
  full_name: "",
  email: "",
  subject: "",
  message: "",
};

export function ContactSection() {
  const [formState, setFormState] = useState(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState("");
  const [submitError, setSubmitError] = useState("");

  const validateForm = (values) => {
    const errors = {};
    if (!values.full_name.trim()) {
      errors.full_name = "Full name is required.";
    }
    if (!values.email.trim()) {
      errors.email = "Email address is required.";
    } else if (!EMAIL_PATTERN.test(values.email.trim())) {
      errors.email = "Please enter a valid email address.";
    }
    if (!values.subject.trim()) {
      errors.subject = "Subject is required.";
    }
    if (!values.message.trim()) {
      errors.message = "Message is required.";
    }
    return errors;
  };

  const handleChange = (event) => {
    const { name, value } = event.target;
    setFormState((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: "" }));
    }
    if (submitError) setSubmitError("");
    if (successMessage) setSuccessMessage("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitting) return;

    setSubmitError("");
    setSuccessMessage("");

    const errors = validateForm(formState);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      setSubmitError("Please fix the highlighted fields before submitting.");
      return;
    }

    setSubmitting(true);
    try {
      const response = await submitContactInquiry({
        full_name: formState.full_name.trim(),
        email: formState.email.trim(),
        subject: formState.subject.trim(),
        message: formState.message.trim(),
      });
      setFormState(INITIAL_FORM);
      setFieldErrors({});
      setSuccessMessage(
        response.message || "Your inquiry has been submitted successfully."
      );
    } catch (err) {
      setSubmitError(
        err.message || "Unable to submit your inquiry right now. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section
      id="contact"
      className="bg-gradient-to-b from-royal-50/70 to-blue-50/40 py-20 border-t border-blue-100 overflow-hidden"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
          <Reveal variant="slide-left" className="lg:col-span-5">
            <span className="inline-flex items-center rounded-full bg-white px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-royal-700 border border-blue-100 shadow-sm">
              Contact Us
            </span>
            <h2 className="mt-4 font-display text-3xl font-extrabold tracking-tight text-navy-900">
              Questions About CareerPilot?
            </h2>
            <p className="mt-4 text-base leading-relaxed text-slate-600">
              Reach out to learn more about our AI-powered career guidance modules, student roadmap
              workflows, or upcoming platform integrations.
            </p>

            <div className="mt-8 space-y-4">
              <div className="group flex items-center gap-3.5 rounded-2xl border border-blue-100 bg-white/90 p-4 shadow-sm backdrop-blur transition-all duration-200 hover:-translate-y-0.5 hover:shadow-soft">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-royal-50 text-royal-600 transition-transform duration-200 group-hover:scale-105">
                  <Mail className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Email Support
                  </p>
                  <p className="text-sm font-semibold text-navy-900">support@careerpilot.ai</p>
                </div>
              </div>

              <div className="group flex items-center gap-3.5 rounded-2xl border border-blue-100 bg-white/90 p-4 shadow-sm backdrop-blur transition-all duration-200 hover:-translate-y-0.5 hover:shadow-soft">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-purple-50 text-purple-600 transition-transform duration-200 group-hover:scale-105">
                  <MapPin className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    EdTech Innovation Hub
                  </p>
                  <p className="text-sm font-semibold text-navy-900">
                    AI Career Guidance &amp; Student Success Lab
                  </p>
                </div>
              </div>
            </div>
          </Reveal>

          <Reveal variant="slide-right" className="lg:col-span-7">
            <div className="relative overflow-hidden rounded-3xl border border-blue-100/90 bg-white/95 p-6 sm:p-8 shadow-glass backdrop-blur-md">
              <div
                className="pointer-events-none absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-royal-600 via-purple-500 to-cyan-400"
                aria-hidden="true"
              />

              {successMessage && (
                <div
                  role="status"
                  className="mb-6 flex items-start gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800 animate-fade-in-up"
                >
                  <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600 mt-0.5" />
                  <div>
                    <p className="font-semibold">Inquiry Sent</p>
                    <p className="mt-0.5 text-emerald-700">{successMessage}</p>
                  </div>
                </div>
              )}

              {submitError && (
                <div
                  role="alert"
                  className="mb-6 flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 animate-fade-in-up"
                >
                  <AlertCircle className="h-5 w-5 shrink-0 text-rose-600 mt-0.5" />
                  <span>{submitError}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} noValidate className="space-y-5">
                <div className="grid gap-5 sm:grid-cols-2">
                  <div>
                    <label htmlFor="contact-name" className="block text-sm font-semibold text-navy-900">
                      Full Name
                    </label>
                    <div className="relative mt-1.5">
                      <User className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                      <input
                        id="contact-name"
                        name="full_name"
                        type="text"
                        disabled={submitting}
                        value={formState.full_name}
                        onChange={handleChange}
                        placeholder="Abhinaya"
                        aria-invalid={Boolean(fieldErrors.full_name)}
                        className={`w-full rounded-xl border bg-slate-50/70 py-3 pl-10 pr-4 text-sm text-navy-900 placeholder:text-slate-400 transition-all duration-200 focus:bg-white focus:outline-none focus:ring-2 focus:shadow-sm disabled:opacity-60 ${
                          fieldErrors.full_name
                            ? "border-rose-300 focus:border-rose-500 focus:ring-rose-200"
                            : "border-slate-200 focus:border-royal-500 focus:ring-royal-200"
                        }`}
                      />
                    </div>
                    {fieldErrors.full_name && (
                      <p className="mt-1.5 text-xs font-medium text-rose-600 transition-opacity duration-200">
                        {fieldErrors.full_name}
                      </p>
                    )}
                  </div>

                  <div>
                    <label htmlFor="contact-email" className="block text-sm font-semibold text-navy-900">
                      Email Address
                    </label>
                    <div className="relative mt-1.5">
                      <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                      <input
                        id="contact-email"
                        name="email"
                        type="email"
                        disabled={submitting}
                        value={formState.email}
                        onChange={handleChange}
                        placeholder="example@gmail.com"
                        aria-invalid={Boolean(fieldErrors.email)}
                        className={`w-full rounded-xl border bg-slate-50/70 py-3 pl-10 pr-4 text-sm text-navy-900 placeholder:text-slate-400 transition-all duration-200 focus:bg-white focus:outline-none focus:ring-2 focus:shadow-sm disabled:opacity-60 ${
                          fieldErrors.email
                            ? "border-rose-300 focus:border-rose-500 focus:ring-rose-200"
                            : "border-slate-200 focus:border-royal-500 focus:ring-royal-200"
                        }`}
                      />
                    </div>
                    {fieldErrors.email && (
                      <p className="mt-1.5 text-xs font-medium text-rose-600 transition-opacity duration-200">
                        {fieldErrors.email}
                      </p>
                    )}
                  </div>
                </div>

                <div>
                  <label htmlFor="contact-subject" className="block text-sm font-semibold text-navy-900">
                    Subject
                  </label>
                  <div className="relative mt-1.5">
                    <Tag className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      id="contact-subject"
                      name="subject"
                      type="text"
                      disabled={submitting}
                      value={formState.subject}
                      onChange={handleChange}
                      placeholder="Career Guidance"
                      aria-invalid={Boolean(fieldErrors.subject)}
                      className={`w-full rounded-xl border bg-slate-50/70 py-3 pl-10 pr-4 text-sm text-navy-900 placeholder:text-slate-400 transition-all duration-200 focus:bg-white focus:outline-none focus:ring-2 focus:shadow-sm disabled:opacity-60 ${
                        fieldErrors.subject
                          ? "border-rose-300 focus:border-rose-500 focus:ring-rose-200"
                          : "border-slate-200 focus:border-royal-500 focus:ring-royal-200"
                      }`}
                    />
                  </div>
                  {fieldErrors.subject && (
                    <p className="mt-1.5 text-xs font-medium text-rose-600 transition-opacity duration-200">
                      {fieldErrors.subject}
                    </p>
                  )}
                </div>

                <div>
                  <label htmlFor="contact-message" className="block text-sm font-semibold text-navy-900">
                    Message
                  </label>
                  <textarea
                    id="contact-message"
                    name="message"
                    rows={4}
                    disabled={submitting}
                    value={formState.message}
                    onChange={handleChange}
                    placeholder="I want to know more about CareerPilot."
                    aria-invalid={Boolean(fieldErrors.message)}
                    className={`mt-1.5 w-full rounded-xl border bg-slate-50/70 px-4 py-3 text-sm text-navy-900 placeholder:text-slate-400 transition-all duration-200 focus:bg-white focus:outline-none focus:ring-2 focus:shadow-sm disabled:opacity-60 ${
                      fieldErrors.message
                        ? "border-rose-300 focus:border-rose-500 focus:ring-rose-200"
                        : "border-slate-200 focus:border-royal-500 focus:ring-royal-200"
                    }`}
                  />
                  {fieldErrors.message && (
                    <p className="mt-1.5 text-xs font-medium text-rose-600 transition-opacity duration-200">
                      {fieldErrors.message}
                    </p>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="group inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-6 py-3 text-sm font-semibold text-white shadow-soft transition-all duration-200 hover:-translate-y-0.5 hover:scale-[1.02] hover:shadow-glow active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:translate-y-0 disabled:hover:scale-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Submitting...
                    </>
                  ) : (
                    <>
                      <Send className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                      Send Message
                    </>
                  )}
                </button>
              </form>
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
