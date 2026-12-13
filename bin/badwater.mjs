#!/usr/bin/env node
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { locate, getStatus, formatStatus } from "../extensions/status.js";
import { configureIndicator } from "./indicator.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const skill = join(root, "skills", "badwater-coding");
const help = [
  "badwater install|remove|doctor [pi|t3|codex|claude|opencode|antigravity|companions|all] [--dry-run] [--project DIR]",
  "badwater onboard [--root DIR] [--session ID] [--json]",
  "badwater status [--json]  ·  badwater io [adaptive|strict|off]",
  "badwater indicator install|remove claude antigravity opencode [--dry-run]",
  "badwater bridge-claude PROJECT [--dry-run]",
  "badwater repo inspect|init|bootstrap|audit|knowledge [--apply] [--root DIR]",
  "badwater upgrade [--apply]  ·  badwater sweep ...  ·  badwater session ...",
  "Pi is the default target. T3 Code uses its Pi provider. Companions installs the other four clients.",
  "Installs link to this folder. Leave it in a stable location. Project links are local to this machine."
].join("\n");

function fail(message) { throw new Error(message); }

function execute(program, args, cwd, dry) {
  if (dry) return console.log("Would run", JSON.stringify([program, ...args]), "in", cwd);
  const result = spawnSync(program, args, {cwd, stdio:"inherit", shell:false});
  if (result.error) throw result.error;
  if (result.status !== 0) fail(program + " exited with " + result.status);
}

function stat(path) {
  try { return fs.lstatSync(path); } catch (e) { if (e.code !== "ENOENT") throw e; }
}

function claudeBridge(dir, dry) {
  const base = fs.realpathSync(dir);
  const target = join(base, "CLAUDE.md");
  const source = join(base, "AGENTS.md");
  if (!stat(source)?.isFile()) fail("A regular root AGENTS.md is required. Onboard the project first.");
  const content = fs.readFileSync(source, "utf8");
  if (!content.includes("<!-- badwater-coding:begin -->")) fail("Expected a managed AGENTS.md.");
  if (/^\s*@(?:\.\/)?CLAUDE\.md\s*$/im.test(content)) fail("Import cycle detected.");
  const old = stat(target);
  if (old && (!old.isFile() || old.nlink > 1)) fail("Preserving non-regular or linked CLAUDE.md.");
  const text = old ? fs.readFileSync(target,"utf8") : "";
  if (/^\s*@(?:\.\/)?AGENTS\.md\s*$/im.test(text)) return console.log("Already imported", source);
  if (text.includes("\0") || text.includes("\uFFFD")) fail("Review the existing file encoding first.");
  const newline = text.includes("\r\n") ? "\r\n" : "\n";
  if (!dry) fs.appendFileSync(target, (text ? newline + newline : "") + "@AGENTS.md" + newline,
    {flag: old ? "a" : "wx"});
  console.log(dry ? "Would append @AGENTS.md to" : "Imported AGENTS.md in", target);
}

function install(action, options, dry) {
  const offset = options.indexOf("--project");
  const local = offset !== -1;
  if (local && (!options[offset+1] || options[offset+1].startsWith("--"))) fail("--project requires a directory");
  const base = local ? fs.realpathSync(options.splice(offset,2)[1]) : os.homedir();
  const cwd = local ? base : process.cwd();
  const shared = join(base, ".agents/skills");
  const places = {
    codex:shared,
    claude:join(local ? join(base,".claude") : process.env.CLAUDE_CONFIG_DIR || join(base,".claude"),"skills"),
    opencode:local ? join(base,".opencode/skills") :
      join(process.env.XDG_CONFIG_HOME || join(base,".config"), "opencode/skills"),
    antigravity:local ? shared : join(base,".gemini/config/skills")
  };
  const names = Object.keys(places);
  const targets = new Set((options.length ? options : ["pi"]).flatMap(name => {
    if (name === "t3" || name === "pi") return ["pi"];
    if (name === "companions") return names;
    if (name === "all") return ["pi", ...names];
    if (!names.includes(name)) fail("Unknown client " + name);
    return [name];
  }));
  const destinations = [...new Set([...targets].filter(n => n !== "pi").map(n => places[n]))];
  const operations = destinations.flatMap(folder => ["badwater-coding","badwater-onboard"].map(name => {
    const path = join(folder,name);
    const source = join(root,"skills",name);
    const item = stat(path);
    const ours = item?.isSymbolicLink() && resolve(dirname(path),fs.readlinkSync(path)) === resolve(source);
    if (local) {
      for (let folder = dirname(path); folder !== base; folder = dirname(folder)) {
        if (stat(folder)?.isSymbolicLink()) fail("Project destination crosses a symlink: " + folder);
      }
    }
    const label = ours ? "linked" : item ? "foreign" : "absent";
    console.log(label, path);
    if (action !== "doctor" && item && !ours) fail("Existing installation preserved. Review the conflict before retrying.");
    return {path, source, ours};
  }));
  if (targets.has("pi")) {
    const args = action === "doctor" ? ["list"] : [action, ...(local ? ["--local"] : []),resolve(root)];
    if (action === "doctor" && !dry) {
      const probe = spawnSync("pi",args,{cwd,encoding:"utf8",timeout:20000});
      if (probe.error) throw probe.error;
      if (probe.status !== 0 || !probe.stdout.includes(resolve(root))) fail("Pi does not list this package path.");
      console.log("Pi lists this package.");
    } else execute("pi",args,cwd,dry);
  }
  for (const {path,source,ours} of operations) {
    if (action === "install" && !ours) {
      if (!dry) {
        fs.mkdirSync(dirname(path),{recursive:true});
        fs.symlinkSync(source,path,process.platform === "win32" ? "junction" : "dir");
      }
      console.log(dry ? "Would link" : "Linked",path);
    } else if (action === "remove" && ours) {
      if (!dry) fs.unlinkSync(path);
      console.log(dry ? "Would unlink" : "Unlinked",path);
    } else if (action === "doctor" && !ours) process.exitCode = 1;
  }
}

function main([command, ...args]) {
  if (!command || ["help","--help","-h"].includes(command)) return console.log(help);
  if (command === "onboard") {
    return execute(process.env.BADWATER_PYTHON || "python3",
      ["-I","-B",join(skill,"scripts/onboard.py"),...args],process.cwd(),false);
  }
  if (command === "status") {
    if (args.length && (args.length !== 1 || args[0] !== "--json")) fail(help);
    const status = getStatus(process.cwd());
    return console.log(args.length ? JSON.stringify(status) : formatStatus(status));
  }
  if (command === "io") {
    if (args.length > 1 || (args.length && !["adaptive","strict","off"].includes(args[0]))) fail(help);
    const project = locate(process.cwd());
    if (!project.onboarded) fail("Onboard this project first.");
    return execute(process.env.BADWATER_PYTHON || "python3",["-I",join(skill,"scripts/repo.py"),"io",
      ...args,...(args.length ? ["--apply"] : [])],project.root,false);
  }
  const scripts = {repo:"scripts/repo.py",upgrade:"scripts/upgrade.py",sweep:"assets/sweep.py",session:"assets/session.py"};
  if (Object.hasOwn(scripts,command)) {
    if (command === "session" && !process.env.BADWATER_SESSION_HOME) {
      const file = join(process.cwd(),"AGENTS.md");
      if (stat(file)?.isFile() && fs.readFileSync(file,"utf8").includes("(./.agent/badwater/README.md)"))
        process.env.BADWATER_SESSION_HOME = ".agent/badwater";
    }
    return execute(process.env.BADWATER_PYTHON || "python3",[join(skill,scripts[command]),...args],process.cwd(),false);
  }
  const dry = args.includes("--dry-run");
  args = args.filter(a => a !== "--dry-run");
  if (command === "indicator") return configureIndicator(args,dry);
  if (command === "bridge-claude" && args.length === 1) return claudeBridge(args[0],dry);
  if (!["install","remove","doctor"].includes(command)) fail(help);
  install(command,args,dry);
}
try { main(process.argv.slice(2)); }
catch (e) { console.error("Badwater ·",e.message); process.exitCode = 1; }
