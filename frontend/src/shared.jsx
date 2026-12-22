import React, { useEffect, useContext, useState, createContext, useRef } from "react";
import {
  X,
  ChevronDown,
  LoaderCircle,
  FileText,
  Mic,
  BriefcaseBusiness,
  LayoutDashboard,
  Columns3,
  Search,
} from "lucide-react";

export const ctx = createContext(null);
export const useApp = () => useContext(ctx);
export const pages = [
  ["dashboard", "Dashboard", LayoutDashboard],
  ["jobs", "Job matches", BriefcaseBusiness],
  ["tracker", "Tracker", Columns3],
  ["interviews", "Interviews", Mic],
  ["resume", "My resume", FileText],
];
export const statuses = ["Saved", "Applied", "Interview", "Offer", "Rejected"];
export const fmt = (dt, opts = { month: "short", day: "numeric" }) =>
  dt ? new Date(dt + (dt.includes("T") ? "Z" : "T12:00:00")).toLocaleDateString("en-US", opts) : "";
export const initials = (name) =>
  name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((n) => n[0])
    .join("")
    .toUpperCase();

export async function api(path, method = "GET", body, signal) {
  const file = body instanceof FormData;
  const response = await fetch("/api" + path, {
    method,
    signal,
    headers: file || !body ? {} : { "Content-Type": "application/json" },
    body: file ? body : JSON.stringify(body),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw Error("Could not reach Careerly. Check that the local server is running.");
  }
  if (!response.ok) {
    const error = Error(data.detail || "Unable to complete your request. Try again.");
    error.status = response.status;
    if (response.status === 401 && !path.startsWith("/auth") && path !== "/profile")
      window.dispatchEvent(new Event("signed-out"));
    throw error;
  }
  return data;
}
export function useTask() {
  const [pending, set] = useState(false),
    [error, warn] = useState("");
  const lock = useRef(false);
  async function run(fn) {
    if (lock.current) return;
    lock.current = true;
    set(true);
    warn("");
    try {
      await fn();
    } catch (e) {
      warn(e.message);
    } finally {
      lock.current = false;
      set(false);
    }
  }
  return { run, pending, error, warn };
}
export function Brand() {
  return (
    <a className="brand" href="#dashboard">
      <img src="/icon.svg" width="36" height="36" alt="" />
      Careerly
    </a>
  );
}
export function Loading({ label = "Loading…" }) {
  return (
    <div role="status" className="loading">
      <LoaderCircle className="spin" size={20} />
      {label}
    </div>
  );
}
export function Notice({ text }) {
  return text ? (
    <div role="alert" className="notice">
      {text}
    </div>
  ) : null;
}
export function Select({ children, ...props }) {
  return (
    <span className="select">
      <select {...props}>{children}</select>
      <ChevronDown size={15} />
    </span>
  );
}
export function SearchBox({ value, onChange, placeholder }) {
  return (
    <div className="search">
      <Search size={18} />
      <input
        type="search"
        aria-label={placeholder}
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}
export function Modal({ title, children, wide = false, onClose, headerAction, closeLabel = "Close" }) {
  const { close } = useApp(),
    done = onClose || close;
  const ref = useRef();
  useEffect(() => {
    const d = ref.current;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        done();
      }}
      onClick={(e) => {
        if (e.target === ref.current) done();
      }}
      className={wide ? "wide" : ""}
      aria-label={title}
    >
      <div>
        <div className="modal-head">
          <h2>{title}</h2>
          {headerAction}
          <button className="icon" aria-label={closeLabel} title={closeLabel} onClick={done}>
            <X size={20} />
          </button>
        </div>
        <div className="modal-body stack">{children}</div>
      </div>
    </dialog>
  );
}
export function Head({ title, sub, children }) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      <div className="actions">{children}</div>
    </div>
  );
}
const colors = {
  stripe: "#635bff",
  airbnb: "#ff385c",
  reddit: "#ff4500",
  discord: "#5865f2",
  dropbox: "#0061ff",
  coinbase: "#1254fc",
  figma: "#191919",
  gitlab: "#fff5eb",
  databricks: "#fff0ee",
  pinterest: "#e60023",
  cloudflare: "#fff3e4",
};
export function Logo({ name }) {
  const key = name.toLowerCase(),
    color = Object.hasOwn(colors, key) && colors[key];
  return (
    <span className="company-logo" style={{ background: color || "#edf0fb" }}>
      {key === "figma" ? (
        <svg width="21" height="31" viewBox="0 0 20 30">
          <path fill="#f24e1e" d="M5 0h5v10H5A5 5 0 0 1 5 0" />
          <path fill="#ff7262" d="M10 0h5a5 5 0 0 1 0 10h-5" />
          <path fill="#a259ff" d="M5 10h5v10H5a5 5 0 0 1 0-10" />
          <circle fill="#1abcfe" cx="15" cy="15" r="5" />
          <path fill="#0acf83" d="M5 20h5v5a5 5 0 1 1-5-5" />
        </svg>
      ) : color ? (
        <span
          style={{
            maskImage: "url(/brands/" + key + ".svg)",
            background:
              { gitlab: "#fa6426", cloudflare: "#fa9b21", databricks: "#fd3620" }[key] || "white",
          }}
        />
      ) : (
        initials(name)
      )}
    </span>
  );
}
export function Tags({ items, tone = "" }) {
  return (
    <div className={"tags " + tone}>
      {items.map((t) => (
        <span key={t}>{t}</span>
      ))}
    </div>
  );
}
export function Empty({ icon: Icon = BriefcaseBusiness, title, body, children }) {
  return (
    <div className="empty">
      <span className="tile green">
        <Icon size={23} />
      </span>
      <h3>{title}</h3>
      <p>{body}</p>
      {children}
    </div>
  );
}
