import React, { Suspense, lazy, useCallback, useEffect, useState } from "react";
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
import { ErrorBoundary } from "./components/ErrorBoundary";
import { initThemeFromStorage } from "./utils/theme";

const StudentLoginPage = lazy(() =>
  import("./pages/StudentLoginPage").then((m) => ({ default: m.StudentLoginPage }))
);
const StudentRegisterPage = lazy(() =>
  import("./pages/StudentRegisterPage").then((m) => ({ default: m.StudentRegisterPage }))
);
const AdminLoginPage = lazy(() =>
  import("./pages/AdminLoginPage").then((m) => ({ default: m.AdminLoginPage }))
);
const ForgotPasswordPage = lazy(() =>
  import("./pages/ForgotPasswordPage").then((m) => ({ default: m.ForgotPasswordPage }))
);
const ResetPasswordPage = lazy(() =>
  import("./pages/ResetPasswordPage").then((m) => ({ default: m.ResetPasswordPage }))
);
const StudentDashboard = lazy(() =>
  import("./pages/StudentDashboard").then((m) => ({ default: m.StudentDashboard }))
);
const AdminDashboard = lazy(() =>
  import("./pages/AdminDashboard").then((m) => ({ default: m.AdminDashboard }))
);

function RouteLoadingFallback() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
      Loading page...
    </div>
  );
}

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
      <Footer navigate={navigate} />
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
    initThemeFromStorage();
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
    return (
      <Suspense fallback={<RouteLoadingFallback />}>
        <StudentLoginPage navigate={navigate} />
      </Suspense>
    );
  }
  if (path === "/student-register" || path === "/register") {
    return (
      <Suspense fallback={<RouteLoadingFallback />}>
        <StudentRegisterPage navigate={navigate} />
      </Suspense>
    );
  }
  if (path === "/admin-login") {
    return (
      <Suspense fallback={<RouteLoadingFallback />}>
        <AdminLoginPage navigate={navigate} />
      </Suspense>
    );
  }
  if (path === "/forgot-password") {
    return (
      <Suspense fallback={<RouteLoadingFallback />}>
        <ForgotPasswordPage navigate={navigate} />
      </Suspense>
    );
  }
  if (path === "/reset-password") {
    return (
      <Suspense fallback={<RouteLoadingFallback />}>
        <ResetPasswordPage navigate={navigate} />
      </Suspense>
    );
  }
  if (path === "/student/dashboard" && isAuthenticated && user?.role !== "admin") {
    return (
      <Suspense fallback={<RouteLoadingFallback />}>
        <StudentDashboard navigate={navigate} />
      </Suspense>
    );
  }
  if (path === "/admin/dashboard" && isAuthenticated && user?.role === "admin") {
    return (
      <Suspense fallback={<RouteLoadingFallback />}>
        <AdminDashboard navigate={navigate} />
      </Suspense>
    );
  }

  return <HomePage navigate={navigate} />;
}

export function App() {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <AppRouter />
      </AuthProvider>
    </ErrorBoundary>
  );
}

export default App;
