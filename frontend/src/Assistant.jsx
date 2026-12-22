import React, { useEffect, useRef, useState } from "react";
import {
  AudioLines,
  ArrowUp,
  ArrowUpRight,
  Check,
  ChevronRight,
  Copy,
  FilePenLine,
  GraduationCap,
  Mic,
  Search,
  SlidersHorizontal,
  Square,
  SquarePen,
  Volume2,
  VolumeX,
  X,
  Sparkles,
  FileSearch,
} from "lucide-react";
import { api, useApp, Logo, Select } from "./shared";
import { useCareerlyVoice } from "./useCareerlyVoice";
import "./assistant.css";

const prompts = [
  [Search, "Find my best jobs", "Find jobs that suit my resume"],
  [FileSearch, "Review my resume", "How can I improve my resume?"],
  [FilePenLine, "Draft a cover letter", "Draft a cover letter for my best match"],
  [GraduationCap, "Prepare for an interview", "Practice an interview question for my best match"],
];

function Wave({ moving = false }) {
  return (
    <span className={"career-wave" + (moving ? " live" : "")} aria-hidden="true">
      {[8, 17, 26, 14, 21, 10].map((h, i) => (
        <i key={i} style={{ height: h, animationDelay: i * -0.19 + "s" }} />
      ))}
    </span>
  );
}

function Tool({ title, action, active, children, ...props }) {
  return (
    <button
      type="button"
      title={title}
      aria-label={title}
      onClick={action}
      className={"ca-tool" + (active ? " is-on" : "")}
      {...props}
    >
      {children}
    </button>
  );
}

export default function Assistant({ modal }) {
  const { open } = useApp();
  const [turns, change] = useState([]);
  if (!modal)
    return (
      <button
        type="button"
        className="ask-careerly no-print"
        aria-haspopup="dialog"
        aria-label="Ask Careerly"
        onClick={() => open("assistant")}
      >
        <Wave />
        <span>Ask Careerly</span>
      </button>
    );
  if (modal.type !== "assistant") return null;
  return <Conversation turns={turns} change={change} selected={modal.arg} />;
}

function JobChoice({ job, ask, disabled }) {
  const { open } = useApp();
  return (
    <article className="ca-job">
      <button className="ca-position" onClick={() => open("detail", job)} title="View job details">
        <Logo name={job.company} />
        <span>
          <strong>{job.title}</strong>
          <small>
            {job.company} · {job.location}
          </small>
        </span>
        <ArrowUpRight size={16} />
      </button>
      <div className="ca-reason">
        <span>
          {job.source === "Imported"
            ? "Unverified import"
            : job.score != null
              ? job.score + "% match"
              : job.level}
        </span>
        <button disabled={disabled} onClick={() => ask("Explain my match", job)}>
          Why this job?
        </button>
        <button disabled={disabled} onClick={() => ask("Draft a cover letter", job)}>
          Cover letter
        </button>
      </div>
    </article>
  );
}

function Draft({ content }) {
  const [label, set] = useState("Copy draft");
  const doc = useRef();
  async function copy() {
    try {
      await navigator.clipboard.writeText(content);
      set("Copied");
    } catch {
      const selection = window.getSelection();
      selection.selectAllChildren(doc.current);
      set("Selected · copy manually");
    }
  }
  return (
    <div className="ca-document">
      <div className="ca-between">
        <b>Draft</b>
        <button onClick={copy}>
          {label === "Copied" ? <Check size={14} /> : <Copy size={14} />}
          {label}
        </button>
      </div>
      <div ref={doc}>{content}</div>
    </div>
  );
}

function spokenReply(result) {
  if (result.document) return result.document;
  if (result.method === "Local" && result.jobs.length > 1) {
    const job = result.jobs[0];
    const shared = job.matched?.slice(0, 2).join(" and ");
    return (
      "I'd start with the " +
      job.title +
      " role at " +
      job.company +
      ". " +
      (shared ? "Your experience with " + shared + " fits this role. " : "") +
      "Would you like to compare the top two jobs?"
    );
  }
  return result.text.replaceAll(" · ", ", ");
}

function Answer({ result, voice, index, ask, disabled }) {
  const { open, go } = useApp();
  const { action, jobs } = result;
  const playing = voice.playing === index;
  const actions = {
    jobs: ["Browse jobs", () => go("jobs")],
    settings: ["Account settings", () => open("settings")],
    tracker: ["Open tracker", () => go("tracker")],
    resume: ["My resume", () => go("resume")],
    practice: ["Start mock interview", () => open("setup", jobs[0])],
  };
  return (
    <>
      <div className="ca-answer-head">
        <Wave />
        <b>Careerly</b>
        <span>{result.method}</span>
        <Tool
          title={playing ? "Stop speaking" : "Read reply aloud"}
          disabled={voice.listening}
          action={() => {
            voice.stop();
            if (!playing) voice.speak(spokenReply(result), index);
          }}
        >
          {playing ? <Square size={14} fill="currentColor" /> : <Volume2 size={16} />}
        </Tool>
      </div>
      <div className="ca-answer">{result.text}</div>
      {result.notice && (
        <p className="ca-warning" role="status">
          {result.notice}
        </p>
      )}
      {jobs.map((j) => (
        <JobChoice job={j} key={j.id} ask={ask} disabled={disabled} />
      ))}
      {result.document && <Draft content={result.document} />}
      {action && actions[action] && (
        <button className="ca-action" onClick={actions[action][1]}>
          {actions[action][0]} <ArrowUpRight size={16} />
        </button>
      )}
    </>
  );
}

function GeminiConnection({ connection, update }) {
  const [pending, setPending] = useState(false),
    [error, warn] = useState("");
  const input = useRef();
  async function submit(e) {
    e.preventDefault();
    if (pending) return;
    setPending(true);
    warn("");
    try {
      const disconnect = connection.personal;
      const data = disconnect ? undefined : { key: input.current.value.trim(), free_project: true };
      const next = await api("/assistant/connection", disconnect ? "DELETE" : "POST", data);
      update(next);
    } catch (err) {
      warn(err.message);
    } finally {
      setPending(false);
    }
  }
  return (
    <form onSubmit={submit} className="ca-connect">
      <strong>
        <Sparkles size={16} />
        {connection.connected ? "Gemini connected" : "Connect Gemini"}
      </strong>
      {connection.connected ? (
        <p>
          Gemini 3.1 Flash-Lite answers general questions and understands voice.{" "}
          {connection.personal
            ? "This key is temporary and stays in server memory for up to eight hours."
            : "Manage the server connection in Account settings."}
        </p>
      ) : (
        <>
          <p>
            Get a key from{" "}
            <a href="https://aistudio.google.com/apikey" rel="noopener noreferrer" target="_blank">
              Google AI Studio
            </a>{" "}
            with billing off. Google sets free limits. Your key stays in server memory for this sign-in
            for up to eight hours.
          </p>
          <input
            ref={input}
            type="password"
            autoComplete="off"
            aria-label="Gemini API key"
            placeholder="Gemini API key"
            required
            minLength={20}
            maxLength={256}
          />
          <label className="ca-consent">
            <input type="checkbox" required />
            I’m using a project with billing disabled. Google can process my voice, chat and relevant
            resume details and may use them to improve its products.
          </label>
        </>
      )}
      {error && (
        <p role="alert" className="ca-warning">
          {error}
        </p>
      )}
      {(!connection.connected || connection.personal) && (
        <button className={connection.personal ? "outline" : "primary"} disabled={pending}>
          {pending ? "Checking…" : connection.personal ? "Disconnect Gemini" : "Test and connect"}
        </button>
      )}
    </form>
  );
}
function VoiceSettings({ voice, connection, update }) {
  return (
    <div className="ca-preferences">
      <div className="ca-gender" role="group" aria-label="Speaker">
        {["Female", "Male"].map((v) => (
          <button
            key={v}
            aria-pressed={voice.voice === v}
            onClick={() => {
              voice.stop();
              voice.setVoice(v);
            }}
          >
            <AudioLines size={17} />
            {v}
          </button>
        ))}
      </div>
      <div className="ca-preference-grid">
        <label>
          English voice
          <Select
            aria-label="English voice"
            value={voice.voice}
            onChange={(e) => voice.setVoice(e.target.value)}
          >
            <option value="Female">Female · Neural</option>
            <option value="Male">Male · Neural</option>
            <option value="">Device default</option>
            {voice.voices.map((v, i) => (
              <option value={v.voiceURI} key={v.voiceURI + i}>
                {v.name} ({v.lang})
              </option>
            ))}
          </Select>
        </label>
        <label>
          Speed
          <Select
            aria-label="Speed"
            value={voice.rate}
            onChange={(e) => voice.setRate(Number(e.target.value))}
          >
            {[0.8, 1, 1.2, 1.5].map((v) => (
              <option value={v} key={v}>
                {v}×
              </option>
            ))}
          </Select>
        </label>
      </div>
      <button
        className="ca-action"
        onClick={() =>
          voice.playing === "test"
            ? voice.stop()
            : voice.speak(
                "Hi, I'm Careerly. Let's explore your experience together. What kind of work do you enjoy most?",
                "test",
              )
        }
      >
        <Volume2 size={15} />
        {voice.playing === "test" ? "Stop preview" : "Preview voice"}
      </button>
      <GeminiConnection connection={connection} update={update} />
      <p>
        Tap the mic to review and edit before sending. Hands-free sends automatically and listens again
        after each spoken reply. Say “stop” while listening or tap Stop at any time. Try “Open the second
        job”, “Repeat that” or “Open my tracker”.
      </p>
      <p>
        Chat lasts until you refresh or start a new chat.{" "}
        {connection.connected
          ? "Gemini can receive voice audio, recent messages, skills and project summaries."
          : "Text is processed locally."}{" "}
        {connection.windows
          ? "Windows speech is available locally."
          : "Your browser may use an online speech provider."}
      </p>
    </div>
  );
}

function initialPreferences(feed, jobs) {
  if (!location.hash.startsWith("#jobs?")) return {};
  const params = new URLSearchParams(location.hash.split("?")[1]);
  const country = params.get("country"),
    category = params.get("category");
  return {
    country: Object.hasOwn(feed.countries, country) ? country : "",
    category: jobs.some((j) => j.category === category) ? category : "",
  };
}

function Conversation({ turns, change, selected }) {
  const { close, open, go, user, feed, jobs, resume } = useApp();
  const dialog = useRef(),
    input = useRef(),
    body = useRef(),
    request = useRef(null);
  const [draft, setDraft] = useState(""),
    [pending, wait] = useState(""),
    [error, warn] = useState("");
  const [settings, showSettings] = useState(false);
  const [initial, seed] = useState(() => initialPreferences(feed, jobs));
  const [connection, updateConnection] = useState({ connected: false, ready: false });
  useEffect(() => {
    const abort = new AbortController();
    api("/assistant/connection", "GET", undefined, abort.signal)
      .then((c) => updateConnection({ ...c, ready: true }))
      .catch(() => {
        if (!abort.signal.aborted) updateConnection({ connected: false, ready: true });
      });
    return () => abort.abort();
  }, []);
  const [review, reviewing] = useState(false);
  const voice = useCareerlyVoice((message, version, continuous) => {
    if (continuous && !draft.trim()) return ask(message, null, version);
    voice.stop();
    reviewing(true);
    warn("");
    setDraft((old) => (review ? message : [old.trim(), message].filter(Boolean).join(" ")));
    input.current?.focus();
  }, connection);
  const last = turns.at(-1)?.result;
  const filters = last
    ? last.filters
    : [feed.countries[initial.country], initial.category].filter(Boolean).join(" · ");
  const working = Boolean(pending);
  const sound = voice.playing !== null;
  const talking = voice.loop || voice.listening || sound;
  const focusInput = () => {
    if (window.matchMedia("(pointer:fine)").matches) input.current?.focus({ preventScroll: true });
  };
  useEffect(() => {
    const d = dialog.current;
    d.showModal();
    focusInput();
    if (selected) ask("Explain my match", selected);
    return () => {
      request.current?.abort();
      d.close();
    };
  }, []);
  useEffect(() => {
    const scroll = body.current;
    if (!scroll) return;
    const turn = scroll.lastElementChild;
    if (turn && turn.classList.contains("ca-turn")) scroll.scrollTop = turn.offsetTop - 16;
    else scroll.scrollTop = 0;
  }, [turns, pending, settings]);

  function clear() {
    reviewing(false);
    request.current?.abort();
    request.current = null;
    voice.stop();
    wait("");
    warn("");
    change([]);
    setDraft("");
    showSettings(false);
    seed({});
    focusInput();
  }
  async function ask(message, job = null, voiceVersion) {
    const question =
      last?.method === "Local" &&
      last.jobs.length > 1 &&
      /^(yes|yes please|sure|compare them)[.!]?$/i.test(message.trim())
        ? "Compare the top two"
        : message.trim();
    if (request.current || !question) return;
    if (question.length > 1200) {
      voice.stop();
      warn("Please keep your question under 1,200 characters.");
      return;
    }
    if (voiceVersion === undefined) voice.stop();
    const version = voiceVersion ?? voice.version();
    const shouldRead = voiceVersion !== undefined || voice.auto || (review && message === draft);
    reviewing(false);
    const command = question
      .toLowerCase()
      .replace(/^(?:hey )?careerly[,.]?\s+/, "")
      .replace(/[.!?]+$/, "");
    if (last && /^(?:repeat(?: that)?|read (?:it|that) again|say that again)$/.test(command)) {
      setDraft("");
      voice.speak(spokenReply(last), turns.length - 1, version);
      return;
    }
    // Only internal views are voice commands. Applying and changing account data
    // always require the existing interactive controls.
    const view = command.match(
      /^(?:open|go to) (?:the |my )?(dashboard|tracker|resume|interviews|job matches|account settings|settings|jobs)$/,
    );
    if (view) {
      voice.stop();
      if (view[1].endsWith("settings")) open("settings");
      else go(view[1] === "job matches" ? "jobs" : view[1]);
      return;
    }
    const ordinal = command.match(
      /^open (?:the )?(first|second|third|this|that)(?: job| role| listing| one| option)?$/,
    );
    if (ordinal && last) {
      const idx = ["first", "second", "third"].indexOf(ordinal[1]);
      const id = idx < 0 ? last.state.focus : last.state.shortlist[idx];
      const target = jobs.find((j) => j.id === id);
      if (target) {
        voice.stop();
        open("detail", target);
        return;
      }
    }
    const label = job ? question + " · " + job.title + " at " + job.company : question;
    wait(label);
    warn("");
    showSettings(false);
    if (voiceVersion === undefined) setDraft("");
    const controller = new AbortController();
    request.current = controller;
    try {
      const result = await api(
        "/assistant/chat",
        "POST",
        {
          message: question,
          job_id: job?.id,
          state: last?.state || { filters: initial },
          cloud: connection.connected,
          previous: connection.connected ? turns.slice(-3).map((t) => t.question.slice(0, 1200)) : [],
          previous_replies: connection.connected
            ? turns.slice(-3).map((t) => (t.result.document || t.result.text).slice(0, 1500))
            : [],
        },
        controller.signal,
      );
      if (controller.signal.aborted) return;
      if (result.notice?.includes("disconnected"))
        updateConnection((c) => ({ ...c, connected: false, personal: false }));
      change((old) => [...old, { question: label, result }]);
      if (shouldRead) voice.speak(spokenReply(result), turns.length, version);
    } catch (e) {
      if (controller.signal.aborted) return;
      voice.stop();
      warn(e.message);
      setDraft(question);
    } finally {
      if (request.current === controller) {
        request.current = null;
        wait("");
        focusInput();
      }
    }
  }
  function cancel() {
    request.current?.abort();
    request.current = null;
    wait("");
    voice.stop();
    focusInput();
  }
  const disabled = working || voice.listening;
  return (
    <dialog
      ref={dialog}
      className="career-chat"
      aria-label="Careerly assistant"
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === dialog.current) close();
      }}
    >
      <div className="ca-shell">
        <div className="ca-head">
          <div className="ca-emblem">
            <Wave moving={talking} />
          </div>
          <div className="ca-identity">
            <h2>Careerly</h2>
            <button
              className="ca-model"
              onClick={() => {
                voice.stop();
                showSettings(!settings);
              }}
            >
              {connection.connected ? "Gemini connected" : "Connect Gemini"}
            </button>
          </div>
          <Tool
            title={voice.auto ? "Mute automatic replies" : "Speak typed replies"}
            active={voice.auto}
            aria-pressed={voice.auto}
            action={() => {
              if (voice.auto) voice.stop();
              voice.setAuto(!voice.auto);
            }}
          >
            {voice.auto ? <Volume2 size={18} /> : <VolumeX size={18} />}
          </Tool>
          <Tool
            title="Voice settings"
            active={settings}
            aria-expanded={settings}
            action={() => {
              voice.stop();
              showSettings(!settings);
            }}
          >
            <SlidersHorizontal size={17} />
          </Tool>
          <Tool title="New chat" action={clear}>
            <SquarePen size={17} />
          </Tool>
          <Tool title="Close Careerly" action={close}>
            <X size={21} />
          </Tool>
        </div>
        {filters && !settings && (
          <div className="ca-filters">
            <span>{filters}</span>
            <button
              onClick={() => {
                if (last) ask("Clear filters");
                else seed({});
              }}
              disabled={disabled}
            >
              Clear filters
            </button>
          </div>
        )}
        <div
          className="ca-scroll"
          ref={body}
          role="log"
          aria-label="Careerly conversation"
          aria-live="polite"
        >
          {settings && (
            <VoiceSettings
              voice={voice}
              connection={connection}
              update={(c) => {
                clear();
                updateConnection({ ...c, ready: true });
              }}
            />
          )}
          {!settings && !turns.length && !working && (
            <div className="ca-welcome">
              <div className="ca-orbit">
                <Wave moving={talking} />
              </div>
              <h2>Hi {user.name.trim().split(/\s/)[0]}, how can I help?</h2>
              <p>
                {connection.connected
                  ? "Ask me anything or let’s find your next job together."
                  : resume
                    ? "I can use your resume to find roles, explain matches and help you prepare."
                    : "Tell me a skill, role or country to explore jobs. Add your resume for personalized matches."}
              </p>
              <div className="ca-starters">
                {prompts.map(([Icon, label, message]) => (
                  <button key={label} onClick={() => ask(message)} disabled={disabled}>
                    <span>
                      <Icon size={18} />
                    </span>
                    {label}
                    <ChevronRight size={16} />
                  </button>
                ))}
              </div>
            </div>
          )}
          {!settings &&
            turns.map(({ question, result }, i) => (
              <div className="ca-turn" key={i}>
                <div className="ca-ask">{question}</div>
                <Answer result={result} voice={voice} index={i} ask={ask} disabled={disabled} />
                {i === turns.length - 1 && !working && (
                  <div className="ca-chips">
                    {result.suggestions.map((t) => (
                      <button key={t} disabled={disabled} onClick={() => ask(t)}>
                        {t}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}
          {!settings && working && (
            <div className="ca-turn">
              <div className="ca-ask">{pending}</div>
              <div className="ca-progress">
                <Sparkles size={17} /> Thinking… <button onClick={cancel}>Cancel</button>
              </div>
            </div>
          )}
        </div>
        <div className="ca-foot">
          {review && !voice.listening && (
            <div className="ca-between" style={{ fontSize: 13 }}>
              <span role="status">Check the words, edit and send.</span>
              <button className="link" onClick={() => voice.listen()}>
                Retry
              </button>
              <button
                className="link"
                onClick={() => {
                  setDraft("");
                  reviewing(false);
                }}
              >
                Discard
              </button>
            </div>
          )}
          {(voice.issue || error) && (
            <p role="alert" className="ca-warning">
              {voice.issue || error}
            </p>
          )}
          <div className="ca-between ca-voice">
            {talking ? (
              <>
                <span role="status">
                  <Wave moving />
                  {voice.listening ? voice.heard || "Listening…" : sound ? "Speaking…" : "Voice mode on"}
                </span>
                {voice.canFinish && <button onClick={voice.finish}>Done</button>}
                <button className="ca-stop" onClick={() => voice.stop()}>
                  <Square size={12} fill="currentColor" /> Stop
                </button>
              </>
            ) : (
              <>
                <button
                  onClick={() => {
                    showSettings(false);
                    voice.listen(true);
                  }}
                  disabled={working || !connection.ready}
                >
                  <AudioLines size={16} />
                  Hands-free
                </button>
                <span>
                  {connection.connected
                    ? "Gemini processes voice and chat"
                    : connection.windows
                      ? connection.whisper
                        ? "Whisper · Mic to review"
                        : "Windows · Mic to review"
                      : "Browser may process voice online"}
                </span>
              </>
            )}
          </div>
          <form
            className="ca-input"
            onSubmit={(e) => {
              e.preventDefault();
              ask(draft);
            }}
          >
            <textarea
              rows="1"
              ref={input}
              aria-label="Message Careerly"
              maxLength={1200}
              placeholder={connection.connected ? "Ask Careerly anything…" : "Ask Careerly about jobs…"}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  if (!disabled) ask(draft);
                }
              }}
            />
            <Tool
              title={voice.listening ? "Cancel listening" : "Ask by voice"}
              active={voice.listening}
              disabled={working || !connection.ready}
              action={() => {
                showSettings(false);
                if (voice.listening) voice.stop();
                else voice.listen();
              }}
            >
              <Mic size={19} />
            </Tool>
            <button
              className="ca-send"
              type="submit"
              aria-label="Send message"
              disabled={disabled || !draft.trim()}
            >
              <ArrowUp size={20} />
            </button>
          </form>
        </div>
      </div>
    </dialog>
  );
}
