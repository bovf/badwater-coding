import { createHash } from "node:crypto";
import { existsSync, lstatSync, readFileSync, realpathSync } from "node:fs";
import { dirname, join } from "node:path";

export { locate, getStatus, formatStatus };

const begin = "<!-- badwater-coding:begin -->";
const end = "<!-- badwater-coding:end -->";
const core = ["README.md", "rules.md", "codestyle.md", "guidelines.md", "documentation.md"];

function read(file) {
  const stat = lstatSync(file);
  if (!stat.isFile() || stat.size > 1024 * 1024 || realpathSync(file) !== file)
    throw new Error("Cannot verify a linked, non-regular or oversized file.");
  return readFileSync(file, "utf8").replaceAll("\r\n", "\n");
}

function locate(cwd) {
  const start = realpathSync(cwd);
  let dir = start;
  while (true) {
    const file = join(dir, "AGENTS.md");
    if (existsSync(file) && !lstatSync(file).isSymbolicLink()) {
      const content = read(file);
      if (content.includes(begin) || content.includes(end)) {
        const block = content.match(/<!-- badwater-coding:begin -->([\s\S]*?)<!-- badwater-coding:end -->/);
        const home = block?.[1].match(/\(\.\/(\.agent(?:\/badwater)?)\/README\.md\)/)?.[1];
        if (!home || content.split(begin).length !== 2 || content.split(end).length !== 2)
          throw new Error("Review the Badwater marker in AGENTS.md.");
        return { root: dir, home, onboarded: true };
      }
    }
    if (existsSync(join(dir, ".git")) || dirname(dir) === dir) break;
    dir = dirname(dir);
  }
  return { root: existsSync(join(dir, ".git")) ? dir : start, home: ".agent", onboarded: false };
}

function inspect(project) {
  if (!project.onboarded) return { project:"ready", io:null };
  const home = join(project.root, project.home);
  const lock = read(join(home,"policy.sha256")).trimEnd().split("\n");
  const entry = read(join(project.root,"AGENTS.md"));
  const files = {"AGENTS.md":entry.slice(entry.indexOf(begin),entry.indexOf(end)+end.length)};
  if (!existsSync(join(home,"documentation.md")) && existsSync(join(home,"knowledge/index.md")))
    return {project:"upgrade",io:null};
  // This is a read-only readiness check. Never load a repository script or follow paths from the lock.
  for (const name of core) files[name] = read(join(home,name));
  for (const [name,text] of Object.entries(files)) {
    const digest = createHash("sha256").update(text).digest("hex");
    if (!text.trim() || !lock.includes(digest + "  " + name)) throw new Error("Review policy.");
  }
  const kb = read(join(project.root,"agent/knowledgebase/index.md"));
  if (!kb.trim() || files["guidelines.md"].includes("<!-- badwater:needs-evidence -->"))
    return {project:"check",io:null};
  const modes = [...files["codestyle.md"].matchAll(/^In\/Out mode: (adaptive|strict|off)$/gm)];
  if (modes.length === 0 && !files["codestyle.md"].includes("In/Out mode:"))
    return {project:"upgrade",io:null};
  if (modes.length !== 1) throw new Error("Review In/Out setting.");
  return {project:"on",io:modes[0][1]};
}

function getStatus(cwd, { trusted=true, session, project } = {}) {
  // A companion process has no access to the live Pi session. Null means unknown.
  const recorder = { recording:session === undefined ? null : session?.mode || "off",
    summaryOnly:session ? !!session.summary_only : null };
  if (!trusted) return { project:"locked", io:null, ...recorder };
  try { return { ...inspect(project ?? locate(cwd)), ...recorder }; }
  catch { return {project:"check",io:null,...recorder}; }
}

function formatStatus(status) {
  const parts = ["🌊 BW " + status.project.toUpperCase()];
  if (status.io) parts.push("IO " + (status.io === "adaptive" ? "AUTO" : status.io.toUpperCase()));
  if (status.recording) parts.push("REC " + status.recording.toUpperCase() +
    (status.summaryOnly && status.recording !== "casual" ? " (SUM)" : ""));
  return parts.join(" · ");
}
