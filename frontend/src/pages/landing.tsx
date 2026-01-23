import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Brain, Database, ArrowRight, Shield, Zap, Mail, Loader2 } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { useToast } from "@/hooks/use-toast";

export default function LandingPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isSignUp, setIsSignUp] = useState(false);
  const [showAuth, setShowAuth] = useState(false);
  const [isResetPassword, setIsResetPassword] = useState(false);
  const { login, signup, oauthLogin, resetPassword, isLoggingIn, isSigningUp, isResettingPassword } = useAuth();
  const { toast } = useToast();

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (isResetPassword) {
      resetPassword({ email }, {
        onSuccess: () => {
          toast({ title: "Check your email", description: "We've sent you a password reset link." });
          setIsResetPassword(false);
          setEmail("");
        },
        onError: (err) => toast({ title: "Reset failed", description: err.message, variant: "destructive" })
      });
    } else if (isSignUp) {
      signup({ email, password }, {
        onSuccess: () => {
          toast({ title: "Check your email to confirm your account" });
          setShowAuth(false);
          setEmail("");
          setPassword("");
        },
        onError: (err) => toast({ title: "Sign up failed", description: err.message, variant: "destructive" })
      });
    } else {
      login({ email, password }, {
        onError: (err) => toast({ title: "Login failed", description: err.message, variant: "destructive" })
      });
    }
  };

  const handleGoogleLogin = () => {
    oauthLogin('google');
  };

  return (
    <div className="min-h-screen bg-background text-foreground selection:bg-primary selection:text-white overflow-hidden">
      
      {/* Background Gradients */}
      <div className="fixed inset-0 z-0 pointer-events-none">
        <div className="absolute top-0 left-1/4 w-[500px] h-[500px] bg-primary/10 rounded-full blur-[100px]" />
        <div className="absolute bottom-0 right-1/4 w-[500px] h-[500px] bg-purple-500/10 rounded-full blur-[100px]" />
      </div>

      <nav className="relative z-10 p-6 flex items-center justify-between max-w-7xl mx-auto w-full">
        <div className="flex items-center gap-2 font-bold text-xl tracking-tight">
          <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center text-white shadow-lg shadow-primary/25">
            <Brain className="w-5 h-5" />
          </div>
          Continuum
        </div>
        <Button onClick={() => setShowAuth(true)} variant="outline" className="rounded-full px-6">
          Sign In
        </Button>
      </nav>

      <main className="relative z-10 flex flex-col items-center justify-center text-center px-4 pt-20 pb-32 max-w-5xl mx-auto">
        <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-secondary/50 border border-border text-xs font-medium text-muted-foreground mb-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
          <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
          System Operational v1.0
        </div>

        <h1 className="text-5xl md:text-7xl font-bold tracking-tight mb-8 leading-[1.1] animate-in fade-in slide-in-from-bottom-8 duration-700 delay-100">
          Your Personal <br />
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-primary via-purple-400 to-pink-500">
            Context Engine
          </span>
        </h1>

        <p className="text-xl md:text-2xl text-muted-foreground max-w-2xl mb-12 animate-in fade-in slide-in-from-bottom-8 duration-700 delay-200">
          AI that remembers your relationships, projects, and history—so you don't have to. Connect your email, calendar, and notes.
        </p>

        <div className="flex flex-col sm:flex-row items-center gap-4 animate-in fade-in slide-in-from-bottom-8 duration-700 delay-300">
          <Button
            size="lg"
            className="rounded-full px-8 h-12 text-base shadow-xl shadow-primary/20 hover:shadow-primary/40 transition-all hover:scale-105"
            onClick={() => { setIsSignUp(true); setShowAuth(true); }}
          >
            Get Started <ArrowRight className="ml-2 w-4 h-4" />
          </Button>
          <Button
            size="lg"
            variant="ghost"
            className="rounded-full px-8 h-12 text-base"
            onClick={() => document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth' })}
          >
            How it works
          </Button>
        </div>

        {/* Feature Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 mt-32 w-full text-left animate-in fade-in slide-in-from-bottom-16 duration-1000 delay-500">
          <div className="p-6 rounded-2xl bg-card/50 border border-border/50 hover:bg-card hover:border-border transition-all group">
            <div className="w-12 h-12 rounded-xl bg-blue-500/10 text-blue-500 flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
              <Database className="w-6 h-6" />
            </div>
            <h3 className="text-xl font-semibold mb-2">Universal Ingestion</h3>
            <p className="text-muted-foreground">
              Connects to your existing tools. Emails, documents, and calendar events are automatically indexed.
            </p>
          </div>

          <div className="p-6 rounded-2xl bg-card/50 border border-border/50 hover:bg-card hover:border-border transition-all group">
            <div className="w-12 h-12 rounded-xl bg-purple-500/10 text-purple-500 flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
              <Brain className="w-6 h-6" />
            </div>
            <h3 className="text-xl font-semibold mb-2">Active Memory</h3>
            <p className="text-muted-foreground">
              Extracts facts and entities automatically. Builds a knowledge graph of your personal world.
            </p>
          </div>

          <div className="p-6 rounded-2xl bg-card/50 border border-border/50 hover:bg-card hover:border-border transition-all group">
            <div className="w-12 h-12 rounded-xl bg-green-500/10 text-green-500 flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
              <Shield className="w-6 h-6" />
            </div>
            <h3 className="text-xl font-semibold mb-2">Provenance First</h3>
            <p className="text-muted-foreground">
              Every answer is cited. Click any claim to see the exact email or note it came from.
            </p>
          </div>
        </div>

        {/* How It Works Section */}
        <div id="how-it-works" className="mt-32 w-full scroll-mt-20">
          <h2 className="text-3xl md:text-4xl font-bold text-center mb-4">How It Works</h2>
          <p className="text-muted-foreground text-center mb-16 max-w-2xl mx-auto">
            Three simple steps to build your personal knowledge base
          </p>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            <div className="relative">
              <div className="absolute -left-4 top-0 w-8 h-8 rounded-full bg-primary text-primary-foreground flex items-center justify-center font-bold text-sm">1</div>
              <div className="pl-8">
                <h3 className="text-xl font-semibold mb-3">Connect Your Data</h3>
                <p className="text-muted-foreground">
                  Link your Gmail, Google Calendar, and documents. Continuum securely indexes your data without storing raw content.
                </p>
              </div>
            </div>

            <div className="relative">
              <div className="absolute -left-4 top-0 w-8 h-8 rounded-full bg-primary text-primary-foreground flex items-center justify-center font-bold text-sm">2</div>
              <div className="pl-8">
                <h3 className="text-xl font-semibold mb-3">AI Extracts Facts</h3>
                <p className="text-muted-foreground">
                  Our AI identifies people, projects, dates, and relationships. It builds a knowledge graph unique to your life.
                </p>
              </div>
            </div>

            <div className="relative">
              <div className="absolute -left-4 top-0 w-8 h-8 rounded-full bg-primary text-primary-foreground flex items-center justify-center font-bold text-sm">3</div>
              <div className="pl-8">
                <h3 className="text-xl font-semibold mb-3">Ask Anything</h3>
                <p className="text-muted-foreground">
                  "When did I last talk to Sarah?" or "What's the status of Project X?" Every answer links back to the source.
                </p>
              </div>
            </div>
          </div>

          <div className="mt-16 p-8 rounded-2xl bg-gradient-to-r from-primary/10 via-purple-500/10 to-pink-500/10 border border-border/50 text-center">
            <h3 className="text-2xl font-semibold mb-4">Ready to remember everything?</h3>
            <p className="text-muted-foreground mb-6">Start building your personal context engine today.</p>
            <Button
              size="lg"
              className="rounded-full px-8"
              onClick={() => { setIsSignUp(true); setShowAuth(true); }}
            >
              Get Started Free <ArrowRight className="ml-2 w-4 h-4" />
            </Button>
          </div>
        </div>
      </main>

      {/* Auth Modal */}
      {showAuth && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm" onClick={() => { setShowAuth(false); setIsResetPassword(false); }}>
          <div className="bg-card border border-border rounded-2xl p-8 w-full max-w-md mx-4 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-2xl font-bold mb-6 text-center">
              {isResetPassword ? "Reset Password" : isSignUp ? "Create Account" : "Welcome Back"}
            </h2>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <Input
                  type="email"
                  placeholder="Email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="h-12"
                  required
                />
              </div>
              {!isResetPassword && (
                <div>
                  <Input
                    type="password"
                    placeholder="Password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-12"
                    required
                    minLength={6}
                  />
                </div>
              )}
              {!isSignUp && !isResetPassword && (
                <div className="text-right">
                  <button
                    type="button"
                    className="text-sm text-muted-foreground hover:text-primary"
                    onClick={() => setIsResetPassword(true)}
                  >
                    Forgot password?
                  </button>
                </div>
              )}
              <Button type="submit" className="w-full h-12" disabled={isLoggingIn || isSigningUp || isResettingPassword}>
                {(isLoggingIn || isSigningUp || isResettingPassword) && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                {isResetPassword ? "Send Reset Link" : isSignUp ? "Sign Up" : "Sign In"}
              </Button>
            </form>

            {!isResetPassword && (
              <>
                <div className="relative my-6">
                  <div className="absolute inset-0 flex items-center">
                    <div className="w-full border-t border-border"></div>
                  </div>
                  <div className="relative flex justify-center text-xs uppercase">
                    <span className="bg-card px-2 text-muted-foreground">Or continue with</span>
                  </div>
                </div>

                <Button variant="outline" className="w-full h-12" onClick={handleGoogleLogin}>
                  <svg className="w-5 h-5 mr-2" viewBox="0 0 24 24">
                    <path fill="currentColor" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                    <path fill="currentColor" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                    <path fill="currentColor" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
                    <path fill="currentColor" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
                  </svg>
                  Google
                </Button>
              </>
            )}

            <p className="text-center text-sm text-muted-foreground mt-6">
              {isResetPassword ? (
                <button
                  type="button"
                  className="text-primary hover:underline"
                  onClick={() => setIsResetPassword(false)}
                >
                  Back to Sign In
                </button>
              ) : (
                <>
                  {isSignUp ? "Already have an account?" : "Don't have an account?"}{" "}
                  <button
                    type="button"
                    className="text-primary hover:underline"
                    onClick={() => setIsSignUp(!isSignUp)}
                  >
                    {isSignUp ? "Sign In" : "Sign Up"}
                  </button>
                </>
              )}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
