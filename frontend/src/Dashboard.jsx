import React, { useState } from "react";
import {
  BriefcaseBusiness,
  Send,
  Mic,
  Flame,
  Upload,
  ChartNoAxesCombined,
  Zap,
  Timer,
  AudioLines,
} from "lucide-react";
import { ResponsiveContainer, AreaChart, Area, Tooltip, XAxis, YAxis, CartesianGrid } from "recharts";
import { Head, useApp, Select, Empty, fmt, statuses } from "./shared";
import { JobRow } from "./Jobs";

function Spark({ data, tone }) {
  const id = "spark-" + tone;
  const min = Math.min(...data),
    max = Math.max(...data);
  const points = data.map((n, i) => [
    2 + (i * 96) / (data.length - 1),
    35 - ((n - min) / (max - min || 1)) * 30,
  ]);
  const d = points.reduce((s, [x, y], i) => {
    if (!i) return "M" + x + " " + y;
    const [prev, py] = points[i - 1],
      mid = (prev + x) / 2;
    return s + " C" + mid + " " + py + " " + mid + " " + y + " " + x + " " + y;
  }, "");
  return (
    <svg className={"spark " + tone} viewBox="0 0 100 44" aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="currentColor" stopOpacity=".22" />
          <stop offset="100%" stopColor="currentColor" stopOpacity=".01" />
        </linearGradient>
      </defs>
      <path d={d + " L98 44H2Z"} fill={"url(#" + id + ")"} />
      <path d={d} stroke="currentColor" strokeWidth="2.4" fill="none" strokeLinecap="round" />
    </svg>
  );
}
function Stat({ icon: Icon, tone, label, n, unit, detail, data, onClick }) {
  return (
    <button onClick={onClick} className="stat panel">
      <div className="stat-top">
        <span className={"tile " + tone}>
          <Icon size={20} strokeWidth={2.1} />
        </span>
        {label}
      </div>
      <div className="amount">
        {n}
        {unit && <small>{unit}</small>}
      </div>
      <div className="fine">{detail}</div>
      {data.length > 1 && <Spark data={data} tone={tone} />}
    </button>
  );
}
function Progress({ scores }) {
  const [period, set] = useState(30);
  const data = [...scores]
    .reverse()
    .filter((s) => Date.now() - Date.parse(s.finished + "Z") < period * 86400000)
    .map((s) => ({ day: fmt(s.finished), score: s.score }));
  return (
    <div className="panel progress">
      <div className="between">
        <h2>Interview progress</h2>
        <Select
          aria-label="Interview progress period"
          value={period}
          onChange={(e) => set(+e.target.value)}
        >
          {[7, 30, 90].map((n) => (
            <option key={n} value={n}>
              {n} days
            </option>
          ))}
        </Select>
      </div>
      {data.length ? (
        <>
          <div className="legend">
            <i />
            Interview score
          </div>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <AreaChart data={data} margin={{ top: 9, bottom: 0, left: 0, right: 18 }}>
                <defs>
                  <linearGradient id="progress" x1="0" x2="0" y1="0" y2="1">
                    <stop offset="0%" stopColor="#12b48c" stopOpacity={0.23} />
                    <stop offset="100%" stopColor="#12b48c" stopOpacity={0.015} />
                  </linearGradient>
                </defs>
                <CartesianGrid vertical={false} strokeDasharray="4 4" stroke="#e4e9ef" />
                <XAxis
                  dataKey="day"
                  tickLine={false}
                  axisLine={false}
                  tickMargin={10}
                  minTickGap={16}
                  interval="preserveStartEnd"
                  tick={{ fontSize: 12, fill: "#718095" }}
                />
                <YAxis
                  width={29}
                  tickLine={false}
                  axisLine={false}
                  ticks={[0, 2, 4, 6, 8, 10]}
                  domain={[0, 10]}
                  tick={{ fontSize: 12, fill: "#718095" }}
                />
                <Tooltip
                  contentStyle={{ borderRadius: 12, fontSize: 13 }}
                  formatter={(v) => [v + " / 10", "Score"]}
                />
                <Area
                  dataKey="score"
                  type="monotone"
                  fill="url(#progress)"
                  stroke="#00a37f"
                  strokeWidth={2.8}
                  dot={{ r: 3.2, strokeWidth: 1.8, stroke: "white", fill: "#00a37f" }}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </>
      ) : (
        <Empty
          icon={ChartNoAxesCombined}
          title="No scores yet"
          body="Complete a mock interview to chart your progress here."
        />
      )}
    </div>
  );
}
export default function Dashboard() {
  const { jobs, apps, user, sessions, daily, open, resume, go } = useApp();
  const top = jobs.filter((j, i) => jobs.findIndex((x) => x.company === j.company) === i).slice(0, 5);
  const strong = jobs.filter((j) => j.score >= 60);
  const scores = sessions
    .filter((s) => s.state === "REPORT")
    .sort((a, b) => b.finished.localeCompare(a.finished));
  const applied = apps.filter((a) => a.applied_at);
  const recent = (arr) =>
    arr.filter((d) => Date.now() - new Date(d + "Z").getTime() < 7 * 86400000).length;
  const counts = (arr, span) =>
    Array.from(
      { length: 10 },
      (_, i) =>
        arr.filter((d) => {
          const age = (Date.now() - Date.parse(d + "Z")) / 86400000;
          return age >= span * (9 - i) && age < span * (10 - i);
        }).length,
    );
  const newJobs = recent(strong.map((j) => j.published));
  const newApps = recent(applied.map((j) => j.applied_at));
  const diff = scores.length >= 2 ? (scores[0].score - scores[1].score).toFixed(1) : null;
  const demo = user.demo;
  return (
    <>
      <Head
        title={
          <>
            Welcome back, {user.name.split(" ")[0]}{" "}
            <span className="wave" role="img" aria-label="waving hand">
              👋
            </span>
          </>
        }
        sub={
          demo ? (
            <>
              You’re exploring a demo.{" "}
              <button className="signup-link" onClick={() => open("register")}>
                Create your free account
              </button>{" "}
              to get personal matches.
            </>
          ) : (
            "Here’s an overview of your job search and interview progress."
          )
        }
      >
        <button className="outline" onClick={() => go("resume")}>
          <Upload size={17} />
          Upload resume
        </button>
        <button className="primary" onClick={() => open("setup")}>
          <Mic size={18} />
          Start interview
        </button>
      </Head>
      <section className="stats">
        <Stat
          tone="green"
          icon={BriefcaseBusiness}
          n={resume ? strong.length : jobs.length}
          label={resume ? "Job matches" : "Open jobs"}
          data={counts(
            (resume ? strong : jobs).map((j) => j.published),
            7,
          )}
          onClick={() => go(resume && strong.length ? "jobs?matches" : "jobs")}
          detail={
            resume ? (
              <>
                <b>+{newJobs}</b> this week
              </>
            ) : (
              "Add a resume to match"
            )
          }
        />
        <Stat
          tone="blue"
          icon={Send}
          label="Applications"
          n={applied.length}
          detail={
            <>
              <b>+{newApps}</b> this week
            </>
          }
          data={counts(
            applied.map((a) => a.applied_at),
            3,
          )}
          onClick={() => go("tracker")}
        />
        <Stat
          tone="violet"
          icon={AudioLines}
          label="Interview score"
          n={scores[0]?.score ?? "–"}
          unit="/10"
          data={scores
            .slice(0, 11)
            .reverse()
            .map((a) => a.score)}
          detail={
            diff ? (
              <>
                <b className={diff < 0 ? "negative" : ""}>
                  {diff > 0 ? "+" : ""}
                  {diff}
                </b>{" "}
                vs. last session
              </>
            ) : (
              "Latest interview"
            )
          }
          onClick={() => go("interviews")}
        />
        <Stat
          tone="orange"
          icon={Flame}
          label="Daily streak"
          n={user.streak}
          unit={user.streak === 1 ? " day" : " days"}
          detail={daily.score != null ? "Warm-up complete" : "Keep it going!"}
          data={[]}
          onClick={() => open("daily")}
        />
      </section>
      <section className="dashboard">
        <div className="panel jobs-panel">
          <div className="between panel-heading">
            <h2>{resume ? "Top job matches" : "Explore jobs"}</h2>
            <button className="link" onClick={() => go("jobs")}>
              View all jobs
            </button>
          </div>
          {top.map((j) => (
            <JobRow j={j} key={j.id} />
          ))}
          {!top.length && <Empty title="No listings yet" body="Add a job description to get started." />}
        </div>
        <div className="side">
          <section className="daily">
            <img src="/target.svg" alt="" />
            <div className="eyebrow">
              <Zap size={16} fill="currentColor" />
              Daily warm-up
            </div>
            <h2>{daily.score != null ? "Challenge complete!" : "Ready for a quick challenge?"}</h2>
            <div className="time">
              <Timer size={16} />
              {daily.score != null ? daily.score + " / 10 points" : "1 question  ·  2 min"}
            </div>
            <button className="primary" onClick={() => open("daily")}>
              {daily.score != null ? "View feedback" : "Start warm-up"}
            </button>
          </section>
          <Progress scores={scores} />
        </div>
      </section>
      <section className="panel overview">
        <div className="between">
          <h2>Application overview</h2>
          <button className="link" onClick={() => go("tracker")}>
            Open tracker
          </button>
        </div>
        <div className="overview-items">
          {statuses.map((s, i) => (
            <div key={s} className={"stage" + i}>
              <i />
              {s}
              <strong>{apps.filter((a) => a.status === s).length}</strong>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
