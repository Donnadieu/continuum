import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Brain, Loader2, CheckCircle } from "lucide-react";
import { supabase } from "@/lib/api";
import { useToast } from "@/hooks/use-toast";

export default function ResetPasswordPage() {
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSuccess, setIsSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasSession, setHasSession] = useState(false);
  const { toast } = useToast();

  // Handle the recovery token from the URL
  useEffect(() => {
    const handleRecovery = async () => {
      try {
        // Check if there's already a session (from URL hash token)
        const { data: { session }, error: sessionError } = await supabase.auth.getSession();

        if (sessionError) {
          console.error("Session error:", sessionError);
          setError("Failed to verify recovery link. Please request a new one.");
          setIsLoading(false);
          return;
        }

        if (session) {
          setHasSession(true);
          setIsLoading(false);
          return;
        }

        // If no session, check URL hash for tokens (Supabase puts them there)
        const hashParams = new URLSearchParams(window.location.hash.substring(1));
        const accessToken = hashParams.get("access_token");
        const refreshToken = hashParams.get("refresh_token");
        const type = hashParams.get("type");

        if (accessToken && type === "recovery") {
          // Set the session manually from the tokens
          const { error: setSessionError } = await supabase.auth.setSession({
            access_token: accessToken,
            refresh_token: refreshToken || "",
          });

          if (setSessionError) {
            console.error("Set session error:", setSessionError);
            setError("Recovery link expired or invalid. Please request a new one.");
          } else {
            setHasSession(true);
          }
        } else {
          // No tokens found - link might be expired or invalid
          setError("No recovery session found. Please request a new password reset link.");
        }
      } catch (err) {
        console.error("Recovery error:", err);
        setError("An error occurred. Please request a new password reset link.");
      } finally {
        setIsLoading(false);
      }
    };

    handleRecovery();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!hasSession) {
      setError("No active session. Please request a new password reset link.");
      return;
    }

    if (password !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }

    if (password.length < 6) {
      setError("Password must be at least 6 characters");
      return;
    }

    setIsLoading(true);

    try {
      const { error } = await supabase.auth.updateUser({
        password: password,
      });

      if (error) {
        throw error;
      }

      setIsSuccess(true);
      toast({ title: "Password updated", description: "You can now sign in with your new password." });

      // Sign out and redirect to home after a short delay
      await supabase.auth.signOut();
      setTimeout(() => {
        window.location.href = "/";
      }, 2000);
    } catch (err: any) {
      setError(err.message || "Failed to update password");
      toast({ title: "Error", description: err.message, variant: "destructive" });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-background text-foreground flex items-center justify-center p-4">
      {/* Background Gradients */}
      <div className="fixed inset-0 z-0 pointer-events-none">
        <div className="absolute top-0 left-1/4 w-[500px] h-[500px] bg-primary/10 rounded-full blur-[100px]" />
        <div className="absolute bottom-0 right-1/4 w-[500px] h-[500px] bg-purple-500/10 rounded-full blur-[100px]" />
      </div>

      <div className="relative z-10 w-full max-w-md">
        <div className="flex items-center justify-center gap-2 font-bold text-xl tracking-tight mb-8">
          <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center text-white shadow-lg shadow-primary/25">
            <Brain className="w-5 h-5" />
          </div>
          Continuum
        </div>

        <div className="bg-card border border-border rounded-2xl p-8 shadow-2xl">
          {isLoading ? (
            <div className="text-center py-8">
              <Loader2 className="w-8 h-8 animate-spin mx-auto mb-4 text-primary" />
              <p className="text-muted-foreground">Verifying recovery link...</p>
            </div>
          ) : isSuccess ? (
            <div className="text-center">
              <CheckCircle className="w-16 h-16 text-green-500 mx-auto mb-4" />
              <h2 className="text-2xl font-bold mb-2">Password Updated</h2>
              <p className="text-muted-foreground mb-4">
                Your password has been successfully updated.
              </p>
              <p className="text-sm text-muted-foreground">
                Redirecting you to sign in...
              </p>
            </div>
          ) : !hasSession && error ? (
            <div className="text-center">
              <div className="w-16 h-16 rounded-full bg-destructive/10 text-destructive flex items-center justify-center mx-auto mb-4">
                <span className="text-2xl">!</span>
              </div>
              <h2 className="text-2xl font-bold mb-2">Link Expired</h2>
              <p className="text-muted-foreground mb-6">
                {error}
              </p>
              <a href="/" className="text-primary hover:underline">
                Back to Sign In
              </a>
            </div>
          ) : (
            <>
              <h2 className="text-2xl font-bold mb-2 text-center">Set New Password</h2>
              <p className="text-muted-foreground text-center mb-6">
                Enter your new password below.
              </p>

              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <Input
                    type="password"
                    placeholder="New password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-12"
                    required
                    minLength={6}
                  />
                </div>
                <div>
                  <Input
                    type="password"
                    placeholder="Confirm new password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="h-12"
                    required
                    minLength={6}
                  />
                </div>

                {error && (
                  <p className="text-sm text-destructive text-center">{error}</p>
                )}

                <Button type="submit" className="w-full h-12" disabled={isLoading}>
                  {isLoading && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                  Update Password
                </Button>
              </form>

              <p className="text-center text-sm text-muted-foreground mt-6">
                <a href="/" className="text-primary hover:underline">
                  Back to Sign In
                </a>
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
