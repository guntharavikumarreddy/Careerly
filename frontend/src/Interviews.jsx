import { useCareerlyVoice } from "./useCareerlyVoice";
import React, { useState, useEffect, useRef } from "react";
import {
  Mic,
  Volume2,
  Square,
  Timer,
  Check,
  FileText,
  MessageSquareText,
  Printer,
  Plus,
} from "lucide-react";
import {
  api,
  useApp,
  useTask,
  Loading,
  Modal,
  Logo,
  SearchBox,
  Notice,
  Head,
  Empty,
  fmt,
} from "./shared";

export function Interviews() {
  const { open, sessions } = useApp();
  return (
    <>
      <Head title="Interviews" sub="Practice with a real job description, then review each answer.">
        <button className="primary" onClick={() => open("setup")}>
          <Mic size={17} />
          Start interview
        </button>
      </Head>
      <div className="panel">
        <div className="panel-heading">
          <h2>Interview history</h2>
        </div>
        {!sessions.length && (
          <Empty
            icon={Mic}
            title="Ready for your first session?"
            body="Choose a role and practice at your own pace. Each question builds on your resume and answers."
          />
        )}
        {sessions.map((s) => (
          <button key={s.id} className="history" onClick={() => open("session", s.id)}>
            <Logo name={s.job.company} />
            <div>
              <h3>{s.job.title}</h3>
              <p>
                {s.job.company} · {fmt(s.created)} · {s.method}
              </p>
            </div>
            <strong>{s.score != null ? s.score + " / 10" : ""}</strong>
            <span className="link">{s.state === "REPORT" ? "View report" : "Resume"}</span>
          </button>
        ))}
      </div>
    </>
  );
}

export function Setup({ job }) {
  const { jobs, resume, go, open, close, refresh, user } = useApp();
  const cancelled = useRef(false);
  useEffect(
    () => () => {
      cancelled.current = true;
    },
    [],
  );
  const [chosen, pick] = useState(job || jobs[0]),
    [search, query] = useState(""),
    [mode, set] = useState("voice");
  const { run, pending, error } = useTask();
  const list = jobs.filter((j) =>
    (j.company + " " + j.title).toLowerCase().includes(search.toLowerCase()),
  );
  function start() {
    run(async () => {
      const session = await api("/interviews/start", "POST", {
        job_id: chosen.id,
        resume_id: resume.id,
        mode,
      });
      if (cancelled.current) {
        await api("/interviews/" + session.id + "/end", "POST");
        await refresh();
        return;
      }
      open("session", session.id);
      await refresh();
    });
  }
  return (
    <Modal
      title="Start a mock interview"
      onClose={() => {
        cancelled.current = true;
        close();
      }}
    >
      {!resume ? (
        <Empty
          icon={FileText}
          title="Add your resume first"
          body="The questions will use your projects, skills and the job requirements."
        >
          <button className="primary" onClick={() => go("resume")}>
            Add resume
          </button>
        </Empty>
      ) : (
        <>
          <div className="soft row">
            <FileText size={18} />
            {resume.filename}
          </div>
          <div className="stack small">
            <div className="between">
              <strong>Choose a role</strong>
              <button className="link" onClick={() => open("add")}>
                <Plus size={15} />
                Add a job
              </button>
            </div>
            <SearchBox value={search} onChange={query} placeholder="Find a job or company" />
            <div className="choices">
              {(job && !search && !list.find((j) => j.id === job.id) ? [job, ...list] : list).map(
                (j) => (
                  <button
                    key={j.id}
                    className={"choice " + (chosen?.id === j.id ? "chosen" : "")}
                    onClick={() => pick(j)}
                  >
                    <Logo name={j.company} />
                    <div>
                      <strong>{j.title}</strong>
                      <p>{j.company}</p>
                    </div>
                    {chosen?.id === j.id && <Check size={17} />}
                  </button>
                ),
              )}
              {!list.length && <p>No matching roles</p>}
            </div>
          </div>
          <div className="pair">
            {["voice", "text"].map((m, i) => (
              <button
                key={m}
                className={"outline " + (m === mode ? "chosen" : "")}
                aria-pressed={mode === m}
                onClick={() => set(m)}
              >
                {i ? <MessageSquareText size={16} /> : <Volume2 size={16} />}
                {i ? "Read silently" : "Speak questions"}
              </button>
            ))}
          </div>
          <p className="fine">
            {mode === "voice"
              ? "Questions play aloud. Tap the mic to dictate when supported. Speech processing may use your browser provider’s servers. "
              : " "}
            Type or dictate your answers. Browser speech services may process audio online. End whenever
            you’re ready.{" "}
            {user.gemini ? "Gemini with local fallback." : "Local practice with estimated scores."}
          </p>
          <Notice text={error} />
          <button className="primary" disabled={pending || !chosen} onClick={start}>
            {pending ? "Preparing your first question…" : "Start interview"}
          </button>
        </>
      )}
    </Modal>
  );
}

function Feedback({ data }) {
  return (
    <div className="stack feedback">
      <div className="between">
        <h3>Answer feedback</h3>
        <strong className="score">{data.overall_score} / 10</strong>
      </div>
      <Rubric scores={data} />
      <p>
        <b>Strengths</b>
        {data.strengths}
      </p>
      <p>
        <b>What to improve</b>
        {data.missing_points}
      </p>
      <p>
        <b>Answer guide</b>
        {data.ideal_answer_hint}
      </p>
      <p className="fine">
        {data.method === "Local"
          ? "Local estimate based on vocabulary, structure and evidence. Technical accuracy requires human review."
          : data.method + " assessment"}
      </p>
    </div>
  );
}

function Rubric({ scores }) {
  return (
    <div className="rubric">
      {[
        ["correctness", "Correctness"],
        ["clarity", "Clarity"],
        ["relevance_to_jd", "Relevance"],
      ].map(([key, name]) => (
        <div key={name}>
          <span>{name}</span>
          <strong>{scores[key]}/10</strong>
          <progress max={10} value={scores[key]} />
        </div>
      ))}
    </div>
  );
}
function AnswerBox({
  q,
  auto = false,
  changeAuto,
  ending = false,
  onSubmit,
  pending,
  button = "Submit answer",
}) {
  const { user } = useApp();
  const [text, set] = useState("");
  const voice = useCareerlyVoice(
    (words) => set((old) => [old.trim(), words].filter(Boolean).join(" ").slice(0, 6000)),
    { windows: user.windows, connected: false, dictation: true },
  );
  const playing = voice.playing !== null;
  const active = voice.listening;
  useEffect(() => {
    if (auto) voice.speak(q, "question");
  }, [q, auto]);
  useEffect(() => {
    if (ending) voice.stop();
  }, [ending]);
  return (
    <div className="stack interview-answer">
      <div className="question-audio">
        <button
          className="link"
          disabled={pending || active}
          onClick={() => (playing ? voice.stop() : voice.speak(q, "question"))}
        >
          {playing ? <Square size={14} fill="currentColor" /> : <Volume2 size={17} />}
          {playing ? "Stop speaking" : "Read aloud"}
        </button>
        {changeAuto && (
          <label className="check">
            <input
              type="checkbox"
              checked={auto}
              disabled={pending || active}
              onChange={(e) => {
                voice.stop();
                changeAuto(e.target.checked);
              }}
            />
            Auto-read
          </label>
        )}
      </div>
      <textarea
        rows={5}
        placeholder="Type your answer or select Dictate�"
        aria-label="Your answer"
        maxLength={6000}
        value={text}
        onChange={(e) => set(e.target.value)}
        disabled={pending}
      />
      {active && (
        <div className="row fine" role="status">
          <Mic size={16} />
          {voice.heard || "Listening�"}
        </div>
      )}
      <div className="actions wrap">
        <button
          className="outline"
          disabled={pending}
          onClick={() => (active ? voice.stop() : voice.listen())}
        >
          {active ? <Square size={15} /> : <Mic size={16} />}
          {active ? "Cancel" : "Dictate"}
        </button>
        {voice.canFinish && (
          <button className="outline" onClick={voice.finish}>
            Done
          </button>
        )}
        <button
          className="primary push"
          disabled={!text.trim() || pending || active}
          onClick={() => {
            voice.stop();
            onSubmit(text);
          }}
        >
          {pending ? "Please wait�" : button}
        </button>
      </div>
      <Notice text={voice.issue} />
    </div>
  );
}
function Report({ s }) {
  const { open } = useApp();
  return (
    <>
      <div className="report-score">
        <span>Interview score</span>
        <h1>
          {s.score}
          <small> / 10</small>
        </h1>
        <p>
          {s.job.title} · {s.job.company} · {s.turns.length}{" "}
          {s.turns.length === 1 ? "answer" : "answers"}
        </p>
      </div>
      <Rubric scores={s.rubric} />
      <div className="stack small">
        <h3>Where to focus next</h3>
        {s.practice.map((t, i) => (
          <p key={i}>
            <strong>
              {t.stage} · {t.focus}
            </strong>
            <br />
            {t.hint}
          </p>
        ))}
      </div>
      <div className="stack small">
        <h3>Review your answers</h3>
        {s.turns.map((t, i) => (
          <details key={i}>
            <summary>
              {i + 1}. {t.stage} · {t.feedback.overall_score}/10
            </summary>
            <div className="stack">
              <b>{t.question}</b>
              <p className="soft description">{t.answer}</p>
              <Feedback data={t.feedback} />
            </div>
          </details>
        ))}
      </div>
      <div className="actions wrap no-print">
        <button
          className="outline"
          onClick={() => {
            document.querySelectorAll("dialog details").forEach((d) => (d.open = true));
            window.print();
          }}
        >
          <Printer size={16} />
          Print report
        </button>
        <button className="primary" onClick={() => open("setup", s.job)}>
          Practice again
        </button>
      </div>
    </>
  );
}
export function Session({ id }) {
  const { refresh, close, notify } = useApp();
  const [s, set] = useState();
  const { run, pending, error, warn } = useTask();
  const finish = useTask();
  const ending = useRef(false);
  const active = useRef(true);
  const titleRef = useRef();
  const [read, setRead] = useState(null);
  const url = "/interviews/" + id;

  useEffect(() => {
    active.current = true;
    run(async () => set(await api(url + "/report")));
    return () => {
      active.current = false;
    };
  }, [id]);

  const t = s?.turns.find((x) => !x.feedback);
  const last = s?.turns.filter((x) => x.feedback).at(-1);
  useEffect(() => {
    const heading = titleRef.current;
    if (heading) heading.closest("dialog")?.scrollTo(0, 0);
  }, [t?.id, s?.state]);

  function completed(result) {
    if (active.current) {
      if (result.state === "ENDED") {
        close();
        notify("Interview ended. No answers were scored.");
      } else set(result);
    }
    refresh().catch(() => notify("Interview ended. Reload the page to refresh history."));
  }
  function end() {
    if (ending.current) return;
    ending.current = true;
    warn("");
    window.speechSynthesis?.cancel();
    finish.run(async () => {
      try {
        completed(await api(url + "/end", "POST"));
      } catch (e) {
        ending.current = false;
        throw e;
      }
    });
  }
  function submit(answer) {
    if (ending.current) return;
    if (
      /^\/?(?:quit|exit|end|stop)(?: (?:the |this |my )?(?:mock )?interview)?[.!]?$/i.test(answer.trim())
    ) {
      end();
      return;
    }
    run(async () => {
      try {
        const result = await api(url + "/answer?compact=true", "POST", { turn_id: t.id, answer });
        if (ending.current) return;
        if (result.state === "ASKING") set(result);
        else completed(result);
      } catch (e) {
        if (ending.current) return;
        if (e.status === 409) {
          const current = await api(url + "/report");
          if (current.state === "ASKING") set(current);
          else completed(current);
          return;
        }
        throw e;
      }
    });
  }
  const interviewing = s?.state === "ASKING";
  return (
    <Modal
      title={s?.state === "REPORT" ? "Interview report" : "Mock interview"}
      wide
      closeLabel={interviewing ? "Pause and close" : "Close"}
      headerAction={
        interviewing && (
          <button className="end-interview" onClick={end} disabled={finish.pending}>
            <Square size={12} fill="currentColor" />
            {finish.pending ? "Ending…" : "End interview"}
          </button>
        )
      }
    >
      <Notice text={finish.error || error} />
      {!s ? (
        !error && <Loading />
      ) : s.state === "REPORT" ? (
        <Report s={s} />
      ) : !t ? (
        <p>This interview has ended.</p>
      ) : (
        <>
          <div className="row session-role">
            <Logo name={s.job.company} />
            <div>
              <h3>{s.job.title}</h3>
              <p>
                {s.job.company} · {s.method} questions
              </p>
            </div>
          </div>
          <div
            className="question-block"
            key={t.id}
            ref={titleRef}
            aria-live="polite"
            aria-atomic="true"
          >
            <div className="eyebrow">
              Question {s.answered_count + 1} · {t.stage}
            </div>
            <h2 className="question">{t.question}</h2>
          </div>
          <AnswerBox
            key={t.id}
            q={t.question}
            auto={read ?? s.mode === "voice"}
            changeAuto={setRead}
            ending={finish.pending}
            onSubmit={submit}
            pending={pending || finish.pending}
          />
          <p className="fine session-hint">
            Close to pause. End the interview to finish and review your submitted answers.
          </p>
          {last && (
            <details className="previous-answer" key={last.id}>
              <summary>
                Feedback on question {s.answered_count} · {last.feedback.overall_score}/10
              </summary>
              <div className="stack">
                <strong>{last.question}</strong>
                <p className="soft description">{last.answer}</p>
                <Feedback data={last.feedback} />
              </div>
            </details>
          )}
        </>
      )}
    </Modal>
  );
}

export function Warmup() {
  const { daily, refresh } = useApp();
  const { pending, error, run } = useTask();
  const [time, set] = useState(120);
  useEffect(() => {
    if (daily.answer) return;
    const end = Date.now() + 120000;
    const timer = setInterval(() => {
      const n = Math.ceil((end - Date.now()) / 1000);
      set(Math.max(0, n));
      if (n <= 0) clearInterval(timer);
    }, 500);
    return () => clearInterval(timer);
  }, [daily.answer]);
  const save = (answer) =>
    run(async () => {
      await api("/daily/warmup", "POST", { answer });
      await refresh();
    });
  return (
    <Modal title="Daily warm-up" wide>
      <div className="between">
        <span className="eyebrow">{daily.focus}</span>
        {!daily.answer && (
          <strong className="row">
            <Timer size={17} />
            {Math.floor(time / 60)}:{String(time % 60).padStart(2, "0")}
          </strong>
        )}
      </div>
      <h2 className="question">{daily.question}</h2>
      {daily.answer ? (
        <>
          <p className="soft description">{daily.answer}</p>
          <Feedback data={daily.feedback} />
          <strong>Come back tomorrow for another question.</strong>
        </>
      ) : (
        <>
          {!time && <p>Two minutes are up. You can still finish your answer.</p>}
          <AnswerBox q={daily.question} pending={pending} onSubmit={save} />
        </>
      )}
      <Notice text={error} />
    </Modal>
  );
}
