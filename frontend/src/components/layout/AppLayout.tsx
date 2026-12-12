import { useEffect, useState, type FormEvent } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  CheckCircle2,
  FileSearch,
  KeyRound,
  LayoutDashboard,
  Leaf,
  Loader2,
  LogOut,
  Menu,
  Server,
  User,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { SimulatedDataBadge } from "./SimulatedDataBadge";

const navItems = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/datacenter", label: "Simulated Data Center", icon: Server, end: false },
  { to: "/rag", label: "RAG Explorer", icon: FileSearch, end: false },
];

export function AppLayout() {
  const { user, logout, updateUserAccount } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [displayName, setDisplayName] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [profileSuccess, setProfileSuccess] = useState<string | null>(null);

  useEffect(() => {
    if (profileOpen) {
      setDisplayName(user?.displayName || "");
      setNewPassword("");
      setConfirmPassword("");
      setProfileError(null);
      setProfileSuccess(null);
    }
  }, [profileOpen, user]);

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setProfileError(null);
    setProfileSuccess(null);

    if (newPassword && newPassword.length < 6) {
      setProfileError("New password must be at least 6 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setProfileError("Passwords do not match.");
      return;
    }

    setSavingProfile(true);
    try {
      await updateUserAccount(displayName, newPassword || undefined);
      setProfileSuccess("Account details updated successfully.");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to update account.";
      if (msg.includes("requires-recent-login")) {
        setProfileError("For security, please sign out and sign back in before changing your password.");
      } else {
        setProfileError(msg);
      }
    } finally {
      setSavingProfile(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col">
      {/* Clean Top Navigation */}
      <header className="sticky top-0 z-40 bg-card/95 backdrop-blur border-b border-borderSubtle shadow-soft">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <NavLink to="/" className="flex items-center gap-2.5 shrink-0">
              <div className="h-9 w-9 rounded-xl bg-softMint border border-seafoam flex items-center justify-center">
                <Leaf className="h-5 w-5 text-successGreen" />
              </div>
              <div>
                <div className="font-semibold text-sm text-ink leading-tight">EcoNexus AI</div>
                <div className="text-[11px] text-mutedInk leading-tight">
                  Sustainability Intelligence
                </div>
              </div>
            </NavLink>

            <nav className="hidden md:flex items-center gap-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      `inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-sm transition-colors ${
                        isActive
                          ? "bg-softMint text-deepOcean font-medium border border-seafoam"
                          : "text-mutedInk hover:text-ink hover:bg-canvas"
                      }`
                    }
                  >
                    <Icon className="h-4 w-4" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </nav>
          </div>

          <div className="hidden md:flex items-center gap-3">
            <SimulatedDataBadge label="Simulated Operational Data" />
            <div className="h-5 w-px bg-borderSubtle" />
            <button
              type="button"
              onClick={() => setProfileOpen(true)}
              title="Edit profile & password"
              className="flex items-center gap-2 px-2.5 py-1.5 rounded-xl bg-canvas border border-borderSubtle hover:border-ocean text-xs text-mutedInk transition-colors"
            >
              <User className="h-3.5 w-3.5 text-ocean" />
              <span className="max-w-[160px] truncate text-ink font-medium">
                {user?.displayName || user?.email || user?.uid}
              </span>
            </button>
            <button
              onClick={logout}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-canvas border border-borderSubtle hover:border-ocean text-xs font-medium text-ink transition-colors"
            >
              <LogOut className="h-3.5 w-3.5 text-mutedInk" />
              Sign out
            </button>
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            className="md:hidden p-2 rounded-xl border border-borderSubtle text-ink"
            aria-label="Toggle menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileOpen && (
          <div className="md:hidden border-t border-borderSubtle bg-card px-4 py-3 space-y-2">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm ${
                      isActive
                        ? "bg-softMint text-deepOcean font-medium"
                        : "text-mutedInk hover:bg-canvas"
                    }`
                  }
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
            <div className="pt-2 border-t border-borderSubtle flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  setProfileOpen(true);
                }}
                className="flex items-center gap-1.5 text-xs text-ink font-medium truncate hover:text-ocean"
              >
                <User className="h-3.5 w-3.5 text-ocean shrink-0" />
                <span className="truncate">{user?.displayName || user?.email || user?.uid}</span>
              </button>
              <button
                onClick={logout}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-canvas border border-borderSubtle text-xs text-ink shrink-0"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </button>
            </div>
          </div>
        )}
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-8">
        <Outlet />
      </main>

      {profileOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 backdrop-blur-sm p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="profile-modal-title"
        >
          <div className="w-full max-w-md bg-card border border-borderSubtle rounded-2xl shadow-lg p-6 space-y-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="h-9 w-9 rounded-xl bg-softMint border border-seafoam flex items-center justify-center">
                  <User className="h-4 w-4 text-deepOcean" />
                </div>
                <div>
                  <h2 id="profile-modal-title" className="text-base font-semibold text-ink">
                    Account Settings
                  </h2>
                  <p className="text-xs text-mutedInk">Update your username and password</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setProfileOpen(false)}
                className="p-1.5 rounded-lg text-mutedInk hover:text-ink hover:bg-canvas transition-colors"
                aria-label="Close modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSaveProfile} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-mutedInk mb-1">Email</label>
                <input
                  type="email"
                  value={user?.email || ""}
                  disabled
                  className="w-full px-3.5 py-2 rounded-xl bg-canvas border border-borderSubtle text-sm text-mutedInk cursor-not-allowed"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-ink mb-1">Username / Display Name</label>
                <input
                  type="text"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="Enter display name"
                  className="w-full px-3.5 py-2 rounded-xl bg-card border border-borderSubtle focus:border-ocean focus:outline-none text-sm text-ink"
                />
              </div>

              <div className="pt-2 border-t border-borderSubtle space-y-3">
                <div className="flex items-center gap-1.5 text-xs font-medium text-ink">
                  <KeyRound className="h-3.5 w-3.5 text-ocean" />
                  <span>Change Password (optional)</span>
                </div>
                <input
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="New password (min 6 characters)"
                  className="w-full px-3.5 py-2 rounded-xl bg-card border border-borderSubtle focus:border-ocean focus:outline-none text-sm text-ink"
                />
                <input
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Confirm new password"
                  className="w-full px-3.5 py-2 rounded-xl bg-card border border-borderSubtle focus:border-ocean focus:outline-none text-sm text-ink"
                />
              </div>

              {profileError && (
                <div className="p-3 rounded-xl bg-errorRed/10 border border-errorRed/30 text-xs text-errorRed">
                  {profileError}
                </div>
              )}

              {profileSuccess && (
                <div className="p-3 rounded-xl bg-successGreen/10 border border-successGreen/30 text-xs text-successGreen flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>{profileSuccess}</span>
                </div>
              )}

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setProfileOpen(false)}
                  className="px-4 py-2 rounded-xl bg-canvas border border-borderSubtle text-xs font-medium text-ink hover:border-ocean transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingProfile}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-ocean hover:bg-deepOcean disabled:opacity-50 text-white text-xs font-medium transition-colors"
                >
                  {savingProfile && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
