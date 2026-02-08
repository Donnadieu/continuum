import { Switch, Route, useLocation } from "wouter";
import { queryClient } from "./lib/queryClient";
import { QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "@/components/ui/toaster";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ErrorBoundary } from "@/components/error-boundary";
import { useAuth } from "@/hooks/use-auth";
import { useOnboarding } from "@/hooks/use-onboarding";
import { Loader2 } from "lucide-react";

// Pages
import MemoryPage from "@/pages/memory";
import PeoplePage from "@/pages/people";
import SourcesPage from "@/pages/sources";
import LandingPage from "@/pages/landing";
import OnboardingPage from "@/pages/onboarding";
import ChatPage from "@/pages/chat";
import DashboardPage from "@/pages/dashboard";
import ResetPasswordPage from "@/pages/reset-password";
import NotFound from "@/pages/not-found";
import { Redirect } from "wouter";

function Router() {
  const { user, isLoading: authLoading } = useAuth();
  const { isOnboarded, isLoading: onboardingLoading } = useOnboarding();
  const [location] = useLocation();

  // Handle reset-password route before auth check
  // This allows users to reset their password without being logged in
  if (location === "/reset-password") {
    return <ResetPasswordPage />;
  }

  // Show loading while checking auth
  if (authLoading) {
    return (
      <div className="flex h-screen w-full items-center justify-center bg-background text-primary">
        <Loader2 className="w-8 h-8 animate-spin" />
      </div>
    );
  }

  // Not logged in - show landing page
  if (!user) {
    return <LandingPage />;
  }

  // Loading onboarding status
  if (onboardingLoading) {
    return (
      <div className="flex h-screen w-full items-center justify-center bg-background text-primary">
        <Loader2 className="w-8 h-8 animate-spin" />
      </div>
    );
  }

  // User hasn't completed onboarding - show onboarding wizard
  // Also allow access to /onboarding route directly for OAuth callbacks
  if (!isOnboarded) {
    return <OnboardingPage />;
  }

  // User is authenticated and onboarded - show main app
  return (
    <Switch>
      <Route path="/">{() => <Redirect to="/chat" />}</Route>
      <Route path="/chat" component={ChatPage} />
      <Route path="/dashboard" component={DashboardPage} />
      <Route path="/memory" component={MemoryPage} />
      <Route path="/people" component={PeoplePage} />
      <Route path="/sources" component={SourcesPage} />
      <Route path="/onboarding" component={OnboardingPage} />
      <Route component={NotFound} />
    </Switch>
  );
}

function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider>
          <Router />
          <Toaster />
        </TooltipProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;
