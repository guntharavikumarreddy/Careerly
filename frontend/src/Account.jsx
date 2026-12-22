import React, { useState, useRef } from "react";
import { Upload, FileText, CloudUpload, Pencil, Trash2, BrainCircuit } from "lucide-react";
import {
  api,
  useApp,
  useTask,
  Modal,
  Select,
  Notice,
  Head,
  Empty,
  Tags,
  fmt,
  Brand,
  initials,
} from "./shared";

export function InstallCareerly() {
  const [hidden, hide] = useState(() => !window.isSecureContext ||
    window.matchMedia("(display-mode: standalone)").matches || navigator.standalone);
  const [help, showHelp] = useState(false);
  React.useEffect(() => {
    const installed = () => hide(true);
    window.addEventListener("appinstalled", installed);
    return () => window.removeEventListener("appinstalled", installed);
  }, []);
  if (hidden) return null;
  async function install() {
    const prompt = window.careerlyPrompt;
    if (!prompt) return showHelp(!help);
    window.careerlyPrompt = null;
    try {
      await prompt.prompt();
      if ((await prompt.userChoice).outcome === "accepted") hide(true);
    } catch { showHelp(true); }
  }
  return <div style={{maxWidth:360}}>
    <button type="button" className="link" onClick={install}>Install Careerly</button>
    {help && <p role="status">On Android, open this site in Chrome, tap ⋮ and choose Add to Home screen, then Install. On iPhone, use Safari’s Share menu and Add to Home Screen. On a computer, use the install option in Chrome or Edge.</p>}
  </div>;
}

export function Auth({ initial = "login", full = false, demoEnabled = false }) {
  const { load, open, close } = useApp();
  const [signup, set] = useState(initial === "register");
  const { run, pending, error, warn } = useTask();
  const submit = (e, demo = false) => {
    e.preventDefault();
    const data = demo ? undefined : Object.fromEntries(new FormData(e.currentTarget));
    run(async () => {
      await api("/auth/" + (demo ? "demo" : signup ? "register" : "login"), "POST", data);
      await load();
      close();
      location.hash = signup ? "resume" : "dashboard";
    });
  };
  const title = signup ? "Create your account" : "Sign in to Careerly";
  const form = (
    <form onSubmit={submit} className="stack">
      {signup && (
        <p>Start a private workspace with your own resume, applications and interview history.</p>
      )}
      {signup && (
        <label>
          Full name
          <input name="name" required maxLength={80} autoComplete="name" />
        </label>
      )}
      <label>
        Email
        <input required type="email" name="email" maxLength={254} autoComplete="email" />
      </label>
      <label>
        Password
        <input
          required
          type="password"
          name="password"
          minLength="8"
          maxLength="160"
          placeholder="At least 8 characters"
          autoComplete={signup ? "new-password" : "current-password"}
        />
      </label>
      {signup && (
        <label>
          Career level
          <Select name="role_level">
            <option value="fresher">Student or fresher</option>
            <option value="experienced">Experienced</option>
          </Select>
        </label>
      )}
      <Notice text={error} />
      <button className="primary" disabled={pending}>
        {pending ? "Opening workspace…" : signup ? "Create account" : "Sign in"}
      </button>
      <button
        type="button"
        className="link justify-center"
        onClick={() => {
          set(!signup);
          warn("");
        }}
      >
        {signup ? "Already registered? Sign in" : "New here? Create a free account"}
      </button>
      {full && demoEnabled && (
        <button type="button" className="outline" disabled={pending} onClick={(e) => submit(e, true)}>
          Explore demo
        </button>
      )}
    </form>
  );
  return full ? (
    <main className="auth panel stack">
      <Brand />
      <h2>{title}</h2>
      {form}
      <InstallCareerly />
    </main>
  ) : (
    <Modal title={title}>{form}</Modal>
  );
}

function PhotoSettings() {
  const { user, refresh } = useApp();
  const { run, error, pending } = useTask();
  const input = useRef();
  const [message, setMessage] = useState("");
  function save(file) {
    setMessage("");
    run(async () => {
      if (file) {
        if (file.size > 5 * 1024 * 1024) throw Error("Choose a photo smaller than 5 MB.");
        const body = new FormData();
        body.append("file", file);
        await api("/profile/photo", "POST", body);
      } else await api("/profile/photo", "DELETE");
      await refresh();
      setMessage(file ? "Photo saved." : "Photo removed.");
    });
  }
  return (
    <section className="photo-section">
      <div className="photo-row">
        <div className="photo-preview">
          {user.photo ? <img src={user.photo} alt="Current profile photo" /> : initials(user.name)}
        </div>
        <div className="photo-controls">
          <strong>Profile photo</strong>
          <p className="fine">JPG, PNG or WebP · Up to 5 MB</p>
          <input
            hidden
            ref={input}
            type="file"
            aria-label="Profile photo file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(e) => {
              const file = e.target.files[0];
              if (file) save(file);
              e.target.value = "";
            }}
          />
          <div className="actions wrap">
            <button
              className="outline"
              type="button"
              disabled={pending}
              onClick={() => input.current.click()}
            >
              <Upload size={15} />
              {pending ? "Saving…" : user.photo ? "Change photo" : "Upload photo"}
            </button>
            {user.photo && (
              <button
                type="button"
                className="link danger"
                disabled={pending}
                onClick={() => save(null)}
              >
                Remove photo
              </button>
            )}
          </div>
        </div>
      </div>
      {message && (
        <p className="photo-done" role="status">
          {message}
        </p>
      )}
      {user.demo && (
        <p className="fine">Demo photos are temporary. Create an account to keep your own profile.</p>
      )}
      <Notice text={error} />
    </section>
  );
}
export function Settings() {
  const { user, logout, refresh, notify, close, open } = useApp();
  const { run, error, pending } = useTask();
  const [enabled, set] = useState(user.gemini);
  const save = (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target));
    run(async () => {
      await api("/profile", "PUT", { ...data, gemini: enabled });
      await refresh();
      close();
      notify("Preferences updated.");
    });
  };
  return (
    <Modal title="Account settings">
      <PhotoSettings />
      {user.demo ? (
        <>
          <p>You’re using a sample workspace. Your own account starts with an empty history.</p>
          <button className="primary" onClick={() => open("register")}>
            Create account
          </button>
        </>
      ) : (
        <>
          <form className="stack" onSubmit={save}>
            <p>{user.email}</p>
            <label>
              Name
              <input name="name" required maxLength={80} defaultValue={user.name} />
            </label>
            <label>
              Career level
              <Select name="role_level" defaultValue={user.role_level}>
                <option value="fresher">Student or fresher</option>
                <option value="experienced">Experienced</option>
              </Select>
            </label>
            <div className="soft stack small">
              <label className="check">
                <input
                  type="checkbox"
                  checked={enabled}
                  disabled={!user.available}
                  onChange={(e) => set(e.target.checked)}
                />
                Use Gemini for AI coaching
              </label>
              <p className="fine">
                {user.available
                    ? "Enabling this sends resume content, job descriptions, interview answers, assistant voice clips and recent messages to Google. Free-tier data may be used to improve Google products. Quota and billing depend on the configured key."
                  : "No server key configured. Set GEMINI_API_KEY in backend/.env and restart to enable this option."}
              </p>
              <p className="fine">
                Local analysis works without a key. If Gemini is unavailable, the app switches to local
                analysis. Re-upload your resume to use a different parser.
              </p>
            </div>
            <Notice text={error} />
            <button className="primary" disabled={pending}>
              Save preferences
            </button>
          </form>
          <button
            className="link danger"
            onClick={() => {
              if (
                confirm("Permanently delete your account, resume versions, applications and interviews?")
              )
                logout(true);
            }}
          >
            <Trash2 size={16} />
            Delete account and data
          </button>
        </>
      )}
    </Modal>
  );
}

export function Resume() {
  const { user, resume: r, go, open, refresh, notify } = useApp();
  const { run, pending, error } = useTask();
  const [editing, set] = useState(false),
    [text, update] = useState(user.demo ? "" : r?.text || "");
  const input = useRef();
  function save(file) {
    if (user.demo) {
      open("register");
      return;
    }
    run(async () => {
      let result;
      if (file) {
        const data = new FormData();
        data.append("file", file);
        result = await api("/resumes/upload", "POST", data);
      } else result = await api("/resumes/text", "POST", { text });
      await refresh();
      update(result.text);
      set(false);
      notify("Resume analyzed. Job matches updated.");
    });
  }
  return (
    <>
      <Head
        title="My resume"
        sub="Use your experience and projects to personalize job matches and interviews."
      >
        {r && (
          <button className="primary" onClick={() => go("jobs")}>
            See job matches
          </button>
        )}
      </Head>
      <div className="resume-grid">
        <div className="panel padded stack">
          <h2>{user.demo ? "Add your resume" : r ? "Update resume" : "Upload resume"}</h2>
          {user.demo && (
            <p>This profile is an example. Create your own account to save personal information.</p>
          )}
          <input
            hidden
            type="file"
            ref={input}
            accept=".pdf,.docx"
            onChange={(e) => {
              const f = e.target.files[0];
              if (f) save(f);
              e.target.value = "";
            }}
          />
          <button
            disabled={pending}
            className="drop"
            onClick={() => (user.demo ? open("register") : input.current.click())}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (e.dataTransfer.files[0] && !pending) save(e.dataTransfer.files[0]);
            }}
          >
            <CloudUpload size={36} />
            <b>
              {pending
                ? "Analyzing…"
                : user.demo
                  ? "Create a free account"
                  : "Choose a file or drop it here"}
            </b>
            <span>PDF or DOCX · Up to 5 MB</span>
          </button>
          <button className="link" onClick={() => (user.demo ? open("register") : set(!editing))}>
            <Pencil size={16} />
            {editing ? "Close text editor" : "Paste or edit resume text"}
          </button>
          {editing && (
            <>
              <textarea
                aria-label="Resume text"
                value={text}
                rows={14}
                onChange={(e) => update(e.target.value)}
                placeholder="Include your skills, experience, projects and education."
                maxLength={60000}
              />
              <button
                className="primary"
                disabled={pending || text.trim().length < 40}
                onClick={() => save()}
              >
                Analyze text
              </button>
              <span className="fine">Minimum 40 characters</span>
            </>
          )}
          <Notice text={error} />
          <p className="fine">
            {user.gemini
              ? "Gemini analysis is on. Resume text will be sent to Google."
              : "Local analysis is on. Your resume stays on this server."}{" "}
            Only extracted text and analysis are saved.
          </p>
          <button className="link" onClick={() => open("settings")}>
            <BrainCircuit size={16} />
            AI settings
          </button>
        </div>
        <div className="panel padded stack">
          {!r ? (
            <Empty
              icon={FileText}
              title="Your resume profile"
              body="After upload, review the skills, projects and education extracted from your resume."
            />
          ) : (
            <>
              <div className="detail-head">
                <span className="tile green">
                  <FileText size={21} />
                </span>
                <div>
                  <h3>{r.filename}</h3>
                  <p className="fine">
                    {r.method} analysis · {fmt(r.updated)}
                  </p>
                </div>
              </div>
              <div className="soft pair">
                <div>
                  <span className="fine">Career level</span>
                  <h3 className="capitalize">{r.candidate_level}</h3>
                </div>
                <div>
                  <span className="fine">Experience</span>
                  <h3>{r.years_experience} years</h3>
                </div>
              </div>
              <h3>Skills ({r.core_skills.length})</h3>
              {r.core_skills.length ? (
                <Tags items={r.core_skills} tone="yes" />
              ) : (
                <p>No skills detected. Add a Skills section to your resume.</p>
              )}
              <h3>Projects</h3>
              {r.projects.length ? (
                r.projects.map((p, i) => (
                  <div className="stack small" key={i}>
                    <b>{p.name}</b>
                    <p>{p.summary}</p>
                    <Tags items={p.tech_stack} />
                  </div>
                ))
              ) : (
                <p>No projects detected. Try listing each project under a Projects heading.</p>
              )}
              <div>
                <h3>Education</h3>
                <p>{r.education || "No education details detected."}</p>
              </div>
              <details>
                <summary>View extracted text</summary>
                <p className="description">{r.text}</p>
              </details>
            </>
          )}
        </div>
      </div>
    </>
  );
}
