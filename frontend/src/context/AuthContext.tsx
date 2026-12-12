import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  updatePassword,
  updateProfile,
  type User,
} from "firebase/auth";
import { auth, googleProvider, isFirebaseConfigured } from "../config/firebase";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  configured: boolean;
  loginWithEmail: (email: string, password: string) => Promise<void>;
  registerWithEmail: (email: string, password: string) => Promise<void>;
  loginWithGoogle: () => Promise<void>;
  logout: () => Promise<void>;
  getIdToken: () => Promise<string | null>;
  updateUserAccount: (displayName: string, newPassword?: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(isFirebaseConfigured);

  useEffect(() => {
    if (!auth) {
      setLoading(false);
      return;
    }
    const unsubscribe = onAuthStateChanged(auth, (firebaseUser) => {
      setUser(firebaseUser);
      setLoading(false);
    });
    return unsubscribe;
  }, []);

  const requireAuthClient = () => {
    if (!auth) {
      throw new Error("Firebase is not configured. Add VITE_FIREBASE_* values to frontend/.env.");
    }
    return auth;
  };

  const loginWithEmail = async (email: string, password: string) => {
    await signInWithEmailAndPassword(requireAuthClient(), email, password);
  };

  const registerWithEmail = async (email: string, password: string) => {
    await createUserWithEmailAndPassword(requireAuthClient(), email, password);
  };

  const loginWithGoogle = async () => {
    const client = requireAuthClient();
    if (!googleProvider) {
      throw new Error("Google auth provider is not initialized.");
    }
    await signInWithPopup(client, googleProvider);
  };

  const logout = async () => {
    if (auth) {
      await signOut(auth);
    }
  };

  const getIdToken = async () => {
    if (!user) return null;
    return user.getIdToken();
  };

  const updateUserAccount = async (displayName: string, newPassword?: string) => {
    const client = requireAuthClient();
    const current = client.currentUser;
    if (!current) {
      throw new Error("No authenticated user session found.");
    }
    const trimmedName = displayName.trim();
    if (trimmedName !== (current.displayName || "")) {
      await updateProfile(current, { displayName: trimmedName });
    }
    if (newPassword && newPassword.trim().length > 0) {
      await updatePassword(current, newPassword.trim());
    }
    await current.reload();
    setUser(client.currentUser ? { ...client.currentUser } : null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        configured: isFirebaseConfigured,
        loginWithEmail,
        registerWithEmail,
        loginWithGoogle,
        logout,
        getIdToken,
        updateUserAccount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
