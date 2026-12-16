// Real Pi, temporary user profile, local deterministic OpenAI-compatible test endpoint.
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { setTimeout as sleep } from "node:timers/promises";

const packageDir = fileURLToPath(new URL("../", import.meta.url));
const dir = fs.mkdtempSync(join(os.tmpdir(),"badwater-pi-"));
const cwd = join(dir,"project");
const profile = join(dir,".pi","agent");
const env = {HOME:dir, PATH:process.env.PATH, PI_OFFLINE:"1", PI_CODING_AGENT_DIR:profile,
  LANG:"C.UTF-8", NO_COLOR:"1", NO_PROXY:"127.0.0.1", no_proxy:"127.0.0.1"};
fs.mkdirSync(cwd);
fs.mkdirSync(profile,{recursive:true});
const run = (binary,args) => execFileSync(binary,args,{cwd,env,encoding:"utf8",timeout:30000});
const requests = [];
const events = [];
let child, errors = "";
let skipFirstRecord = true;
let callStatusNext = false;
const server = http.createServer(async (req,res) => {
  let text = "";
  for await (const chunk of req) text += chunk;
  const body = JSON.parse(text);
  requests.push(body);
  const completed = body.messages.at(-1).role === "tool";
  const record = body.tools?.some(t => t.function?.name === "badwater_record");
  const statusTool = body.tools?.some(t => t.function?.name === "badwater_status");
  const lastUser = [...body.messages].reverse().find(m => m.role === "user");
  const lastUserText = typeof lastUser?.content === "string"
    ? lastUser.content
    : (lastUser?.content || []).map(c => c.text || "").join("\n");
  const isReminder = /has not been recorded yet/.test(lastUserText);
  res.writeHead(200, {"Content-Type":"text/event-stream"});
  const chunk = (delta,reason=null) => res.write("data: "+JSON.stringify({
    id:"chatcmpl-mock",object:"chat.completion.chunk",created:1700000000,model:"fixture",
    choices:[{index:0,delta,finish_reason:reason}]})+"\n\n");
  chunk({role:"assistant"});
  if (callStatusNext && statusTool && !completed) {
    callStatusNext = false;
    chunk({tool_calls:[{index:0,id:"call_status"+requests.length,type:"function",
      function:{name:"badwater_status",arguments:"{}"}}]});
    chunk({},"tool_calls");
  } else if (record && !completed && (!skipFirstRecord || isReminder)) {
    if (isReminder) skipFirstRecord = false;
    chunk({tool_calls:[{index:0,id:"call_mock"+requests.length,type:"function",
      function:{name:"badwater_record",arguments:JSON.stringify({
        summary:"Requested a review",changes:"Read-only review",tests:"Fixture checked",lines:"No changes"
      })}}]});
    chunk({},"tool_calls");
  } else {
    chunk({content:"Local fixture complete."});
    chunk({},"stop");
  }
  res.end("data: [DONE]\n\n");
});
async function waitFor(start,match) {
  for (let i=0;i<500;i++) {
    const found = events.slice(start).find(match);
    if (found) return found;
    if (child.exitCode !== null) break;
    await sleep(30);
  }
  throw new Error("Pi did not finish. "+errors.slice(-500)+" "+JSON.stringify(events.slice(-3)).slice(-950));
}
let id=0;
async function send(message, runModel=false) {
  const start = events.length;
  const cmd = typeof message === "string" ? {type:"prompt",message} : message ?? {type:"get_commands"};
  cmd.id=String(++id);
  child.stdin.write(JSON.stringify(cmd)+"\n");
  const response = await waitFor(start, e => e.id===cmd.id);
  assert.equal(response.success,true,JSON.stringify(response));
  if (runModel) await waitFor(start, e => e.type==="agent_settled");
  assert.ok(!events.slice(start).some(e=>e.notifyType==="error"),"Unexpected Pi error");
  return response.data;
}
try {
  await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
  fs.writeFileSync(join(profile,"models.json"),JSON.stringify({providers:{fixture:{
    baseUrl:"http://127.0.0.1:"+server.address().port+"/v1",api:"openai-completions",
    apiKey:"local-test-only",models:[{id:"fixture",contextWindow:64000,maxTokens:2048}]
  }}}));
  run("git",["init","-q"]);
  run("python3",[join(packageDir,"skills/badwater-coding/scripts/repo.py"),"init","--apply"]);
  fs.writeFileSync(join(profile,"settings.json"),JSON.stringify({compaction:{keepRecentTokens:100}}));
  run("pi",["install",packageDir]);
  child = spawn("pi",["--offline","--no-session","--approve","--mode","rpc",
    "--provider","fixture","--model","fixture"],{cwd,env});
  child.stderr.on("data",b=>{ errors+=String(b); });
  createInterface({input:child.stdout}).on("line",line=>events.push(JSON.parse(line)));
  const commands = (await send()).commands.map(c=>c.name);
  for (const name of ["badwater","bw","skill:badwater-coding","skill:badwater-onboard"]) assert.ok(commands.includes(name),name);
  const footer = () => events.findLast(e=>e.method==="setStatus" && e.statusKey==="badwater")?.statusText;
  assert.equal(footer(), "🌊 BW ON · IO AUTO · REC OFF");
  assert.equal(requests.length,0,"Startup must not call a model");
  await send("/bw onboard refund policy",true);
  const briefing = JSON.stringify(requests.at(-1).messages);
  assert.match(briefing,/Onboard a new session/);
  assert.match(briefing,/refund policy/);
  assert.match(briefing,/Badwater session orientation/);
  assert.ok(!requests.at(-1).tools.some(t => t.function?.name === "badwater_record"));
  assert.ok(requests.at(-1).tools.some(t => t.function?.name === "badwater_status"));
  assert.equal(footer(), "🌊 BW ON · IO AUTO · REC OFF");
  callStatusNext = true;
  await send("Check live status while off.",true);
  const offStatus = events.findLast(e => e.type === "tool_execution_end" && e.toolName === "badwater_status");
  assert.equal(offStatus?.result?.details?.recording, "off");
  assert.equal(offStatus?.result?.details?.source, "pi-extension");
  await send("/badwater doctor");
  await send("/bw io strict");
  assert.equal(footer(), "🌊 BW ON · IO STRICT · REC OFF");
  await send("/bw audit",true);
  assert.match(JSON.stringify(requests.at(-1).messages),/Route the request/);
  assert.match(JSON.stringify(requests.at(-1).messages),/Badwater project/);
  assert.match(JSON.stringify(requests.at(-1).messages),/C13 In\/Out mode: strict/);
  assert.ok(!fs.existsSync(join(cwd,".agent/sessions/local")));
  await send("/bw session gestapo");
  assert.equal(footer(), "🌊 BW ON · IO STRICT · REC GESTAPO · ✓ 0 recorded");
  // First recorded request deliberately omits badwater_record initially to test real Pi agent_before_settle recovery.
  const beforeRecovery = events.length;
  await send("Review the current design.",true);
  assert.equal(skipFirstRecord, false, "agent_before_settle must trigger a recovery turn");
  assert.ok(!events.slice(beforeRecovery).some(e => e.notifyType === "warning"), "Recovered turn must not warn");
  assert.equal(footer(), "🌊 BW ON · IO STRICT · REC GESTAPO · ✓ 1 recorded");
  await send("/bw session full --summary-only");
  assert.equal(footer(), "🌊 BW ON · IO STRICT · REC FULL (SUM) · ✓ 1 recorded");
  await send("/bw io off");
  assert.equal(footer(), "🌊 BW ON · IO OFF · REC FULL (SUM) · ✓ 1 recorded");
  await send("A private fixture request",true);
  assert.equal(footer(), "🌊 BW ON · IO OFF · REC FULL (SUM) · ✓ 2 recorded");
  await send("/bw session off");
  assert.equal(footer(), "🌊 BW ON · IO OFF · REC OFF");
  await send("No tracking",true);
  assert.match(JSON.stringify(requests.at(-1).messages),/Skip In\/Out layout enforcement/);
  const local = join(cwd,".agent/sessions/local");
  const log = fs.readFileSync(join(local,fs.readdirSync(local)[0],"log.jsonl"),"utf8");
  const turns = log.trim().split("\n").map(line=>JSON.parse(line)).filter(x=>x.event==="turn");
  assert.equal(turns.length,2,JSON.stringify(events.filter(x=>x.type==="tool_execution_end")).slice(-700));
  assert.equal(turns[0].prompt,"Review the current design.");
  assert.equal(turns[1].summary_only,true);
  assert.equal(turns[1].mode,"full");
  assert.doesNotMatch(log,/A private fixture request|No tracking/);
  assert.equal(requests.length,10);
  const compact = await send({type:"compact"});
  assert.match(compact.summary,/Local fixture complete/);
  await send("Continue after compaction.",true);
  assert.match(JSON.stringify(requests.at(-1).messages), /Badwater session orientation/);
  assert.equal(footer(), "🌊 BW ON · IO OFF · REC OFF");
  assert.ok(!requests.at(-1).tools.some(t => t.function?.name === "badwater_record"));
  console.log("Pi RPC passed. Briefing, status tool, pre-settlement recovery, compaction reload, footer, C13 modes, skills, recording and stop verified.");
} finally {
  if (child) child.kill();
  server.closeAllConnections();
  server.close();
  fs.rmSync(dir,{recursive:true,force:true});
}
