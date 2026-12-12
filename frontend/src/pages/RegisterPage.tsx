import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle, Leaf, Lock, Mail } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function RegisterPage() {
  const { registerWithEmail, loginWithGoogle, configured } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await registerWithEmail(email, password);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to register.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleGoogle = async () => {
    setError(null);
    setSubmitting(true);
    try {
      await loginWithGoogle();
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Google sign-in failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas flex items-center justify-center px-4">
      <div className="w-full max-w-md bg-card border border-borderSubtle rounded-2xl p-8 shadow-pill">
        <div className="flex items-center gap-3 mb-6">
          <div className="h-10 w-10 rounded-xl bg-softMint border border-seafoam flex items-center justify-center">
            <Leaf className="h-5 w-5 text-successGreen" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-ink">Create EcoNexus Account</h1>
            <p className="text-xs text-mutedInk">
              Protected access to sustainability intelligence
            </p>
          </div>
        </div>

        {!configured && (
          <div className="mb-5 p-3 rounded-xl bg-warmSand border border-amber-300 text-deepOcean text-xs flex gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600" />
            <span>
              Firebase Web SDK is not configured yet. Add <code>VITE_FIREBASE_*</code> keys to{" "}
              <code>frontend/.env</code>.
            </span>
          </div>
        )}

        {error && (
          <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-ink mb-1.5">Email</label>
            <div className="relative">
              <Mail className="h-4 w-4 text-mutedInk absolute left-3 top-2.5" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="operator@econexus.ai"
                className="w-full pl-9 pr-3 py-2 bg-canvas border border-borderSubtle rounded-xl text-sm text-ink focus:outline-none focus:border-ocean"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-ink mb-1.5">Password</label>
            <div className="relative">
              <Lock className="h-4 w-4 text-mutedInk absolute left-3 top-2.5" />
              <input
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 6 characters"
                className="w-full pl-9 pr-3 py-2 bg-canvas border border-borderSubtle rounded-xl text-sm text-ink focus:outline-none focus:border-ocean"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-ink mb-1.5">Confirm Password</label>
            <div className="relative">
              <Lock className="h-4 w-4 text-mutedInk absolute left-3 top-2.5" />
              <input
                type="password"
                required
                minLength={6}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Repeat password"
                className="w-full pl-9 pr-3 py-2 bg-canvas border border-borderSubtle rounded-xl text-sm text-ink focus:outline-none focus:border-ocean"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting || !configured}
            className="w-full py-2.5 rounded-xl bg-ocean hover:bg-deepOcean disabled:opacity-50 text-white font-medium text-sm transition-colors"
          >
            {submitting ? "Creating account..." : "Create account"}
          </button>
        </form>

        <div className="my-5 flex items-center gap-3">
          <div className="h-px flex-1 bg-borderSubtle" />
          <span className="text-xs text-mutedInk">or</span>
          <div className="h-px flex-1 bg-borderSubtle" />
        </div>

        <button
          type="button"
          onClick={handleGoogle}
          disabled={submitting || !configured}
          className="w-full py-2.5 rounded-xl bg-canvas hover:bg-softMint/50 border border-borderSubtle disabled:opacity-50 text-ink text-sm font-medium transition-colors"
        >
          Continue with Google
        </button>

        <p className="mt-6 text-center text-xs text-mutedInk">
          Already have an account?{" "}
          <Link to="/login" className="text-ocean font-medium hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
