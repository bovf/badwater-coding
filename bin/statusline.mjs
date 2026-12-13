#!/usr/bin/env node
import { isAbsolute } from "node:path";
import { getStatus, formatStatus } from "../extensions/status.js";

// Claude Code and Antigravity CLI send a JSON object on stdin. Discard all other fields.
try {
  let input = "";
  process.stdin.setEncoding("utf8");
  for await (const chunk of process.stdin) {
    input += chunk;
    if (input.length > 1024 * 1024) throw new Error();
  }
  const data = JSON.parse(input);
  const cwd = data.workspace?.current_dir || data.cwd || data.workspace?.project_dir;
  if (!isAbsolute(cwd)) throw new Error();
  console.log(formatStatus(getStatus(cwd)));
} catch {
  console.log("🌊 BW CHECK");
}
