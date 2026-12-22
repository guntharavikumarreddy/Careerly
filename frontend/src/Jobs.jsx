import React, { useState, useEffect } from "react";
import {
  ExternalLink,
  Globe2,
  LoaderCircle,
  ShieldCheck,
  Bookmark,
  MapPin,
  Plus,
  RefreshCw,
  Mic,
  AudioLines,
  Search,
  Trash2,
  GripVertical,
  BriefcaseBusiness,
  Check,
} from "lucide-react";
import {
  api,
  useApp,
  useTask,
  Loading,
  Modal,
  Logo,
  Select,
  SearchBox,
  Notice,
  Head,
  Empty,
  Tags,
  fmt,
  statuses,
} from "./shared";

function Match({ score }) {
  return score == null ? null : (
    <span className={"match " + (score < 45 ? "neutral" : score < 70 ? "mid" : "")}>{score}% match</span>
  );
}
export function JobRow({ j, detailed = false }) {
  const { open, apps, track } = useApp();
  const a = apps.find((x) => x.id === j.id);
  function save() {
    if (a && a.status !== "Saved") open("detail", j);
    else if (a?.notes) open("detail", j);
    else track(j, a ? null : "Saved");
  }
  return (
    <article className={"job" + (detailed ? " job-full" : "")}>
      <button className="job-body" onClick={() => open("detail", j)}>
        <Logo name={j.company} />
        <div className="job-text">
          <h3 title={j.title}>{j.title}</h3>
          <div className="subline">
            <span>{j.company}</span>
            <i>•</i>
            <MapPin size={14} />
            <span>{j.location}</span>
          </div>
          {detailed && (
            <div className="job-source">
              {j.category} · {j.level} ·{" "}
              {j.source === "Imported"
                ? "Private import · Unverified"
                : "Employer board · " + fmt(j.published)}
            </div>
          )}
          {!detailed && j.source === "Imported" && (
            <div className="job-source">Private import · Unverified</div>
          )}
          <Tags items={j.skills.length ? j.skills.slice(0, 3) : [j.level]} />
        </div>
        <Match score={j.score} />
      </button>
      <button
        className={"icon bookmark " + (a ? "saved" : "")}
        onClick={save}
        aria-label={
          a ? (a.status === "Saved" ? "Remove bookmark" : "Tracked in " + a.status) : "Save " + j.title
        }
        title={a ? a.status : "Save job"}
      >
        <Bookmark size={20} fill={a ? "currentColor" : "none"} />
      </button>
    </article>
  );
}
function Flag({ code }) {
  const [missing, hide] = useState(false);
  if (!code || code === "XX" || code === "WW" || missing) return <Globe2 size={20} />;
  return <img alt="" className="flag" src={"/flags/" + code + ".svg"} onError={() => hide(true)} />;
}

function initialFilter(key) {
  return new URLSearchParams(location.hash.split("?")[1] || "").get(key) || "";
}
function countBy(items, values) {
  const map = new Map();
  for (const item of items) for (const v of values(item)) map.set(v, (map.get(v) || 0) + 1);
  return map;
}
export function Jobs() {
  const { user, resume, jobs, apps, open, feed, refresh, notify } = useApp();
  const [search, set] = useState(""),
    [loc, where] = useState(""),
    [level, choose] = useState(""),
    [scope, filter] = useState(
      initialFilter("matches") || location.hash.startsWith("#jobs?matches")
        ? "60%+ matches"
        : "All jobs",
    ),
    [count, more] = useState(15);
  const [country, selectCountry] = useState(() => initialFilter("country"));
  const [category, selectCategory] = useState(() => initialFilter("category"));
  const [order, sortBy] = useState(resume ? "Best match" : "Newest first");
  const { run, pending, error } = useTask();
  const names = feed.countries || {};
  const codeName = (c) => names[c] || c;
  const countryCounts = countBy(jobs, (j) => j.countries);
  const codes = [...countryCounts.keys()].sort((a, b) => codeName(a).localeCompare(codeName(b)));
  const top = codes
    .filter((c) => c !== "XX" && c !== "WW")
    .sort((a, b) => countryCounts.get(b) - countryCounts.get(a))
    .slice(0, 5);
  if (country && !top.includes(country) && countryCounts.has(country)) top.splice(4, 1, country);
  const regional = country ? jobs.filter((j) => j.countries.includes(country)) : jobs;
  const categories = countBy(regional, (j) => [j.category]);
  const filtersOn = Boolean(country || category || level || search || loc || scope !== "All jobs");
  const filtered = regional.filter(
    (j) =>
      (!category || j.category === category) &&
      (!level ||
        (level === "My level"
          ? j.level === "Open level" ||
            j.level === (user.role_level === "fresher" ? "Entry level" : "Experienced")
          : j.level === level)) &&
      [j.title, j.company, j.category, ...j.skills]
        .join(" ")
        .toLowerCase()
        .includes(search.toLowerCase().trim()) &&
      [j.location, ...j.countries.map(codeName)]
        .join(" ")
        .toLowerCase()
        .includes(loc.toLowerCase().trim()) &&
      (scope === "All jobs" ||
        (scope === "Imported"
          ? j.source === "Imported"
          : scope === "60%+ matches"
            ? j.score >= 60
            : scope === "Employer listings"
              ? j.source === "Greenhouse"
              : apps.some((a) => j.id === a.id && a.status === "Saved"))),
  );
  if (order === "Newest first") filtered.sort((a, b) => b.published.localeCompare(a.published));
  useEffect(() => {
    more(15);
    const params = new URLSearchParams();
    if (country) params.set("country", country);
    if (category) params.set("category", category);
    if (scope === "60%+ matches") params.set("matches", "1");
    if (location.hash.split("?")[0] === "#jobs") {
      history.replaceState(null, "", "#jobs" + (params.size ? "?" + params : ""));
    }
  }, [country, category, scope, loc, level, search, order]);
  function pick(code) {
    selectCountry(code);
    where("");
    if (category && code && !jobs.some((j) => j.countries.includes(code) && j.category === category))
      selectCategory("");
  }
  function reset() {
    pick("");
    set("");
    choose("");
    filter("All jobs");
    selectCategory("");
  }
  const sync = () =>
    run(async () => {
      await api("/jobs/sync", "POST");
      let res;
      do {
        await new Promise((r) => setTimeout(r, 2300));
        res = await api("/jobs/matched");
      } while (res.syncing);
      await refresh();
      notify(
        res.synced === feed.synced
          ? "No fresh data available. Keeping cached roles."
          : "Employer feeds refreshed.",
      );
    });
  return (
    <>
      <Head
        title="Job matches"
        sub="Explore openings by country and category. We check availability when you open a job."
      >
        {feed.can_sync && (
          <button className="outline" onClick={sync} disabled={pending}>
            <RefreshCw size={16} className={pending ? "spin" : ""} />
            {pending ? "Refreshing…" : "Refresh jobs"}
          </button>
        )}
        <button className="primary" onClick={() => open("add")}>
          <Plus size={18} />
          Add a job
        </button>
      </Head>
      <Notice text={error} />
      <section className="panel discovery">
        <div className="between discovery-title">
          <h2>Browse by country</h2>
          <Select aria-label="Country" value={country} onChange={(e) => pick(e.target.value)}>
            <option value="">All countries</option>
            {codes.map((c) => (
              <option key={c} value={c}>
                {codeName(c)} ({countryCounts.get(c)})
              </option>
            ))}
          </Select>
        </div>
        <div className="country-buttons">
          {["", ...top].map((code) => (
            <button key={code} aria-pressed={country === code} onClick={() => pick(code)}>
              <span className="country-flag">
                <Flag key={code} code={code} />
              </span>
              <span>
                <strong>{code ? codeName(code) : "All countries"}</strong>
                <small>{code ? countryCounts.get(code) : jobs.length} roles</small>
              </span>
            </button>
          ))}
        </div>
        <div className="job-filters">
          <SearchBox value={search} onChange={set} placeholder="Search roles, companies or skills" />
          <Select
            aria-label="Job category"
            value={category}
            onChange={(e) => selectCategory(e.target.value)}
          >
            <option value="">All categories</option>
            {[...categories.keys()].sort().map((name) => (
              <option key={name} value={name}>
                {name} ({categories.get(name)})
              </option>
            ))}
          </Select>
          <SearchBox value={loc} onChange={where} placeholder="City or remote" />
          <Select aria-label="Experience" value={level} onChange={(e) => choose(e.target.value)}>
            <option value="">All levels</option>
            {["My level", "Entry level", "Open level", "Experienced"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </Select>
          <Select aria-label="Job list" value={scope} onChange={(e) => filter(e.target.value)}>
            {["All jobs", "Employer listings", "60%+ matches", "Saved", "Imported"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </Select>
        </div>
      </section>
      <section className="panel results">
        <div className="list-meta">
          <div className="result-count">
            <h2 aria-live="polite">
              {filtered.length} {filtered.length === 1 ? "job" : "jobs"}
              {country && country !== "XX" ? " in " + codeName(country) : ""}
            </h2>
            {filtersOn && (
              <button className="link" onClick={reset}>
                Clear filters
              </button>
            )}
          </div>
          <div className="result-order">
            <span>
              Feed updated{" "}
              {fmt(feed.synced, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}
            </span>
            {resume && (
              <Select aria-label="Sort jobs" value={order} onChange={(e) => sortBy(e.target.value)}>
                <option>Best match</option>
                <option>Newest first</option>
              </Select>
            )}
          </div>
        </div>
        {filtered.slice(0, count).map((j) => (
          <JobRow j={j} key={j.id} detailed />
        ))}
        {!filtered.length && (
          <Empty
            icon={Search}
            title="No matching jobs"
            body="Try another country or a broader category."
          >
            <button className="outline" onClick={reset}>
              Show all jobs
            </button>
          </Empty>
        )}
        {count < filtered.length && (
          <div className="center">
            <button className="outline" onClick={() => more(count + 15)}>
              Show more jobs
            </button>
          </div>
        )}
      </section>
    </>
  );
}

function EmployerLink({ job, application }) {
  const { track, refresh } = useApp();
  const [check, result] = useState(null);
  const [retry, again] = useState(0);
  const [opened, mark] = useState(false);
  const [tracking, setTracking] = useState(false);
  const imported = job.source === "Imported";
  useEffect(() => {
    if (imported) return;
    let active = true,
      timer;
    result(null);
    api("/jobs/" + job.id + "/verify", "POST")
      .then((data) => {
        if (!active) return;
        result(data);
        if (data.status === "closed") refresh().catch(() => {});
        if (data.status === "confirmed") {
          timer = setTimeout(() => {
            if (active) result({ status: "expired" });
          }, 120000);
        }
      })
      .catch((e) => {
        if (active) result({ status: "unavailable", error: e.message });
      });
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [job.id, retry]);
  const status = imported ? "imported" : check?.status;
  const target = imported ? job.url : status === "confirmed" ? check.url : null;
  const messages = {
    expired: "Check availability again before applying.",
    closed: "The employer has removed this posting. Applications are unavailable.",
    unavailable: "We couldn’t check the employer’s board. Please try again before applying.",
    untrusted: "This link did not match the employer’s official listing. Applications are unavailable.",
    offline: "Live checks are off. Turn on job sync to check this opening before applying.",
  };
  const destination = target ? new URL(target) : null;
  const applied = application && application.status !== "Saved";
  async function visit() {
    mark(true);
    if (!application) {
      setTracking(true);
      try {
        await track(job, "Saved", undefined, true);
      } finally {
        setTracking(false);
      }
    }
  }
  return (
    <div className={"apply-area " + (status === "confirmed" ? "confirmed" : "")}>
      {!status ? (
        <div className="row">
          <LoaderCircle className="spin" size={17} />
          Checking the employer’s job board…
        </div>
      ) : (
        <>
          {status === "confirmed" ? (
            <>
              <div className="verification-title">
                <ShieldCheck size={20} />
                Confirmed on {job.company}’s job board
              </div>
              <p className="fine">
                {destination.hostname} · Checked{" "}
                {fmt(check.checked, { hour: "numeric", minute: "2-digit", second: "2-digit" })}
              </p>
              {check.title !== job.title && <p>Current job title — {check.title}</p>}
            </>
          ) : imported ? (
            <>
              <strong>Private import · Unverified</strong>
              <p className="fine">
                {target
                  ? "You added this link to " +
                    destination.hostname +
                    ". Check the destination before sharing your information."
                  : "No application link was added."}
              </p>
            </>
          ) : (
            <>
              <p>{check.error || messages[status]}</p>
              {["unavailable", "expired", "untrusted"].includes(status) && (
                <button className="link" onClick={() => again((n) => n + 1)}>
                  <RefreshCw size={15} />
                  Check again
                </button>
              )}
            </>
          )}
          {target && (
            <>
              <div className="actions wrap">
                <a
                  className={imported ? "outline" : "primary"}
                  target="_blank"
                  rel="noopener noreferrer"
                  href={target}
                  onClick={visit}
                >
                  {imported ? "Open my link" : "Apply on employer site"} <ExternalLink size={16} />
                </a>
                {opened && !applied && (
                  <button className="outline" disabled={tracking} onClick={() => track(job, "Applied")}>
                    <Check size={16} />I applied
                  </button>
                )}
              </div>
              {!applied && (
                <p className="fine">
                  {opened
                    ? "After submitting on the external site, select “I applied” to update your tracker."
                    : "Opening the link saves this job. Submit your application on the external site."}
                </p>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}

export function JobDetails({ job }) {
  const { apps, open, track, close } = useApp();
  const [j, set] = useState(null);
  const { error, run } = useTask();
  const a = apps.find((x) => x.id === job.id);
  const [notes, change] = useState(a?.notes || "");
  useEffect(() => {
    run(async () => set(await api("/jobs/" + job.id)));
  }, [job.id]);
  return (
    <Modal title="Job details" wide>
      {error ? (
        <Notice text={error} />
      ) : !j ? (
        <Loading />
      ) : (
        <>
          <div className="detail-head">
            <Logo name={j.company} />
            <div>
              <h2>{j.title}</h2>
              <p>
                {j.company} · {j.location}
              </p>
            </div>
            <Match score={j.score} />
          </div>
          <EmployerLink job={j} application={a} />
          <div className="actions wrap">
            <button className="outline" onClick={() => open("setup", j)}>
              <Mic size={16} />
              Practice interview
            </button>
            {j.active && (
              <button className="outline" onClick={() => open("assistant", j)}>
                <AudioLines size={16} /> Ask Careerly
              </button>
            )}
            {!a && (
              <button className="outline" onClick={() => track(j, "Saved")}>
                <Bookmark size={16} />
                Save
              </button>
            )}
          </div>
          {a && (
            <div className="soft stack">
              <div className="between">
                <strong>Application tracker</strong>
                <Select
                  aria-label="Application stage"
                  value={a.status}
                  onChange={(e) => track(j, e.target.value)}
                >
                  {statuses.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </Select>
              </div>
              <textarea
                value={notes}
                onChange={(e) => change(e.target.value)}
                rows="2"
                placeholder="Contacts, reminders, next steps…"
                aria-label="Application notes"
                maxLength="3000"
              />
              <div className="between">
                <button
                  className="link danger"
                  onClick={async () => {
                    if (
                      confirm("Remove this job and notes from your tracker?") &&
                      (await track(j, null))
                    )
                      close();
                  }}
                >
                  <Trash2 size={15} />
                  Remove
                </button>
                <button
                  className="link"
                  onClick={() => track(j, a.status, notes)}
                  disabled={notes === a.notes}
                >
                  Save notes
                </button>
              </div>
            </div>
          )}
          {j.matched ? (
            <>
              <div className="stack small">
                <h3>Matched skills</h3>
                {j.matched.length ? (
                  <Tags items={j.matched} tone="yes" />
                ) : (
                  <p>No direct skill matches found.</p>
                )}
              </div>
              <div className="stack small">
                <h3>Skills to review</h3>
                {j.missing.length ? (
                  <Tags items={j.missing} tone="gap" />
                ) : (
                  <p>
                    {j.skills.length
                      ? "All listed skills appear in your resume."
                      : "No specific skills detected."}
                  </p>
                )}
              </div>
              <details>
                <summary>How your match is calculated</summary>
                <p>
                  Skill coverage {j.coverage}% · TF-IDF similarity {j.similarity}% · Title overlap{" "}
                  {j.title_overlap ? "yes" : "no"}
                </p>
                <p>
                  Skills contribute up to 65 points, with reduced weight for fewer than five skills. Text
                  similarity contributes up to 20 points at 30% similarity. A shared title word earns 15
                  points. Without skill tags, we use 80% text similarity and 20% title overlap. This
                  estimates fit, not hiring probability.
                </p>
              </details>
            </>
          ) : (
            <Tags items={j.skills} />
          )}
          <div>
            <h3>Job description</h3>
            <p className="fine">
              {j.source} · {j.category} · {j.level} ·{" "}
              {fmt(j.published, { month: "long", day: "numeric", year: "numeric" })}
            </p>
          </div>
          {j.synced && (
            <p className="fine">
              Description cached{" "}
              {fmt(j.synced, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}.
              Confirm locations and eligibility on the employer’s site.
            </p>
          )}
          <p className="description">{j.description}</p>
        </>
      )}
    </Modal>
  );
}

export function AddJob() {
  const { open, refresh } = useApp();
  const { run, pending, error } = useTask();
  function save(e) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target));
    if (!data.apply_url) delete data.apply_url;
    run(async () => {
      const j = await api("/jobs", "POST", data);
      await refresh();
      open("detail", j);
    });
  }
  return (
    <Modal title="Add a job">
      <form className="stack" onSubmit={save}>
        <p>Paste a listing from any job board. Only your account can see it.</p>
        <label>
          Job title
          <input required name="title" maxLength="180" />
        </label>
        <div className="pair">
          <label>
            Company
            <input required name="company" />
          </label>
          <label>
            Location
            <input required name="location" placeholder="City or remote" />
          </label>
        </div>
        <label>
          Application link (optional)
          <input type="url" name="apply_url" placeholder="https://…" />
        </label>
        <label>
          Job description
          <textarea
            name="description"
            rows="7"
            required
            minLength={40}
            maxLength={15000}
            placeholder="Paste responsibilities and required skills…"
          />
        </label>
        <Notice text={error} />
        <button className="primary" disabled={pending}>
          {pending ? "Analyzing…" : "Analyze job"}
        </button>
      </form>
    </Modal>
  );
}

export function Tracker() {
  const { apps, track, go, open } = useApp();
  const [drag, set] = useState(null);
  return (
    <>
      <Head title="Application tracker" sub="Drag roles between stages or use the menu on each card.">
        <button className="outline" onClick={() => open("add")}>
          <Plus size={17} />
          Add a job
        </button>
        <button className="primary" onClick={() => go("jobs")}>
          <BriefcaseBusiness size={17} />
          Find jobs
        </button>
      </Head>
      <div className="board">
        {statuses.map((s, i) => {
          const list = apps.filter((a) => a.status === s);
          return (
            <section
              key={s}
              className={"lane stage" + i}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                if (drag && drag.status !== s) track(drag, s);
                set(null);
              }}
            >
              <div className="lane-head">
                <i />
                {s}
                <span>{list.length}</span>
              </div>
              {list.map((j) => (
                <div
                  key={j.id}
                  className="ticket panel"
                  draggable
                  onDragStart={(e) => {
                    e.dataTransfer.setData("text/plain", String(j.id));
                    set(j);
                  }}
                  onDragEnd={() => set(null)}
                >
                  <button className="stack small w-full text-left" onClick={() => open("detail", j)}>
                    <div className="between w-full">
                      <Logo name={j.company} />
                      <GripVertical size={16} color="#95a1b3" />
                    </div>
                    <strong>{j.title}</strong>
                    <p>{j.company}</p>
                    <div className="fine">
                      {fmt(j.updated_at)} {j.score != null ? " · " + j.score + "% match" : ""}
                    </div>
                    {j.notes && <p className="note-preview">{j.notes}</p>}
                  </button>
                  <Select
                    value={s}
                    aria-label={"Status for " + j.title}
                    onChange={(e) => track(j, e.target.value)}
                  >
                    {statuses.map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </Select>
                </div>
              ))}
              {!list.length && <div className="dropzone">No roles yet</div>}
            </section>
          );
        })}
      </div>
    </>
  );
}
