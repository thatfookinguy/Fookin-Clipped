import { useCallback, useEffect, useState } from "react";
import { getEngineBase } from "../../lib/mx-engine/client";
import { MASCOT_MARK } from "./mascot-mark";

/**
 * Fookin Clipped account — login / register against the engine auth API.
 *
 * Engine contract (app/main.py + app/core/accounts.py):
 *   POST /auth/login    {email, password} -> {token, user}
 *   POST /auth/register {email, password} -> {token, user}
 *   GET  /auth/me       Authorization: Bearer <token> -> user
 *   user = {id, email, plan, clips_used_month, clip_limit, unlimited, is_admin}
 *   Errors are FastAPI style: {detail: "..."} (401 login, 400 register).
 *
 * The token lives in localStorage "mx_token" — the same key the coloring
 * studio already reads and sends. Login is an entry point, not a lockout:
 * the desk stays usable signed-out while the engine allows anonymous use.
 */

export type MxUser = {
  id: string;
  email: string;
  plan: string;
  clips_used_month?: number;
  clip_limit?: number | null;
  unlimited?: boolean;
  is_admin?: boolean;
};

export type MxAccount = {
  user: MxUser | null;
  /** "checking" = validating a saved token; "unverified" = token saved but
   *  the engine could not confirm it (offline / older engine). */
  status: "checking" | "in" | "out" | "unverified";
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
  recheck: () => void;
};

const TOKEN_KEY = "mx_token";

function engineBase(): string {
  return getEngineBase().replace(/\/$/, "");
}

class AuthError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function authFetch(path: string, init?: RequestInit): Promise<any> {
  let res: Response;
  try {
    res = await fetch(`${engineBase()}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    });
  } catch {
    throw new AuthError(
      "Can't reach the Fookin Clipped engine right now. Check your connection and try again — the desk still works without logging in.",
      0,
    );
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 404) {
      throw new AuthError(
        "Login isn't live on the engine yet — it needs its latest update first. The desk still works without logging in.",
        404,
      );
    }
    const detail =
      typeof data?.detail === "string" ? data.detail : "";
    throw new AuthError(detail || `Engine error ${res.status}`, res.status);
  }
  return data;
}

export function useMxAccount(): MxAccount {
  const [user, setUser] = useState<MxUser | null>(null);
  const [status, setStatus] = useState<MxAccount["status"]>(() =>
    typeof window !== "undefined" && localStorage.getItem(TOKEN_KEY)
      ? "checking"
      : "out",
  );

  const validate = useCallback(async () => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) {
      setUser(null);
      setStatus("out");
      return;
    }
    setStatus("checking");
    try {
      const me = (await authFetch("/auth/me", {
        headers: { Authorization: `Bearer ${token}` },
      })) as MxUser;
      setUser(me);
      setStatus("in");
    } catch (e) {
      if (e instanceof AuthError && (e.status === 401 || e.status === 403)) {
        // Token is genuinely invalid/expired — drop it.
        localStorage.removeItem(TOKEN_KEY);
        setUser(null);
        setStatus("out");
      } else {
        // Engine unreachable or too old to answer: keep the saved token,
        // it may still be good once the engine is back / updated.
        setUser(null);
        setStatus("unverified");
      }
    }
  }, []);

  useEffect(() => {
    void validate();
  }, [validate]);

  const submit = useCallback(
    async (path: string, email: string, password: string) => {
      const data = await authFetch(path, {
        method: "POST",
        body: JSON.stringify({ email: email.trim(), password }),
      });
      if (!data?.token || !data?.user) {
        throw new AuthError(
          "The engine answered but didn't return a session. Try again in a moment.",
          0,
        );
      }
      localStorage.setItem(TOKEN_KEY, data.token);
      setUser(data.user as MxUser);
      setStatus("in");
    },
    [],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      try {
        await submit("/auth/login", email, password);
      } catch (e) {
        if (e instanceof AuthError && e.status === 401) {
          throw new AuthError(
            "Wrong email or password — check them and try again.",
            401,
          );
        }
        throw e;
      }
    },
    [submit],
  );

  const register = useCallback(
    (email: string, password: string) =>
      submit("/auth/register", email, password),
    [submit],
  );

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
    setStatus("out");
  }, []);

  return { user, status, login, register, logout, recheck: validate };
}

export function planLabel(user: MxUser): string {
  if (user.unlimited || user.is_admin) return "Owner · Unlimited";
  const plan = user.plan
    ? user.plan.charAt(0).toUpperCase() + user.plan.slice(1)
    : "Free";
  if (typeof user.clip_limit === "number") {
    const used = user.clips_used_month ?? 0;
    return `${plan} · ${used}/${user.clip_limit} clips this month`;
  }
  return plan;
}

export function AccountPanel({ account }: { account: MxAccount }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const { user, status } = account;

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      if (mode === "login") await account.login(email, password);
      else await account.register(email, password);
      setPassword("");
    } catch (ex: any) {
      const msg = ex?.message || "Something went wrong — try again.";
      setErr(msg);
      // Engine says the account already exists: flip to login for them.
      if (mode === "register" && /already exists/i.test(msg)) {
        setMode("login");
      }
    } finally {
      setBusy(false);
    }
  }

  const canSubmit =
    !busy &&
    email.trim().includes("@") &&
    (mode === "login" ? password.length > 0 : password.length >= 8);

  return (
    <div className="mx-account">
      <div className="mx-account-head">
        <img
          src={MASCOT_MARK}
          alt="Fookin Clipped mascot"
          className="mx-account-mark"
        />
        <div>
          <h2>Account</h2>
          <p>Good clips. Zero filter.</p>
        </div>
      </div>

      {status === "checking" && (
        <p className="mx-account-note">Checking your saved login…</p>
      )}

      {status === "in" && user && (
        <div className="mx-account-card">
          <p className="mx-account-signed">You're signed in</p>
          <p className="mx-account-email">{user.email}</p>
          <p className="mx-account-plan">{planLabel(user)}</p>
          <button
            type="button"
            className="mx-btn ghost mx-account-logout"
            onClick={account.logout}
          >
            Log out
          </button>
        </div>
      )}

      {status === "unverified" && (
        <div className="mx-account-card">
          <p className="mx-account-note">
            You have a saved login, but the engine couldn't confirm it just
            now (it may be offline or awaiting its latest update). Your
            session is kept — try again in a bit, or log out and back in.
          </p>
          <div className="mx-account-row">
            <button type="button" className="mx-btn" onClick={account.recheck}>
              Try again
            </button>
            <button
              type="button"
              className="mx-btn ghost"
              onClick={account.logout}
            >
              Log out
            </button>
          </div>
        </div>
      )}

      {(status === "out" || status === "unverified") && (
        <>
          <div className="mx-account-tabs" role="tablist" aria-label="Account">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "login"}
              className={mode === "login" ? "active" : ""}
              onClick={() => {
                setMode("login");
                setErr("");
              }}
            >
              Log in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "register"}
              className={mode === "register" ? "active" : ""}
              onClick={() => {
                setMode("register");
                setErr("");
              }}
            >
              Create account
            </button>
          </div>

          <form onSubmit={onSubmit} className="mx-account-form">
            <label>
              Email
              <input
                type="email"
                autoComplete="email"
                inputMode="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </label>
            <label>
              Password
              <span className="mx-account-password">
                <input
                  type={showPassword ? "text" : "password"}
                  autoComplete={
                    mode === "login" ? "current-password" : "new-password"
                  }
                  placeholder={
                    mode === "register" ? "8+ characters" : "Your password"
                  }
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
                <button
                  type="button"
                  className="mx-account-show"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </span>
            </label>

            {err && (
              <p className="mx-account-error" role="alert">
                {err}
              </p>
            )}

            <button
              type="submit"
              className="mx-account-submit"
              disabled={!canSubmit}
            >
              {busy
                ? mode === "login"
                  ? "Logging in…"
                  : "Creating account…"
                : mode === "login"
                  ? "Log in"
                  : "Create account"}
            </button>
          </form>

          <p className="mx-account-note">
            {mode === "register"
              ? "Free account: 3 clips a month. "
              : ""}
            No account yet? You can keep using the desk signed out — logging
            in ties your plan and usage to you.
          </p>
        </>
      )}
    </div>
  );
}
