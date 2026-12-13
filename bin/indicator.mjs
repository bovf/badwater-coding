import fs from "node:fs";
import os from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { randomUUID } from "node:crypto";
import { isDeepStrictEqual } from "node:util";

export { configureIndicator };

const quote = value => "'" + value.replaceAll("'", "'\\''") + "'";
const command = "node " + quote(fileURLToPath(new URL("./statusline.mjs", import.meta.url)));
const pluginPath = resolve(fileURLToPath(new URL("../", import.meta.url)));
const targets = {
  opencode: {
    file:resolve(process.env.XDG_CONFIG_HOME || join(os.homedir(),".config"),"opencode/cli.json")
  },
  claude: {
    file:resolve(process.env.CLAUDE_CONFIG_DIR || join(os.homedir(),".claude"),"settings.json"),
    line:{type:"command",command}
  },
  antigravity: {
    file:join(os.homedir(),".gemini/antigravity-cli/settings.json"),
    line:{type:"command",command,stack_with_default:true}
  }
};

function prepare(name, action) {
  if (!Object.hasOwn(targets,name)) throw new Error("Choose claude, antigravity or opencode.");
  const {file,line} = targets[name];
  const info = fs.lstatSync(file,{throwIfNoEntry:false});
  if (info && (!info.isFile() || info.nlink > 1 || info.size > 2**20))
    throw new Error("Preserving linked, special or oversized settings in " + file);
  const previous = info ? fs.readFileSync(file,"utf8") : null;
  let config;
  try { config = JSON.parse(previous ?? "{}"); }
  catch { throw new Error("Preserving incompatible settings. Add the status command manually in " + file); }
  if (!config || Array.isArray(config) || typeof config !== "object")
    throw new Error("Expected a JSON settings object in " + file);
  if (name === "opencode") {
    const plugins = Object.hasOwn(config,"plugins") ? config.plugins : [];
    if (!Array.isArray(plugins)) throw new Error("Expected an OpenCode plugins array in " + file);
    if ((action === "install") === plugins.includes(pluginPath)) return;
    if (plugins.some(p => Array.isArray(p) && p[0] === pluginPath))
      throw new Error("Preserving existing OpenCode plugin options.");
    config.plugins = action === "install" ? [...plugins,pluginPath] : plugins.filter(p => p !== pluginPath);
  } else {
    const owns = isDeepStrictEqual(config.statusLine,line);
    if (!owns && Object.hasOwn(config,"statusLine"))
      throw new Error("Existing statusLine preserved in " + file + ". To combine indicators, run " + command);
    if ((action === "install") === owns) return;
    if (action === "install") config.statusLine = line;
    else delete config.statusLine;
  }
  const content = JSON.stringify(config,null,2) + "\n";
  return {file, write() {
    fs.mkdirSync(dirname(file),{recursive:true});
    if (!info) return fs.writeFileSync(file,content,{flag:"wx",mode:0o600});
    const tmp = file + "." + randomUUID();
    try {
      fs.writeFileSync(tmp,content,{flag:"wx",mode:info.mode & 0o777});
      if (fs.readFileSync(file,"utf8") !== previous) throw new Error("Settings changed. Retry.");
      fs.renameSync(tmp,file);
    } finally { fs.rmSync(tmp,{force:true}); }
  }};
}

function configureIndicator([action,...names], dry) {
  if (process.platform === "win32") throw new Error("Use the renderer from a Windows status script.");
  if (!["install","remove"].includes(action) || !names.length)
    throw new Error("Use indicator install|remove claude antigravity opencode [--dry-run].");
  const plans = [...new Set(names)].map(name=>prepare(name,action)).filter(Boolean);
  for (const plan of plans) {
    if (!dry) plan.write();
    console.log(dry ? "Would update" : "Updated", plan.file);
  }
  if (!plans.length) console.log("No changes needed.");
}
