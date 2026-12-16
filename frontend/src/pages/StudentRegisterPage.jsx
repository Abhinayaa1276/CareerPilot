import React, { useState } from "react";
import { ArrowLeft, BookOpen, Eye, EyeOff, GraduationCap, Lock, Mail, Phone, User } from "lucide-react";
import { Logo } from "../components/Logo";
import { useAuth } from "../context/AuthContext";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const INITIAL_FORM = {
  full_name: "",
  email: "",
  phone_number: "",
  password: "",
  confirm_password: "",
  college_name: "",
  university: "",
  degree: "",
  department: "",
  academic_year: "",
  graduation_year: "",
  cgpa: "",
};

export function StudentRegisterPage({ navigate }) {
  const { registerStudent } = useAuth();
  const [form, setForm] = useState(INITIAL_FORM);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    if (error) setError("");
  };

  const validate = () => {
    const requiredText = [
      ["full_name", "Full Name"],
      ["email", "Email"],
      ["phone_number", "Phone Number"],
      ["college_name", "College Name"],
      ["university", "University"],
      ["degree", "Degree"],
      ["department", "Department"],
      ["academic_year", "Academic Year"],
    ];
    for (const [key, label] of requiredText) {
      if (!form[key].trim()) return `${label} is required.`;
    }
    if (!EMAIL_RE.test(form.email.trim())) return "Please enter a valid email address.";
    if (form.phone_number.trim().length < 7) return "Please enter a valid phone number.";
    if (form.password.length < 8) return "Password must be at least 8 characters long.";
    if (form.password !== form.confirm_password) return "Passwords do not match.";

    const gradYear = Number(form.graduation_year);
    if (!Number.isInteger(gradYear) || gradYear < 2000 || gradYear > 2100) {
      return "Graduation Year must be between 2000 and 2100.";
    }
    const cgpaNum = Number(form.cgpa);
    if (form.cgpa === "" || Number.isNaN(cgpaNum) || cgpaNum < 0 || cgpaNum > 10) {
      return "CGPA must be a number between 0 and 10.";
    }
    return "";
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitting) return;
    const validationError = validate();
    if (validationError) {
      setError(validationError);
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      await registerStudent({
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        phone_number: form.phone_number.trim(),
        password: form.password,
        confirm_password: form.confirm_password,
        college_name: form.college_name.trim(),
        university: form.university.trim(),
        degree: form.degree.trim(),
        department: form.department.trim(),
        academic_year: form.academic_year.trim(),
        graduation_year: Number(form.graduation_year),
        cgpa: Number(form.cgpa),
      });
      window.sessionStorage.setItem(
        "careerpilot_auth_flash",
        "Registration successful! Please check your email and verify your account before signing in."
      );
      navigate("/student-login");
    } catch (err) {
      setError(err.message || "Registration failed. Please review your details.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-8 sm:px-6">
      <div className="mx-auto w-full max-w-2xl">
        <button
          type="button"
          onClick={() => navigate("/")}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-royal-600 transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </button>

        <div className="mt-5 rounded-2xl border border-slate-200 bg-white p-7 sm:p-9 shadow-soft">
          <div className="flex flex-col items-center text-center">
            <Logo onClick={() => navigate("/")} />
            <div className="mt-5 inline-flex items-center gap-2 rounded-full bg-royal-50 px-3 py-1 text-xs font-semibold text-royal-700">
              <GraduationCap className="h-3.5 w-3.5" />
              Student Registration
            </div>
            <h1 className="mt-3 font-display text-2xl font-bold tracking-tight text-navy-900">
              Create Your Student Account
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              Enter your personal and academic details to start using CareerPilot.
            </p>
          </div>

          <form onSubmit={handleSubmit} noValidate className="mt-8 space-y-6">
            {/* Personal Details */}
            <div>
              <h2 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-royal-700 border-b border-slate-100 pb-2">
                <User className="h-3.5 w-3.5" />
                Personal Details
              </h2>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label htmlFor="sr-name" className="block text-xs font-semibold text-slate-700">
                    Full Name *
                  </label>
                  <input
                    id="sr-name"
                    name="full_name"
                    type="text"
                    value={form.full_name}
                    onChange={handleChange}
                    placeholder="Abhinaya Sharma"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                  />
                </div>

                <div>
                  <label htmlFor="sr-email" className="block text-xs font-semibold text-slate-700">
                    Email *
                  </label>
                  <div className="relative mt-1">
                    <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      id="sr-email"
                      name="email"
                      type="email"
                      value={form.email}
                      onChange={handleChange}
                      placeholder="student@university.edu"
                      className="w-full rounded-xl border border-slate-200 py-2.5 pl-9 pr-3.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="sr-phone" className="block text-xs font-semibold text-slate-700">
                    Phone Number *
                  </label>
                  <div className="relative mt-1">
                    <Phone className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      id="sr-phone"
                      name="phone_number"
                      type="tel"
                      value={form.phone_number}
                      onChange={handleChange}
                      placeholder="+91 9876543210"
                      className="w-full rounded-xl border border-slate-200 py-2.5 pl-9 pr-3.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="sr-password" className="block text-xs font-semibold text-slate-700">
                    Password * (min 8 chars)
                  </label>
                  <div className="relative mt-1">
                    <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      id="sr-password"
                      name="password"
                      type={showPassword ? "text" : "password"}
                      value={form.password}
                      onChange={handleChange}
                      placeholder="Minimum 8 characters"
                      className="w-full rounded-xl border border-slate-200 py-2.5 pl-9 pr-9 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((p) => !p)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                      aria-label={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>

                <div>
                  <label htmlFor="sr-confirm" className="block text-xs font-semibold text-slate-700">
                    Confirm Password *
                  </label>
                  <div className="relative mt-1">
                    <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      id="sr-confirm"
                      name="confirm_password"
                      type={showPassword ? "text" : "password"}
                      value={form.confirm_password}
                      onChange={handleChange}
                      placeholder="Re-enter password"
                      className="w-full rounded-xl border border-slate-200 py-2.5 pl-9 pr-3.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                    />
                  </div>
                </div>
              </div>
            </div>

            {/* Academic Details */}
            <div>
              <h2 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-royal-700 border-b border-slate-100 pb-2">
                <BookOpen className="h-3.5 w-3.5" />
                Academic Details
              </h2>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="sr-college" className="block text-xs font-semibold text-slate-700">
                    College Name *
                  </label>
                  <input
                    id="sr-college"
                    name="college_name"
                    type="text"
                    value={form.college_name}
                    onChange={handleChange}
                    placeholder="ABC Institute of Technology"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                  />
                </div>

                <div>
                  <label htmlFor="sr-university" className="block text-xs font-semibold text-slate-700">
                    University *
                  </label>
                  <input
                    id="sr-university"
                    name="university"
                    type="text"
                    value={form.university}
                    onChange={handleChange}
                    placeholder="State Technical University"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                  />
                </div>

                <div>
                  <label htmlFor="sr-degree" className="block text-xs font-semibold text-slate-700">
                    Degree *
                  </label>
                  <input
                    id="sr-degree"
                    name="degree"
                    type="text"
                    value={form.degree}
                    onChange={handleChange}
                    placeholder="B.Tech"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                  />
                </div>

                <div>
                  <label htmlFor="sr-dept" className="block text-xs font-semibold text-slate-700">
                    Department *
                  </label>
                  <input
                    id="sr-dept"
                    name="department"
                    type="text"
                    value={form.department}
                    onChange={handleChange}
                    placeholder="Computer Science"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                  />
                </div>

                <div>
                  <label htmlFor="sr-year" className="block text-xs font-semibold text-slate-700">
                    Academic Year *
                  </label>
                  <select
                    id="sr-year"
                    name="academic_year"
                    value={form.academic_year}
                    onChange={handleChange}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                  >
                    <option value="">Select Year</option>
                    <option value="1st Year">1st Year</option>
                    <option value="2nd Year">2nd Year</option>
                    <option value="3rd Year">3rd Year</option>
                    <option value="4th Year">4th Year</option>
                    <option value="Postgraduate">Postgraduate</option>
                  </select>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="sr-grad" className="block text-xs font-semibold text-slate-700">
                      Graduation Year *
                    </label>
                    <input
                      id="sr-grad"
                      name="graduation_year"
                      type="number"
                      min="2000"
                      max="2100"
                      value={form.graduation_year}
                      onChange={handleChange}
                      placeholder="2027"
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                    />
                  </div>
                  <div>
                    <label htmlFor="sr-cgpa" className="block text-xs font-semibold text-slate-700">
                      CGPA (0–10) *
                    </label>
                    <input
                      id="sr-cgpa"
                      name="cgpa"
                      type="number"
                      step="0.01"
                      min="0"
                      max="10"
                      value={form.cgpa}
                      onChange={handleChange}
                      placeholder="8.5"
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm focus:border-royal-500 focus:outline-none focus:ring-2 focus:ring-royal-100"
                    />
                  </div>
                </div>
              </div>
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700"
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-gradient-to-r from-royal-600 to-navy-800 py-3 text-sm font-semibold text-white shadow-soft transition-all hover:shadow-glow disabled:opacity-60"
            >
              {submitting ? "Creating Student Account..." : "Register as Student"}
            </button>
          </form>

          <p className="mt-6 text-center text-xs text-slate-500">
            Already registered?{" "}
            <button
              type="button"
              onClick={() => navigate("/student-login")}
              className="font-semibold text-royal-600 hover:underline"
            >
              Sign in to Student Portal
            </button>
          </p>
        </div>
      </div>
    </div>
  );
}
