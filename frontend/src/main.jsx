import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import { InstallCareerly } from "./Account";
import {
  Bell,
  ChevronDown,
  Settings as Gear,
  UserRoundPlus,
  LogOut,
  CheckCircle2,
  Mic,
  Zap,
  X,
} from "lucide-react";
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "./styles.css";
import "./responsive.css";
import "./discovery.css";
import { ctx, api, useApp, pages, Brand, initials, Loading, Notice } from "./shared";
import Dashboard from "./Dashboard";
import { Jobs, Tracker, AddJob, JobDetails } from "./Jobs";
import { Interviews, Setup, Session, Warmup } from "./Interviews";
import { Resume, Settings, Auth } from "./Account";
import Assistant from "./Assistant";

function Nav({ page }) {
  const { user, open, logout, go, daily, sessions } = useApp();
  const [menu, set] = useState(null);
  const container = useRef();
  const unfinished = sessions.filter((s) => s.state !== "REPORT");
  useEffect(() => {
    const outside = (e) => {
      if (!container.current?.contains(e.target) || e.key === "Escape") set(null);
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", outside);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", outside);
    };
  }, []);
  return (
    <header>
      <div className="shell nav">
        <Brand />
        <nav>
          {pages.map(([id, name, Icon]) => (
            <a
              key={id}
              aria-current={page === id ? "page" : undefined}
              href={"#" + id}
              className={page === id ? "current" : ""}
            >
              <Icon size={18} />
              {name}
            </a>
          ))}
        </nav>
        <div className="account" ref={container}>
          <button
            aria-label="Notifications"
            className="icon bell"
            onClick={() => set(menu === "bell" ? null : "bell")}
          >
            <Bell size={21} />
            {(!daily.answer || unfinished.length > 0) && <i />}
          </button>
          <div className="divider" />
          <button
            className="avatar"
            aria-label="Account menu"
            onClick={() => set(menu === "user" ? null : "user")}
          >
            <span>
              {user.photo ? <img src={user.photo} alt="Profile photo" /> : initials(user.name)}
            </span>
            <div>
              <b>{user.name}</b>
              <small>{user.demo ? "Demo account" : user.gemini ? "Gemini enabled" : "Local mode"}</small>
            </div>
            <ChevronDown size={16} />
          </button>
          {menu && (
            <div className="popover panel" onClick={() => set(null)}>
              {menu === "bell" ? (
                <>
                  <strong>Notifications</strong>
                  <button onClick={() => open("daily")}>
                    <Zap size={17} />
                    {daily.answer ? "Review your warm-up" : "Today’s warm-up is ready"}
                  </button>
                  {unfinished.length > 0 && (
                    <button onClick={() => go("interviews")}>
                      <Mic size={17} />
                      Resume an interview
                    </button>
                  )}
                  {user.demo && (
                    <button onClick={() => open("register")}>
                      <UserRoundPlus size={17} />
                      Start your own workspace
                    </button>
                  )}
                </>
              ) : (
                <>
                  {user.demo && (
                    <>
                      <strong>Demo workspace</strong>
                      <button onClick={() => open("register")}>
                        <UserRoundPlus size={17} />
                        Create free account
                      </button>
                      <button onClick={() => open("login")}>Sign in</button>
                    </>
                  )}
                  <button onClick={() => open("settings")}>
                    <Gear size={17} />
                    Account settings
                  </button>
                  <button onClick={() => logout()}>
                    <LogOut size={17} />
                    {user.demo ? "Exit demo" : "Sign out"}
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}

function App() {
  const [demoEnabled, setDemoEnabled] = useState(false);
  const [data, update] = useState(null),
    [busy, setBusy] = useState(true),
    [failure, fail] = useState("");
  const [modal, show] = useState(null),
    [toast, tell] = useState(""),
    [page, navigate] = useState(location.hash.slice(1) || "dashboard");
  const timer = useRef(null);
  const open = (type, arg) => show({ type, arg });
  const close = () => show(null);
  const go = (id) => {
    close();
    location.hash = id;
  };
  function notify(text) {
    clearTimeout(timer.current);
    tell(text);
    timer.current = setTimeout(() => tell(""), 3700);
  }
  const clear = () => {
    update(null);
    close();
    location.hash = "dashboard";
    localStorage.setItem("careerly-signed-out", "1");
  };
  async function load() {
    const user = await api("/profile");
    const resume = await api("/resumes/current");
    const feed = await api("/jobs/matched");
    const [apps, sessions, daily] = await Promise.all(
      ["/applications", "/interviews", "/daily/warmup"].map((p) => api(p)),
    );
    update({ user, resume, feed, jobs: feed.jobs, apps, sessions, daily });
    localStorage.removeItem("careerly-signed-out");
  }
  async function start() {
    setBusy(true);
    fail("");
    try {
      const config = await api("/health");
      setDemoEnabled(config.demo === true);
      if (!config.session) {
        if (!config.demo || localStorage.getItem("careerly-signed-out")) {
          clear();
          return;
        }
        await api("/auth/demo", "POST");
      }
      await load();
    } catch (e) {
      if (e.status === 401) clear();
      else fail(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function logout(remove = false) {
    try {
      if (remove) await api("/profile", "DELETE");
      else await api("/auth/logout", "POST");
      clear();
    } catch (e) {
      notify(e.message);
    }
  }
  async function track(job, status, notes, from_link = false) {
    try {
      if (status) await api("/applications/track", "POST", { job_id: job.id, status, notes, from_link });
      else await api("/applications/" + job.id, "DELETE");
      const apps = await api("/applications");
      update((d) => ({ ...d, apps }));
      notify(
        notes !== undefined
          ? "Notes saved."
          : status
            ? "Tracked in " + apps.find((a) => a.id === job.id).status + "."
            : "Removed from tracker.",
      );
      return true;
    } catch (e) {
      notify(e.message);
      return false;
    }
  }
  useEffect(() => {
    start();
    const nav = () => {
      navigate(location.hash.slice(1) || "dashboard");
      close();
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", nav);
    window.addEventListener("signed-out", clear);
    return () => {
      window.removeEventListener("hashchange", nav);
      window.removeEventListener("signed-out", clear);
    };
  }, []);
  useEffect(() => {
    document.title =
      "Careerly · " + (pages.find((p) => p[0] === page.split("?")[0])?.[1] || "Dashboard");
  }, [page]);
  useEffect(() => {
    if (!data) return;
    const id = setInterval(() => {
      if (!document.hidden)
        api("/profile")
          .then((u) => {
            if (u.today !== data.user.today || u.id !== data.user.id) load().catch(() => {});
          })
          .catch((e) => {
            if (e.status === 401) clear();
          });
    }, 60000);
    return () => clearInterval(id);
  }, [data?.user.id, data?.user.today]);
  const route = page.split("?")[0];
  const Page =
    new Map([
      ["dashboard", Dashboard],
      ["jobs", Jobs],
      ["tracker", Tracker],
      ["interviews", Interviews],
      ["resume", Resume],
    ]).get(route) || Dashboard;
  const dialogs = {
    settings: <Settings />,
    register: <Auth initial="register" />,
    login: <Auth />,
    detail: <JobDetails job={modal?.arg} />,
    add: <AddJob />,
    setup: <Setup job={modal?.arg} />,
    session: <Session id={modal?.arg} />,
    daily: <Warmup />,
  };
  return (
    <ctx.Provider value={{ ...data, load, refresh: load, logout, track, go, open, close, notify }}>
      {busy ? (
        <div className="splash">
          <Brand />
          <Loading label="Opening your workspace…" />
        </div>
      ) : failure ? (
        <div className="splash">
          <Notice text={failure} />
          <button className="primary" onClick={start}>
            Retry
          </button>
        </div>
      ) : data ? (
        <>
          <Nav page={route} />
          <main className="shell main">
            <Page key={page} />
          </main>
          <footer className="shell">
            <InstallCareerly />
            <span>
              Careerly ·{" "}
              {data.user.demo
                ? "Sample profile and activity"
                : data.user.gemini
                  ? "Gemini with local fallback"
                  : "Local analysis"}
            </span>
            {data.user.demo ? (
              <div className="actions">
                <button className="link" onClick={() => open("login")}>
                  Sign in
                </button>
                <button className="link" onClick={() => open("register")}>
                  Create account
                </button>
              </div>
            ) : (
              <button className="link" onClick={() => open("settings")}>
                Account settings
              </button>
            )}
          </footer>
          <Assistant key={[data.user.id, data.user.gemini, data.resume?.id].join("/")} modal={modal} />
          {modal && dialogs[modal.type]}
        </>
      ) : (
        <Auth full demoEnabled={demoEnabled} />
      )}
      {toast && (
        <div className="toast" role="status">
          <CheckCircle2 size={18} />
          {toast}
          <button aria-label="Dismiss" onClick={() => tell("")}>
            <X size={16} />
          </button>
        </div>
      )}
    </ctx.Provider>
  );
}
createRoot(document.getElementById("root")).render(<App />);
