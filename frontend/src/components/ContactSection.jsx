import React, { useState } from "react";
import { CheckCircle2, Mail, MapPin, Send } from "lucide-react";

export function ContactSection() {
  const [formState, setFormState] = useState({ name: "", email: "", message: "" });
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState("");

  const handleChange = (event) => {
    const { name, value } = event.target;
    setFormState((prev) => ({ ...prev, [name]: value }));
    if (error) setError("");
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!formState.name.trim() || !formState.email.trim() || !formState.message.trim()) {
      setError("Please fill in your name, email address, and message.");
      return;
    }
    setSubmitted(true);
    setFormState({ name: "", email: "", message: "" });
  };

  return (
    <section id="contact" className="bg-royal-50/60 py-20 border-t border-blue-100">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
          <div className="lg:col-span-5">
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
              <div className="flex items-center gap-3 rounded-2xl border border-blue-100 bg-white p-4 shadow-sm">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-royal-50 text-royal-600">
                  <Mail className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Email Support
                  </p>
                  <p className="text-sm font-semibold text-navy-900">support@careerpilot.ai</p>
                </div>
              </div>

              <div className="flex items-center gap-3 rounded-2xl border border-blue-100 bg-white p-4 shadow-sm">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-purple-50 text-purple-600">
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
          </div>

          <div className="lg:col-span-7">
            <div className="rounded-3xl border border-blue-100 bg-white p-6 sm:p-8 shadow-soft">
              {submitted ? (
                <div className="py-8 text-center">
                  <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
                    <CheckCircle2 className="h-8 w-8" />
                  </div>
                  <h3 className="mt-4 font-display text-xl font-bold text-navy-900">
                    Message Received
                  </h3>
                  <p className="mt-2 text-sm text-slate-600 max-w-md mx-auto">
                    Thank you for contacting CareerPilot. This homepage preview captures your
                    message locally until the FastAPI backend is connected.
                  </p>
                  <button
                    type="button"
                    onClick={() => setSubmitted(false)}
                    className="mt-6 inline-flex items-center rounded-xl border border-blue-200 bg-royal-50 px-5 py-2.5 text-sm font-semibold text-royal-700 hover:bg-royal-100 transition-colors"
                  >
                    Send Another Message
                  </button>
                </div>
              ) : (
                <form onSubmit={handleSubmit} noValidate className="space-y-5">
                  <div className="grid gap-5 sm:grid-cols-2">
                    <div>
                      <label htmlFor="contact-name" className="block text-sm font-semibold text-navy-900">
                        Full Name
                      </label>
                      <input
                        id="contact-name"
                        name="name"
                        type="text"
                        value={formState.name}
                        onChange={handleChange}
                        placeholder="Alex Morgan"
                        className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm text-navy-900 placeholder:text-slate-400 focus:border-royal-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-royal-200"
                      />
                    </div>
                    <div>
                      <label htmlFor="contact-email" className="block text-sm font-semibold text-navy-900">
                        Email Address
                      </label>
                      <input
                        id="contact-email"
                        name="email"
                        type="email"
                        value={formState.email}
                        onChange={handleChange}
                        placeholder="alex@university.edu"
                        className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm text-navy-900 placeholder:text-slate-400 focus:border-royal-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-royal-200"
                      />
                    </div>
                  </div>

                  <div>
                    <label htmlFor="contact-message" className="block text-sm font-semibold text-navy-900">
                      Message
                    </label>
                    <textarea
                      id="contact-message"
                      name="message"
                      rows={4}
                      value={formState.message}
                      onChange={handleChange}
                      placeholder="Tell us about your career goals or ask a question about CareerPilot..."
                      className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm text-navy-900 placeholder:text-slate-400 focus:border-royal-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-royal-200"
                    />
                  </div>

                  {error && (
                    <p className="text-sm font-medium text-rose-600" role="alert">
                      {error}
                    </p>
                  )}

                  <button
                    type="submit"
                    className="inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 px-6 py-3 text-sm font-semibold text-white shadow-soft transition-all duration-200 hover:-translate-y-0.5 hover:shadow-glow focus:outline-none focus-visible:ring-2 focus-visible:ring-royal-500"
                  >
                    <Send className="h-4 w-4" />
                    Send Message
                  </button>
                </form>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
