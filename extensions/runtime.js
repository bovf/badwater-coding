import { spawnSync } from "node:child_process";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { locate, getStatus, formatStatus } from "./status.js";

export { createBadwater };

const skill = fileURLToPath(new URL("../skills/badwater-coding/", import.meta.url));
const jobs = ["onboard", "init", "bootstrap", "upgrade", "audit", "refactor", "sweep", "sweep resume",
  "kb create", "kb update", "kb update --docs-only"];
const controls = ["session on", "session casual", "session gestapo", "session full",
  "session full --summary-only", "session status", "session off", "session resume"];
const options = ["help", "doctor", "status", "io", "io adaptive", "io strict", "io off", "sweep status", ...jobs, ...controls];
const tools = ["badwater_record", "badwater_link"];
const help = [
  "Badwater Coding · /badwater or /bw",
  "Briefing: onboard [focus] · onboard --session ID (read only)",
  "Work: init · bootstrap · upgrade · audit · refactor · kb create · kb update [--docs-only] · sweep [resume]",
  "Project: status · io [adaptive|strict|off] (changes project policy, independent of recording)",
  "Local: doctor · sweep status · session on|casual|gestapo|full|status|off · session resume ID",
  "Use --summary-only or --whole-prompts with a mode. Recording is off until explicitly enabled."
].join("\n");

function notice(ctx, text, level = "info") {
  if (ctx.hasUI) ctx.ui.notify(text, level);
  else console.error(text);
}

function helper(project, script, args, data) {
  const result = spawnSync(process.env.BADWATER_PYTHON || "python3",
    ["-I", join(skill, script === "repo" ? "scripts" : "assets", script + ".py"), ...args], {
      cwd: project.root, encoding: "utf8", shell: false, timeout: 30000,
      input: data === undefined ? "" : JSON.stringify(data),
      env: { ...process.env, BADWATER_SESSION_HOME: project.home }
    });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(result.stderr.trim() || "Badwater helper failed");
  return JSON.parse(result.stdout);
}

function trusted(ctx) {
  return typeof ctx.isProjectTrusted === "function" && ctx.isProjectTrusted();
}

function result(value) {
  return { content: [{ type: "text", text: JSON.stringify(value) }], details: value };
}

function showStatus(ctx, state, project, isPending = false) {
  const status = getStatus(ctx.cwd, {trusted:trusted(ctx), session:state || null, project, pending:isPending});
  if (ctx.hasUI) ctx.ui.setStatus("badwater", formatStatus(status));
  return status;
}

function clearSection(event) {
  if (event?.systemPromptOptions?.sections && typeof event.systemPromptOptions.sections === "object") {
    delete event.systemPromptOptions.sections.badwater;
  }
}

function injectNotes(event, notes) {
  const opts = event?.systemPromptOptions;
  if (opts && opts.forceSystemPrompt === undefined && opts.sections && typeof opts.sections === "object") {
    if (notes.length) opts.sections.badwater = notes.join("\n");
    else delete opts.sections.badwater;
    return;
  }
  if (opts && opts.forceSystemPrompt === undefined && !opts.customPrompt && Array.isArray(opts.promptGuidelines)) {
    if (notes.length) opts.promptGuidelines.push(...notes);
    return;
  }
  if (!notes.length) return;
  return { systemPrompt: (event.systemPrompt || "") + "\n" + notes.join("\n") };
}

function createBadwater(pi, Type) {
  let state;
  let pending;
  let original;
  let forwarded;
  let reload = true;
  let lastProject;

  function scrubRecordTools() {
    const active = pi.getActiveTools();
    if (active.some(t => tools.includes(t))) pi.setActiveTools(active.filter(t => !tools.includes(t)));
  }

  function deactivate(ctx) {
    state = pending = original = forwarded = undefined;
    showStatus(ctx, undefined, undefined, false);
    scrubRecordTools();
  }

  function ensureRecordTools() {
    const active = pi.getActiveTools();
    if (tools.some(t => !active.includes(t))) pi.setActiveTools([...new Set([...active, ...tools])]);
  }

  // Check ownership before rendering status as well as before writing a turn.
  // Never read or close the old workspace's log after a trust or owner change.
  function workspace(ctx) {
    let project;
    try {
      project = trusted(ctx) ? locate(ctx.cwd) : null;
    } catch (error) {
      deactivate(ctx);
      throw error;
    }
    if (state && (state.owner !== ctx.sessionManager.getSessionId() ||
        project?.root !== state.root || project?.home !== state.home)) {
      deactivate(ctx);
      notice(ctx, "Recording detached. The old log was not closed; resume it explicitly in the original workspace.", "warning");
    }
    return project;
  }

  function active(ctx) {
    workspace(ctx);
    if (!state) throw new Error("No active Badwater session for this workspace.");
    return state;
  }

  function control(args, ctx, project) {
    let [action = "status", flag, ...rest] = args;
    if (rest.length) throw new Error("Use one recording mode and one optional flag.");
    if (action === "off") {
      const previous = state;
      deactivate(ctx);
      if (previous) helper(previous, "session", ["off", previous.session]);
      return notice(ctx, "Badwater recording off.");
    }
    if (action === "status" && !state) return notice(ctx, "Badwater recording off.");
    if (!trusted(ctx)) throw new Error("Recording requires a trusted Pi workspace.");
    if (action === "status") {
      const info = helper(state, "session", ["status", state.session]);
      if (info.mode === "off") deactivate(ctx);
      else {
        state.turns = info.turns;
        showStatus(ctx, state, project, !!pending);
      }
      return notice(ctx, JSON.stringify(info));
    }
    if (!ctx.isIdle()) throw new Error("Change modes between requests. Off is available immediately.");
    let info;
    if (action === "resume") {
      if (state || !/^[a-f0-9]{16}$/.test(flag || "")) throw new Error("Resume one open ID while recording is off.");
      info = helper(project, "session", ["status", flag]);
      if (info.mode === "off") throw new Error("This session is closed.");
    } else {
      if (action === "on") action = "casual";
      if (!["casual", "gestapo", "full"].includes(action) ||
          (flag && !["--summary-only", "--whole-prompts"].includes(flag))) throw new Error(help);
      const cmd = state ? ["mode", state.session, action] : ["start", action];
      if (flag && (state || flag === "--summary-only")) cmd.push(flag);
      info = helper(state || project, "session", cmd);
    }
    const turns = action === "resume" ? (info.turns || 0) : state ? (state.turns || 0) : 0;
    const missed = state && action !== "resume" ? (state.missed || 0) : 0;
    state = { ...(state || project), ...info, turns, missed, owner: ctx.sessionManager.getSessionId() };
    original = pending = undefined;
    ensureRecordTools();
    showStatus(ctx, state, project, false);
    notice(ctx, "Badwater " + state.mode + " · " + state.session +
      (state.summary_only ? " · summaries only" : " · whole prompts, review for sensitive text"));
  }

  async function command(raw, ctx) {
    try {
      const args = raw.trim();
      if (!args || args === "help") return notice(ctx, help);
      const project = workspace(ctx);
      if (args === "status" || args === "io") return notice(ctx, formatStatus(showStatus(ctx, state, project, !!pending)));
      if (args.startsWith("io ")) {
        if (!project?.onboarded) throw new Error("Onboard a trusted project first.");
        if (!ctx.isIdle()) throw new Error("Change policy between requests.");
        const mode = args.slice(3).trim();
        if (!["adaptive","strict","off"].includes(mode)) throw new Error("Use io adaptive, strict or off.");
        helper(project, "repo", ["io", mode, "--apply"]);
        reload = true;
        return notice(ctx, formatStatus(showStatus(ctx, state, project, !!pending)) + " · Review codestyle.md and policy.sha256.");
      }
      if (/^session( |$)/.test(args)) return control(args.split(/\s+/).slice(1), ctx, project);
      if (args === "doctor") {
        const python = spawnSync(process.env.BADWATER_PYTHON || "python3",
          ["-I", "-c", "import sys; print(sys.version.split()[0]); sys.exit(sys.version_info < (3,9))"],
          { encoding:"utf8", timeout:5000 });
        const status = !project ? "untrusted workspace" : project.onboarded
          ? project.root + " · " + project.home : "ready for onboarding";
        return notice(ctx, formatStatus(showStatus(ctx, state, project, !!pending)) + " · " + status + "\nPython " +
          (python.status ? "3.9+ required" : python.stdout?.trim() || "unavailable") +
          "\nRecording " + (state?.mode || "off") + "\nSkill " + skill);
      }
      if (args === "sweep status") {
        if (!project) throw new Error("Choose a trusted workspace to inspect the sweep.");
        return notice(ctx, JSON.stringify(helper(project, "sweep", ["status"])));
      }
      if (!jobs.some(job => args === job || args.startsWith(job + " "))) throw new Error(help);
      if (!ctx.isIdle()) throw new Error("Wait for the current Pi request to finish.");
      const briefing = /^onboard(?: |$)/.test(args);
      if (briefing && !project) throw new Error("Choose a trusted workspace for a session briefing.");
      const message = briefing ? "/skill:badwater-onboard" + args.slice("onboard".length)
        : "/skill:badwater-coding " + args;
      forwarded = state && !state.summary_only ? {message, raw:"/badwater " + args} : undefined;
      pi.sendUserMessage(message, { expandPromptTemplates: true });
    } catch (error) {
      notice(ctx, String(error.message), "error");
    }
  }

  for (const name of ["badwater", "bw"]) pi.registerCommand(name, {
    description: "Badwater session briefings, repo workflows, reviews and opt-in recording",
    getArgumentCompletions(prefix) {
      return options.filter(value => value.startsWith(prefix)).map(value => ({ value, label:value }));
    },
    handler: command
  });

  pi.on("session_start", (_event, ctx) => {
    reload = true;
    lastProject = undefined;
    deactivate(ctx);
  });
  pi.on("session_shutdown", (_event, ctx) => {
    state = pending = original = forwarded = undefined;
    if (ctx.hasUI) ctx.ui.setStatus("badwater", undefined);
  });
  function refresh(ctx) {
    try {
      const project = workspace(ctx);
      showStatus(ctx, state, project, !!pending);
    } catch (error) { notice(ctx, error.message, "warning"); }
  }
  pi.on("session_compact", (_event, ctx) => { reload = true; if (ctx) refresh(ctx); });
  pi.on("session_tree", (_event, ctx) => {
    reload = true;
    if (!ctx) return;
    if (!state) return deactivate(ctx);
    let project;
    try { project = workspace(ctx); }
    catch (error) { notice(ctx, error.message, "warning"); return; }
    if (state) ensureRecordTools();
    showStatus(ctx, state, project, !!pending);
  });
  pi.on("input", (event, ctx) => {
    original = undefined;
    if (event.source !== "extension" || event.text !== forwarded?.message) forwarded = undefined;
    // An explicit stop through the skill selector must also stop the native recorder.
    if (state && event.source !== "extension" &&
        /^(?:(?:\/skill:|[$@])?badwater-coding\s+)?session\s+off[.!]?$/i.test(event.text.trim())) {
      try { control(["off"],ctx,workspace(ctx)); }
      catch (error) { notice(ctx, String(error.message), "error"); }
      return {action:"handled"};
    }
    if (!state || state.summary_only || !trusted(ctx) || event.source === "extension" || event.streamingBehavior) return;
    if (ctx.sessionManager.getSessionId() === state.owner) original = event.text;
  });
  pi.on("before_agent_start", (event, ctx) => {
    let project;
    try { project = workspace(ctx); }
    catch (error) { notice(ctx, error.message, "warning"); }
    if (!project) {
      clearSection(event);
      lastProject = undefined;
      deactivate(ctx);
      return;
    }
    const notes = [];
    if (state && event.messageType !== "custom") {
      const raw = forwarded?.raw || (original === event.prompt ? original : undefined);
      pending = { raw: state.summary_only ? undefined : raw, started: false, nudged: false };
      ensureRecordTools();
    } else if (!state) {
      scrubRecordTools();
    }
    const status = showStatus(ctx, state, project, !!pending);
    if (project.onboarded) {
      if (lastProject !== project.root) reload = true;
      if (reload) notes.push("Badwater session orientation. Quietly read the knowledge index, relevant local handoff, " +
        "current Git changes, recent work and saved sweep status as needed for this task. " +
        "Protect existing edits. Skip private history, recorder logs and attachments unless the user selects an ID. " +
        "Do not start a review, change files or resume a task just to orient. Give a briefing only when asked.");
      const root = relative(ctx.cwd, project.root) || ".";
      if (status.io) notes.push("C13 In/Out mode: " + status.io + ". " + (status.io === "off"
        ? "Skip In/Out layout enforcement. Keep dependency hygiene."
        : "Show dependencies and the curated API before implementation per codestyle.md. Preserve native semantics."));
      else notes.push("Review the project policy before editing. Badwater status: " + status.project + ".");
      notes.push("Badwater project. Follow its AGENTS.md and applicable scoped instructions. " +
        (reload ? "Reload the guide and all required files now. " : "Reopen the guidance after any loss of context. ") +
        "From the current directory the guide is " + root + "/" + project.home +
        "/README.md. For edits, maintain affected knowledge, verify policy and test changes before finishing.");
    }
    lastProject = project.onboarded ? project.root : undefined;
    reload = false;
    if (state && event.messageType !== "custom") {
      notes.push("Badwater native recording is active in " + state.mode + " mode (session " + state.session + "). " +
        "Call badwater_record once before your final response with the request summary, changes and checks. " +
        "Use badwater_status (never CLI badwater status) to inspect live recording state. " +
        "Do not copy raw input into tool arguments. Set summaryOnly for sensitive input. Do not also run the Python recorder." +
        (state.mode === "full" ? " Include file and line evidence. For an authorized commit of only your changes, add both returned trailers and call badwater_link. Otherwise report why there is no commit." : ""));
    }
    original = forwarded = undefined;
    return injectNotes(event, notes);
  });
  pi.on("message_start", (event, ctx) => {
    if (!state || event?.message?.role !== "user") return;
    let project;
    try { project = workspace(ctx); }
    catch (error) { notice(ctx, error.message, "warning"); return; }
    if (!state) return;
    if (pending && !pending.started) {
      pending.started = true;
      return;
    }
    // Queued steer/followUp user messages reach the loop without before_agent_start; fall back to summary-only.
    pending = { raw: undefined, started: true, nudged: false };
    showStatus(ctx, state, project, true);
  });
  pi.on("agent_before_settle", (event, ctx) => {
    if (!state || !pending || pending.nudged) return;
    if (event?.outcome !== "completed" || event?.continue) return;
    let project;
    try { project = workspace(ctx); }
    catch (error) { notice(ctx, error.message, "warning"); return; }
    if (!state || !pending) return;
    ensureRecordTools();
    pending.nudged = true;
    showStatus(ctx, state, project, true);
    const content = "Badwater native recording is active in " + state.mode + " mode (session " + state.session +
      ") and this request has not been recorded yet. Call badwater_record once now with concise summary, changes, tests" +
      (state.mode === "full" ? ", and lines" : "") +
      " (never copy raw input into tool arguments; use summaryOnly if sensitive), then stop without repeating your answer.";
    return {
      entries: [
        ...(Array.isArray(event.entries) ? event.entries : []),
        { type: "custom_message", customType: "badwater-record-reminder", content, display: false }
      ],
      continue: true
    };
  });
  pi.on("agent_settled", (event, ctx) => {
    let project;
    try { project = workspace(ctx); }
    catch (error) { notice(ctx, error.message, "warning"); }
    const unrecorded = !!(state && pending);
    const aborted = Boolean(event?.aborted);
    if (unrecorded && !aborted) state.missed = (state.missed || 0) + 1;
    pending = original = forwarded = undefined;
    showStatus(ctx, state, project, false);
    if (unrecorded) {
      notice(ctx, aborted ? "Request aborted before Badwater recording." : "No Badwater entry was recorded for this request.",
        aborted ? "info" : "warning");
    }
  });

  pi.registerTool({
    name:"badwater_status", label:"Badwater status",
    description:"Read live Badwater project policy and Pi session recording state. Authoritative over standalone CLI badwater status.",
    promptSnippet:"Read live Badwater project policy and Pi session recording state (authoritative over CLI badwater status).",
    promptGuidelines:["Use badwater_status (never CLI badwater status) to check live Pi recording state; standalone CLI reports unknown."],
    annotations:{ readOnlyHint:true },
    parameters:Type.Object({}),
    async execute(_id, _args, _signal, _update, ctx) {
      let project, error;
      try { project = workspace(ctx); }
      catch (err) { error = err.message; }
      const status = getStatus(ctx.cwd, { trusted:trusted(ctx), session:state || null, project, pending:!!pending });
      return result({ ...status, trusted:trusted(ctx), source:"pi-extension", ...(error ? { error } : {}) });
    }
  });
  pi.registerTool({
    name:tools[0], label:"Record Badwater turn", defaultActive:false,
    description:"Record one opted-in request. Provide only concise sanitized public summaries. Never supply the raw prompt.",
    promptSnippet:"Record the current opted-in Badwater request before finishing (never supply the raw prompt).",
    parameters:Type.Object({
      summary:Type.String(), changes:Type.String(), tests:Type.String(),
      lines:Type.Optional(Type.String()), summaryOnly:Type.Optional(Type.Boolean())
    }),
    async execute(_id, args, _signal, _update, ctx) {
      const s = active(ctx);
      if (!pending) throw new Error("No unrecorded user request.");
      const cmd = ["record", s.session];
      const data = {summary:args.summary, changes:args.changes, tests:args.tests, lines:args.lines};
      if (args.summaryOnly || !pending.raw || s.summary_only) cmd.push("--summary-only");
      else data.prompt = pending.raw;
      let entry;
      try { entry = helper(s,"session",cmd,data); }
      catch (err) {
        if (/closed session/i.test(String(err?.message))) deactivate(ctx);
        throw err;
      }
      pending = undefined;
      s.turns = (s.turns || 0) + 1;
      showStatus(ctx, s, undefined, false);
      return result({...entry, promptStored:!!data.prompt});
    }
  });
  pi.registerTool({
    name:tools[1], label:"Link Badwater commit", defaultActive:false,
    description:"Verify and link a full-mode entry and its existing Git commit. Does not create a commit.",
    promptSnippet:"Verify and link a full-mode Badwater entry to an existing Git commit.",
    parameters:Type.Object({entry:Type.String(), revision:Type.Optional(Type.String())}),
    async execute(_id, args, _signal, _update, ctx) {
      const s = active(ctx);
      if (s.mode !== "full") throw new Error("Full mode required.");
      const rev = args.revision || "HEAD";
      if (!/^(HEAD|[a-fA-F0-9]{7,64})$/.test(rev)) throw new Error("Use HEAD or a commit hash.");
      return result(helper(s,"session",["link",s.session,args.entry,rev]));
    }
  });
}
