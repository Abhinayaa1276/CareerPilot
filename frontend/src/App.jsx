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
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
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
    if (nextPath !== window.location.pathname) {
      window.history.pushState({}, "", nextPath);
      setPath(nextPath);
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
        navigate("/login");
      } else if (user?.role === "admin") {
        navigate("/admin/dashboard");
      }
    } else if (path === "/admin/dashboard") {
      if (!isAuthenticated) {
        navigate("/login");
      } else if (user?.role !== "admin") {
        navigate("/student/dashboard");
      }
    } else if ((path === "/login" || path === "/register") && isAuthenticated) {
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

  if (path === "/login") {
    return <LoginPage navigate={navigate} />;
  }
  if (path === "/register") {
    return <RegisterPage navigate={navigate} />;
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
