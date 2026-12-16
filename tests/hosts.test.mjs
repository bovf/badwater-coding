import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import {join} from "node:path";
import {fileURLToPath} from "node:url";
import {execFileSync,spawnSync} from "node:child_process";
import {createBadwater} from "../extensions/runtime.js";

const dir = fileURLToPath(new URL("../",import.meta.url));
const cli = join(dir,"bin/badwater.mjs");

function fixture(t) {
  const temp=fs.mkdtempSync(join(os.tmpdir(),"badwater-test-"));
  t.after(()=>fs.rmSync(temp,{recursive:true,force:true}));
  const home=join(temp,"home"), cwd=join(temp,"project with spaces");
  for (const folder of [home,cwd]) fs.mkdirSync(folder);
  const env={PATH:process.env.PATH,HOME:home,LANG:"C.UTF-8"};
  function run(...args) {return execFileSync(process.execPath,[cli,...args],{env,cwd,encoding:"utf8"});}
  function fails(...args) {return spawnSync(process.execPath,[cli,...args],{env,cwd}).status!==0;}
  execFileSync("git",["init","-q"],{cwd});
  return {temp,cwd,home,run,fails};
}

const hosts=[".claude/skills",".agents/skills",".config/opencode/skills",".gemini/config/skills"];
test("personal companion installation, dry run, verification and clean removal", t=>{
  const {home,run,fails}=fixture(t);
  run("install","companions","--dry-run");
  assert.deepEqual(fs.readdirSync(home),[]);
  run("install","companions");
  run("install","companions");
  run("doctor","companions");
  for(const h of hosts){
    const onboard=join(home,h,"badwater-onboard");
    assert.equal(fs.realpathSync(onboard),join(dir,"skills","badwater-onboard"));
    const base=join(home,h,"badwater-coding");
    assert.equal(fs.realpathSync(base),join(dir,"skills","badwater-coding"));
    assert.match(fs.readFileSync(join(base,"SKILL.md"),"utf8"),/^name: badwater-coding$/m);
  }
  run("remove","companions");
  assert.ok(fails("doctor","companions"));
  for (const h of hosts) for (const name of ["badwater-coding","badwater-onboard"])
    assert.equal(fs.existsSync(join(home,h,name)),false);
});
test("conflict preflight preserves unrelated directories",t=>{
  const {home,fails}=fixture(t);
  const existing=join(home,hosts[3],"badwater-coding");
  fs.mkdirSync(existing,{recursive:true});
  fs.writeFileSync(join(existing,"mine"),"mine");
  assert.ok(fails("install","companions"));
  assert.ok(fails("remove","antigravity"));
  assert.deepEqual(fs.readdirSync(home),[".gemini"]);
  assert.equal(fs.readFileSync(join(existing,"mine"),"utf8"),"mine");
});
test("project locations deduplicate the shared Codex and Antigravity directory",t=>{
  const {cwd,run}=fixture(t);
  run("install","companions","--project",cwd);
  assert.deepEqual(fs.readdirSync(cwd).sort(),[".agents",".claude",".git",".opencode"]);
  run("doctor","companions","--project",cwd);
  run("remove","companions","--project",cwd);
});
test("Claude bridge preserves existing instructions and refuses a circular import",t=>{
  const {cwd,run,fails}=fixture(t);
  run("repo","init","--apply");
  const file=join(cwd,"CLAUDE.md");
  fs.writeFileSync(file,"Team rules\r\n");
  run("bridge-claude",cwd);
  run("bridge-claude",cwd);
  assert.equal(fs.readFileSync(file,"utf8"),"Team rules\r\n\r\n\r\n@AGENTS.md\r\n");
  fs.appendFileSync(join(cwd,"AGENTS.md"),"@CLAUDE.md\n");
  assert.ok(fails("bridge-claude",cwd));
});

function makePi(t) {
  const {cwd,run} = fixture(t);
  const commands={}, handlers={}, tools={}, notices=[];
  let active=["read","bash"];
  const pi={
    registerCommand:(k,v)=>{commands[k]=v;},
    registerTool:v=>{tools[v.name]=v;},
    on:(k,v)=>{handlers[k]=v;},
    getActiveTools:()=>active, setActiveTools:n=>{active=n;},
    sendUserMessage:(text,options)=>notices.push({text,options})
  };
  const labels=new Map([["ponytail","FULL"]]);
  const ctx={cwd,hasUI:true,ui:{notify:(text,level)=>notices.push({text,level}),setStatus:(key,value)=>labels.set(key,value)},
    isIdle:()=>true,isProjectTrusted:()=>true,sessionManager:{getSessionId:()=>"test"}};
  createBadwater(pi,{Object:x=>x,String:()=>"",Boolean:()=>true,Optional:x=>x});
  const control=raw=>commands.badwater.handler(raw,ctx);
  const call=(name,args)=>tools[name].execute("call",args,null,null,ctx);
  function prompt(text, extra={}) {
    handlers.input({text,source:"interactive"},ctx);
    const res = handlers.before_agent_start({prompt:text,messageType:"user",systemPrompt:"prior",...extra},ctx);
    handlers.message_start?.({message:{role:"user",content:[{type:"text",text}]}},ctx);
    return res?.systemPrompt;
  }
  return {cwd,run,pi,handlers,ctx,control,call,prompt,notices,labels,tools};
}
const summaries={summary:"Refactor",changes:"Updated API",tests:"passed",lines:"api.js:1"};
test("trusted context, compaction reload, untrusted isolation and stop",async t=>{
  const f=makePi(t);
  f.run("repo","init","--apply");
  assert.match(f.prompt("check"),/Reload the guide/);
  f.handlers.session_compact();
  assert.match(f.prompt("check"),/Reload the guide/);
  f.ctx.isProjectTrusted=()=>false;
  assert.equal(f.prompt("check"),undefined);
  await f.control("session full");
  assert.deepEqual(f.pi.getActiveTools(),["read","bash"]);
  f.ctx.isProjectTrusted=()=>true;
  await f.control("session casual");
  assert.ok(f.pi.getActiveTools().includes("badwater_record"));
  f.prompt("do not store in casual");
  const recorded=await f.call("badwater_record",summaries);
  assert.equal(recorded.details.promptStored,false);
  await assert.rejects(f.call("badwater_record",summaries));
  await f.handlers.input({source:"rpc",text:"/skill:badwater-coding session off"},f.ctx);
  assert.deepEqual(f.pi.getActiveTools(),["read","bash"]);
  await assert.rejects(f.call("badwater_record",summaries));
});
test("losing trust, changing roots and reloading revoke recording before status", async t => {
  for (const change of ["trust","project","session","fork"]) {
    const f=makePi(t);
    await f.control("session full");
    f.prompt("Pending synthetic request");
    if (change==="trust") f.ctx.isProjectTrusted=()=>false;
    if (change==="session") f.ctx.sessionManager.getSessionId=()=>"different";
    if (change==="project") {
      f.ctx.cwd=join(f.cwd,"other");
      fs.mkdirSync(join(f.ctx.cwd,".git"),{recursive:true});
    }
    if (change==="fork") f.handlers.session_start({reason:"fork"},f.ctx);
    await f.control("status");
    assert.match(f.labels.get("badwater"), /REC OFF$/, change);
    assert.deepEqual(f.pi.getActiveTools(),["read","bash"]);
    await assert.rejects(f.call("badwater_record",summaries));
  }
});

test("resume requires the selected open ID and retains summary-only consent", async t => {
  const f = makePi(t);
  await f.control("session full --summary-only");
  const [id] = fs.readdirSync(join(f.cwd, ".agent/sessions/local"));
  f.handlers.session_start({reason:"reload"}, f.ctx);
  assert.match(f.labels.get("badwater"), /REC OFF$/);
  await f.control("session resume");
  assert.equal(f.notices.at(-1).level, "error");
  await f.control("session resume " + id);
  assert.match(f.labels.get("badwater"), /REC FULL \(SUM\) · ✓ 0 recorded$/);
  f.prompt("Synthetic private turn");
  assert.match(f.labels.get("badwater"), /REC FULL \(SUM\) · ✓ 0 recorded · ⏳ pending$/);
  const entry = await f.call("badwater_record", summaries);
  assert.equal(entry.details.promptStored, false);
  assert.match(f.labels.get("badwater"), /REC FULL \(SUM\) · ✓ 1 recorded$/);
  await f.control("session off");
  await f.control("session resume " + id);
  assert.equal(f.notices.at(-1).level, "error");
  assert.match(f.labels.get("badwater"), /REC OFF$/);
});

test("cancelled forwarded commands cannot replace a later user request in a log",async t=>{
  const f=makePi(t);
  await f.control("session full");
  // A second extension consumed the forwarded skill before a model request.
  await f.control("audit unsubmitted synthetic topic");
  f.prompt("Actual synthetic request");
  const {details}=await f.call("badwater_record",summaries);
  const local=join(f.cwd,".agent/sessions/local",details.session,"log.jsonl");
  const log=fs.readFileSync(local,"utf8");
  assert.doesNotMatch(log,/unsubmitted/);
  assert.match(log,/Actual synthetic request/);
});

test("full session connects a real commit to its exact entry",async t=>{
  const f=makePi(t);
  const git=(...args)=>execFileSync("git",args,{cwd:f.cwd,encoding:"utf8"}).trim();
  await f.control("session full");
  f.prompt("Implement this small API");
  const {details}=await f.call("badwater_record",summaries);
  assert.equal(details.promptStored,true);
  fs.writeFileSync(join(f.cwd,"api.js"),"export const count = 1;\n");
  git("add","api.js");
  git("-c","user.name=Fixture","-c","user.email=test@example.invalid","-c","commit.gpgsign=false",
      "commit","-qm","Implement API","--trailer",details.trailers[0],"--trailer",details.trailers[1]);
  const linked=await f.call("badwater_link",{entry:details.entry});
  assert.equal(linked.details.commit,git("rev-parse","HEAD"));
  await f.control("session off");
  assert.ok(!git("status","--short","-uall").includes("local/"));
});
test("one session cannot record for another, sensitive prompts can be omitted",async t=>{
  const f=makePi(t);
  await f.control("session gestapo");
  f.prompt("omit private text");
  const {details}=await f.call("badwater_record",{...summaries,summaryOnly:true});
  assert.equal(details.promptStored,false);
  f.ctx.sessionManager.getSessionId=()=>"different";
  f.prompt("Another workspace");
  await assert.rejects(f.call("badwater_record",summaries));
  assert.deepEqual(f.pi.getActiveTools(),["read","bash"]);
});
test("Pi footer follows project, preference, recording, trust and shutdown separately",async t=>{
  const f=makePi(t);
  const label=()=>f.labels.get("badwater");
  f.handlers.session_start({},f.ctx);
  assert.equal(label(),"🌊 BW READY · REC OFF");
  f.run("repo","init","--apply");
  f.handlers.agent_settled({},f.ctx);
  assert.equal(label(),"🌊 BW ON · IO AUTO · REC OFF");
  await f.control("io strict");
  assert.match(f.prompt("check"),/mode: strict/);
  await f.control("session casual");
  assert.equal(label(),"🌊 BW ON · IO STRICT · REC CASUAL · ✓ 0 recorded");
  f.prompt("first turn");
  assert.equal(label(),"🌊 BW ON · IO STRICT · REC CASUAL · ✓ 0 recorded · ⏳ pending");
  await f.call("badwater_record",summaries);
  assert.equal(label(),"🌊 BW ON · IO STRICT · REC CASUAL · ✓ 1 recorded");
  f.handlers.agent_settled({},f.ctx);
  assert.equal(label(),"🌊 BW ON · IO STRICT · REC CASUAL · ✓ 1 recorded");
  f.prompt("missed turn");
  f.handlers.agent_settled({},f.ctx);
  assert.equal(label(),"🌊 BW ON · IO STRICT · REC CASUAL · ✓ 1 recorded · ⚠ 1 missed");
  await f.control("session off");
  assert.equal(label(),"🌊 BW ON · IO STRICT · REC OFF");
  f.handlers.session_compact({},f.ctx);
  assert.match(f.prompt("check"),/Reload the guide/);
  f.ctx.isProjectTrusted=()=>false;
  f.prompt("check");
  assert.equal(label(),"🌊 BW LOCKED · REC OFF");
  await f.control("io off");
  assert.match(f.notices.at(-1).level,/error/);
  f.ctx.isProjectTrusted=()=>true;
  f.handlers.session_start({},f.ctx);
  assert.equal(label(),"🌊 BW ON · IO STRICT · REC OFF");
  f.handlers.session_shutdown({},f.ctx);
  assert.equal(label(),undefined);
  assert.equal(f.labels.get("ponytail"),"FULL");
});
test("status JSON never infers recording and detects drift and replaced files",t=>{
  const {cwd,run,fails,temp}=fixture(t);
  assert.ok(fails("io","off"));
  run("repo","init","--apply");
  const status=()=>JSON.parse(run("status","--json"));
  assert.deepEqual(status(),{project:"on",io:"adaptive",recording:"unknown",summaryOnly:null});
  const subdir=join(cwd,"src");
  fs.mkdirSync(subdir);
  execFileSync(process.execPath,[cli,"io","strict"],{cwd:subdir});
  assert.equal(status().io,"strict");
  run("session","start","gestapo");
  assert.equal(status().recording,"unknown");
  assert.doesNotMatch(run("status"),/REC/);
  assert.ok(fails("io","invalid"));
  const file=join(cwd,".agent/codestyle.md");
  fs.appendFileSync(file,"drift");
  assert.equal(status().project,"check");
  assert.ok(fails("io","off"));
  fs.renameSync(file,join(temp,"linked"));
  fs.symlinkSync(join(temp,"linked"),file);
  assert.equal(status().project,"check");
  assert.ok(fails("io","off"));
});
test("Claude and Antigravity commands render the current directory and keep unrelated settings",t=>{
  const {cwd,run,fails,home}=fixture(t);
  run("repo","init","--apply");
  run("indicator","install","claude","antigravity","--dry-run");
  assert.deepEqual(fs.readdirSync(home),[]);
  const claude=join(home,".claude/settings.json"), ag=join(home,".gemini/antigravity-cli/settings.json");
  const read=file=>JSON.parse(fs.readFileSync(file,"utf8"));
  fs.mkdirSync(join(home,".claude"));
  fs.writeFileSync(claude,JSON.stringify({theme:"test",statusLine:{command:"mine"}}));
  assert.ok(fails("indicator","install","antigravity","claude"));
  assert.equal(fs.existsSync(ag),false);
  assert.equal(read(claude).statusLine.command,"mine");
  fs.writeFileSync(claude,JSON.stringify({theme:"test"}));
  run("indicator","install","claude","antigravity");
  run("indicator","install","claude","antigravity");
  for (const file of [claude,ag]) {
    const {command,type,stack_with_default}=read(file).statusLine;
    assert.equal(type,"command");
    assert.equal(stack_with_default,file===ag?true:undefined);
    const render=input=>execFileSync("sh",["-c",command],{cwd:home,input,encoding:"utf8"}).trim();
    assert.equal(render(JSON.stringify({workspace:{current_dir:cwd},cwd:home})),"🌊 BW ON · IO AUTO");
    assert.equal(render(JSON.stringify({cwd})),"🌊 BW ON · IO AUTO");
    assert.equal(render("bad-input"),"🌊 BW CHECK");
  }
  run("indicator","remove","claude","antigravity");
  assert.deepEqual(read(claude),{theme:"test"});
  assert.deepEqual(read(ag),{});
});
test("OpenCode status installer preserves other plugins and only removes its own path",t=>{
  const {home,run,fails}=fixture(t);
  const conf=join(home,".config/opencode/cli.json");
  fs.mkdirSync(join(home,".config/opencode"),{recursive:true});
  const earlier={plugins:["local",["theme",{compact:true}]],theme:"night"};
  fs.writeFileSync(conf,JSON.stringify(earlier));
  const read=()=>JSON.parse(fs.readFileSync(conf,"utf8"));
  run("indicator","install","opencode");
  run("indicator","install","opencode");
  assert.deepEqual(read().plugins,[...earlier.plugins,fs.realpathSync(dir)]);
  run("indicator","remove","opencode");
  assert.deepEqual(read(),earlier);
  fs.writeFileSync(conf,'{"plugins":false}');
  assert.ok(fails("indicator","install","opencode"));
  assert.deepEqual(read(),{plugins:false});
});
test("onboard briefs managed and unmanaged projects and skips untrusted ones",async t=>{
  const f=makePi(t);
  await f.control("onboard");
  assert.equal(f.notices.at(-1).text,"/skill:badwater-onboard");
  assert.deepEqual(fs.readdirSync(f.cwd),[".git"]);
  f.run("repo","init","--apply");
  f.handlers.session_start({},f.ctx);
  assert.match(f.prompt("check"),/Badwater session orientation/);
  assert.doesNotMatch(f.prompt("second"),/Badwater session orientation/);
  f.handlers.session_compact({},f.ctx);
  assert.match(f.prompt("continue"),/Badwater session orientation/);
  await f.control("onboard billing rules");
  assert.equal(f.notices.at(-1).text,"/skill:badwater-onboard billing rules");
  assert.equal(JSON.parse(f.run("onboard","--json")).policy.io,"adaptive");
  f.ctx.isProjectTrusted=()=>false;
  await f.control("onboard");
  assert.equal(f.notices.at(-1).level,"error");
  assert.equal(fs.existsSync(join(f.cwd,".agent/sessions/local")),false);
});
test("both onboarding entry points follow the same briefing procedure",()=>{
  const text=path=>fs.readFileSync(join(dir,"skills",path),"utf8");
  const prompt=text("badwater-onboard/SKILL.md");
  assert.equal(prompt.slice(prompt.indexOf("# Onboard a new session")),
    text("badwater-coding/references/session-onboard.md"));
});
test("badwater_status exposes live recording state and respects trust and detach",async t=>{
  const f=makePi(t);
  f.run("repo","init","--apply");
  assert.equal(f.tools.badwater_status.defaultActive,undefined);
  assert.equal(f.tools.badwater_status.annotations.readOnlyHint,true);
  let res=await f.call("badwater_status",{});
  assert.deepEqual(res.details,{project:"on",io:"adaptive",recording:"off",summaryOnly:null,trusted:true,source:"pi-extension"});
  await f.control("session casual");
  f.prompt("Check live status");
  res=await f.call("badwater_status",{});
  assert.equal(res.details.recording,"casual");
  assert.equal(res.details.summaryOnly,true);
  assert.match(res.details.session,/^[a-f0-9]{16}$/);
  assert.equal(res.details.recorded,0);
  assert.equal(res.details.pending,true);
  assert.equal(res.details.missed,0);
  await f.call("badwater_record",summaries);
  res=await f.call("badwater_status",{});
  assert.equal(res.details.recorded,1);
  assert.equal(res.details.pending,false);
  f.ctx.isProjectTrusted=()=>false;
  res=await f.call("badwater_status",{});
  assert.deepEqual(res.details,{project:"locked",io:null,recording:"off",summaryOnly:null,trusted:false,source:"pi-extension"});
});
test("before_agent_start preserves notes under sections, customPrompt, forceSystemPrompt and promptGuidelines",async t=>{
  const f=makePi(t);
  f.run("repo","init","--apply");
  await f.control("session casual");

  // 1. Structured sections (Pi 1.10.0 default)
  const sections={};
  const s1=f.prompt("one",{systemPromptOptions:{sections,promptGuidelines:[]}});
  assert.equal(s1,undefined);
  assert.match(sections.badwater,/Badwater native recording is active in casual mode/);

  // 2. Custom system prompt with sections still receives Badwater section
  const customSections={};
  const s2=f.prompt("two",{systemPromptOptions:{customPrompt:"Custom",sections:customSections,promptGuidelines:[]}});
  assert.equal(s2,undefined);
  assert.match(customSections.badwater,/Badwater native recording is active in casual mode/);

  // 3. Earlier extension returned replacement systemPrompt (forceSystemPrompt set): must append instead of silent drop
  const forcedSections={};
  const forcedGuidelines=[];
  const s3=f.prompt("three",{
    systemPrompt:"FORCED",
    systemPromptOptions:{forceSystemPrompt:"FORCED",sections:forcedSections,promptGuidelines:forcedGuidelines}
  });
  assert.match(s3,/^FORCED\n/);
  assert.match(s3,/Badwater native recording is active in casual mode/);
  assert.equal(forcedSections.badwater,undefined);
  assert.equal(forcedGuidelines.length,0);

  // 4. Legacy promptGuidelines-only host (no sections, no customPrompt)
  const guidelines=[];
  const s4=f.prompt("four",{systemPromptOptions:{promptGuidelines:guidelines}});
  assert.equal(s4,undefined);
  assert.ok(guidelines.some(line=>/Badwater native recording is active in casual mode/.test(line)));

  // 5. Legacy promptGuidelines host with customPrompt (no sections) falls back to systemPrompt
  const ignoredGuidelines=[];
  const s5=f.prompt("five",{systemPrompt:"CUSTOM",systemPromptOptions:{customPrompt:"CUSTOM",promptGuidelines:ignoredGuidelines}});
  assert.match(s5,/^CUSTOM\n/);
  assert.match(s5,/Badwater native recording is active in casual mode/);
  assert.equal(ignoredGuidelines.length,0);

  // 6. Untrusted workspace clears any stale sections.badwater
  f.ctx.isProjectTrusted=()=>false;
  const stale={badwater:"old"};
  f.prompt("six",{systemPromptOptions:{sections:stale}});
  assert.equal(stale.badwater,undefined);
});
test("agent_before_settle nudges once on unrecorded completed runs and never loops or nudges on abort",async t=>{
  const f=makePi(t);
  await f.control("session casual");
  f.prompt("Forgot to record");

  // Aborted or errored runs must never force a continuation
  assert.equal(f.handlers.agent_before_settle({outcome:"aborted",entries:[],continue:false},f.ctx),undefined);
  assert.equal(f.handlers.agent_before_settle({outcome:"error",entries:[],continue:false},f.ctx),undefined);
  // Already-continuing boundary waits for settlement
  assert.equal(f.handlers.agent_before_settle({outcome:"completed",entries:[],continue:true},f.ctx),undefined);

  // First completed settlement attempt injects one hidden custom message and preserves prior entries
  const prior={type:"custom",customType:"other",data:{ok:true}};
  const nudge=f.handlers.agent_before_settle({outcome:"completed",entries:[prior],continue:false},f.ctx);
  assert.equal(nudge.continue,true);
  assert.equal(nudge.entries.length,2);
  assert.equal(nudge.entries[0],prior);
  assert.equal(nudge.entries[1].type,"custom_message");
  assert.equal(nudge.entries[1].customType,"badwater-record-reminder");
  assert.equal(nudge.entries[1].display,false);
  assert.match(nudge.entries[1].content,/Call badwater_record once now/);

  // Second attempt on same unrecorded turn must not loop
  assert.equal(f.handlers.agent_before_settle({outcome:"completed",entries:[],continue:false},f.ctx),undefined);
  f.handlers.agent_settled({},f.ctx);
  assert.match(f.notices.at(-1).text,/No Badwater entry was recorded/);
  assert.match(f.labels.get("badwater"),/⚠ 1 missed$/);

  // Recorded turn settles cleanly without nudge
  f.prompt("Recorded turn");
  await f.call("badwater_record",summaries);
  assert.equal(f.handlers.agent_before_settle({outcome:"completed",entries:[],continue:false},f.ctx),undefined);
  f.handlers.agent_settled({},f.ctx);
  assert.match(f.labels.get("badwater"),/✓ 1 recorded · ⚠ 1 missed$/);
});
test("queued user messages arm summary-only pending, custom messages do not, and failed writes preserve pending",async t=>{
  const f=makePi(t);
  await f.control("session full");

  // Custom trigger does not arm pending
  f.handlers.before_agent_start({messageType:"custom",systemPrompt:"prior"},f.ctx);
  f.handlers.message_start({message:{role:"custom",content:"bg notice"}},f.ctx);
  await assert.rejects(f.call("badwater_record",summaries));

  // Initial prompt preserves raw text; missing lines fails without clearing pending or bumping count
  f.prompt("Exact initial prompt");
  await assert.rejects(f.call("badwater_record",{summary:"S",changes:"C",tests:"T"}));
  assert.equal((await f.call("badwater_status",{})).details.pending,true);
  assert.equal((await f.call("badwater_status",{})).details.recorded,0);
  const first=await f.call("badwater_record",summaries);
  assert.equal(first.details.promptStored,true);
  assert.equal((await f.call("badwater_status",{})).details.recorded,1);

  // Queued follow-up user message mid-run (no before_agent_start) arms summary-only pending
  f.handlers.message_start({message:{role:"user",content:[{type:"text",text:"Queued follow-up"}]}},f.ctx);
  assert.equal((await f.call("badwater_status",{})).details.pending,true);
  const second=await f.call("badwater_record",summaries);
  assert.equal(second.details.promptStored,false);
  assert.equal((await f.call("badwater_status",{})).details.recorded,2);

  // Compaction keeps active recording and reloads guide; missing record tools are restored
  f.pi.setActiveTools(["read","bash"]);
  f.handlers.session_compact({},f.ctx);
  f.prompt("After compact");
  assert.ok(f.pi.getActiveTools().includes("badwater_record"));
  assert.equal((await f.call("badwater_status",{})).details.recorded,2);
  assert.equal((await f.call("badwater_status",{})).details.pending,true);
});
test("session_tree, abort, tool scrub, and externally closed session are handled cleanly",async t=>{
  const f=makePi(t);
  f.run("repo","init","--apply");

  // Stray record tools are scrubbed when recording is off (both on session_tree and before_agent_start)
  f.pi.setActiveTools(["read","bash","badwater_record","badwater_link"]);
  f.handlers.session_tree({},f.ctx);
  assert.deepEqual(f.pi.getActiveTools(),["read","bash"]);
  assert.match(f.prompt("after tree"),/Reload the guide/);
  f.pi.setActiveTools(["read","bash","badwater_record"]);
  f.prompt("scrub while off");
  assert.deepEqual(f.pi.getActiveTools(),["read","bash"]);

  // Active recording survives session_tree, restores dropped tools, and reloads guide
  await f.control("session casual");
  const {session} = (await f.call("badwater_status",{})).details;
  f.pi.setActiveTools(["read","bash"]);
  f.handlers.session_tree({},f.ctx);
  assert.ok(f.pi.getActiveTools().includes("badwater_record"));
  assert.match(f.prompt("after active tree"),/Reload the guide/);

  // Escape/abort clears pending with info notice and does NOT poison missed counter
  f.handlers.agent_settled({aborted:true},f.ctx);
  assert.equal((await f.call("badwater_status",{})).details.missed,0);
  assert.equal(f.notices.at(-1).level,"info");
  assert.doesNotMatch(f.labels.get("badwater"),/missed/);

  // agent_before_settle restores missing badwater_record before requesting continuation
  f.prompt("nudge restores tool");
  f.pi.setActiveTools(["read","bash"]);
  const nudge=f.handlers.agent_before_settle({outcome:"completed",entries:[],continue:false},f.ctx);
  assert.equal(nudge.continue,true);
  assert.ok(f.pi.getActiveTools().includes("badwater_record"));

  // Externally closed session detaches Pi state on record failure instead of nagging forever
  f.run("session","off",session);
  await assert.rejects(f.call("badwater_record",summaries),/closed session/i);
  assert.equal((await f.call("badwater_status",{})).details.recording,"off");
  assert.deepEqual(f.pi.getActiveTools(),["read","bash"]);

  // Standalone CLI session status without ID redirects Pi models to badwater_status
  const cliStatus=JSON.parse(f.run("session","status"));
  assert.equal(cliStatus.mode,"off");
  assert.match(cliStatus.note,/badwater_status/);
});
