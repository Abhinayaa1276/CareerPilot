import React, { useCallback, useEffect, useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { Navbar } from "./components/Navbar";
import { HeroSection } from "./components/HeroSection";
import { AboutSection } from "./components/AboutSection";
import { FeaturesSection } from "./components/FeaturesSection";
import { HowItWorksSection } from "./components/HowItWorksSection";
import { WhyChooseSection } from "./components/WhyChooseSection";
import { CTASection } from "./components/CTASection";
import { ContactSection } from "./components/ContactSection";
import { Footer } from "./components/Footer";
import { StudentLoginPage } from "./pages/StudentLoginPage";
import { StudentRegisterPage } from "./pages/StudentRegisterPage";
import { AdminLoginPage } from "./pages/AdminLoginPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { VerifyEmailPage } from "./pages/VerifyEmailPage";
import { StudentDashboard } from "./pages/StudentDashboard";
import { AdminDashboard } from "./pages/AdminDashboard";

function HomePage({ navigate }) {
  return (
    <div className="min-h-screen flex flex-col bg-white text-slate-900">
      <Navbar navigate={navigate} />
      <main className="flex-1">
        <HeroSection />
        <AboutSection />
        <FeaturesSection />
        <HowItWorksSection />
        <WhyChooseSection />
        <CTASection navigate={navigate} />
        <ContactSection />
      </main>
      <Footer />
    </div>
  );
}

function AppRouter() {
  const { user, loading, isAuthenticated } = useAuth();
  const [path, setPath] = useState(() => window.location.pathname || "/");

  const navigate = useCallback((nextPath) => {
    const cleanNext = nextPath.split("?")[0] || "/";
    if (nextPath !== window.location.pathname + window.location.search) {
      window.history.pushState({}, "", nextPath);
      setPath(cleanNext);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }, []);

  useEffect(() => {
    const onPopState = () => setPath(window.location.pathname || "/");
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  // Route protection redirects
  useEffect(() => {
    if (loading) return;

    if (path === "/student/dashboard") {
      if (!isAuthenticated) {
        navigate("/student-login");
      } else if (user?.role === "admin") {
        navigate("/admin/dashboard");
      }
    } else if (path === "/admin/dashboard") {
      if (!isAuthenticated) {
        navigate("/admin-login");
      } else if (user?.role !== "admin") {
        navigate("/student/dashboard");
      }
    } else if (
      (path === "/student-login" ||
        path === "/student-register" ||
        path === "/admin-login" ||
        path === "/login" ||
        path === "/register") &&
      isAuthenticated
    ) {
      navigate(user?.role === "admin" ? "/admin/dashboard" : "/student/dashboard");
    }
  }, [path, loading, isAuthenticated, user, navigate]);

  if (loading && (path === "/student/dashboard" || path === "/admin/dashboard")) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        Verifying session...
      </div>
    );
  }

  if (path === "/student-login" || path === "/login") {
    return <StudentLoginPage navigate={navigate} />;
  }
  if (path === "/student-register" || path === "/register") {
    return <StudentRegisterPage navigate={navigate} />;
  }
  if (path === "/admin-login") {
    return <AdminLoginPage navigate={navigate} />;
  }
  if (path === "/forgot-password") {
    return <ForgotPasswordPage navigate={navigate} />;
  }
  if (path === "/reset-password") {
    return <ResetPasswordPage navigate={navigate} />;
  }
  if (path === "/verify-email") {
    return <VerifyEmailPage navigate={navigate} />;
  }
  if (path === "/student/dashboard" && isAuthenticated && user?.role !== "admin") {
    return <StudentDashboard navigate={navigate} />;
  }
  if (path === "/admin/dashboard" && isAuthenticated && user?.role === "admin") {
    return <AdminDashboard navigate={navigate} />;
  }

  return <HomePage navigate={navigate} />;
}

export function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}

export default App;
