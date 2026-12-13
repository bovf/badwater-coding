import json
import os
import subprocess as sp
import sys
import tempfile
import unittest
from pathlib import Path

bw=Path(__file__).resolve().parents[1]/'skills'/'badwater-coding'
repo=bw/'scripts/repo.py'
standalone=bw/'assets/session.py'
class Project(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.git("init","-q")
        self.git('config','user.name','User')
        self.git('config','user.email','unit@example.invalid')
        self.agent='.agent'
    def cmd(self,*args,fail=False,data=None):
        p=sp.run(args,cwd=self.root,capture_output=True,text=True,input=data,check=False)
        self.assertEqual(p.returncode==0,not fail,(args,p.stdout,p.stderr))
        return p.stderr if fail else p.stdout
    def git(self,*args,**kwargs): return self.cmd('git',*args,**kwargs)
    def r(self,*args,**kwargs):return self.cmd(sys.executable,repo,*args,**kwargs)
    def check(self,*args,**kwargs):return self.cmd(sys.executable,self.agent+'/check.py',*args,**kwargs)
    def session(self,*args,script=None,fail=False,**kwargs):
        result=self.cmd(sys.executable,script or self.agent+'/session.py',*args,fail=fail,**kwargs)
        return result if fail else json.loads(result)
    def init(self):
        self.r('init','--apply')
        self.check()
    def bootstrap(self):
        self.r('bootstrap','--apply')
        self.check(fail=True)
        self.write(self.agent+'/guidelines.md','# Local policy\n\nUse Go style.\n')
        self.write('agent/knowledgebase/index.md',f'# Docs\n\n[Rules](../../{self.agent}/rules.md)' )
        self.check('--reviewed-guidelines')
        self.check()
    def write(self,path,body):
        target=self.root/path
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(body)
        return target
    def snapshot(self):
        return {str(x.relative_to(self.root)):x.read_bytes() for x in self.root.rglob('*') if x.is_file() and '.git' not in x.parts}
    def turn(self,sid,*args,prompt='Hello',**kw):
        return self.session('record',sid,*args,data=json.dumps({"prompt":prompt,"summary":"Request","changes":"Diff","tests":"Checked","lines":"file:2-5"}),**kw)
class Suite(Project):
    def test_reject_package_as_target(self):
        message = self.r("bootstrap", "--root", str(bw.parent.parent), fail=True)
        self.assertIn("outside the Badwater package", message)

    def test_preview_repeat_and_context(self):
        self.r('init')
        self.assertEqual({},self.snapshot())
        self.init()
        snap=self.snapshot()
        self.assertIn('C11',self.check('--context'))
        self.r('bootstrap','--apply')
        self.assertEqual(snap,self.snapshot())
        self.git('add','.')
        self.git('commit','-qm','Core')
        self.check('--base','HEAD')
        self.write('.agent/guidelines.md','New rules')
        self.write('agent/knowledgebase/index.md','# Verified')
        self.check(fail=True)
        self.check('--reviewed-guidelines')
        self.check('--base','HEAD',fail=True)
    def test_existing_collision_scope_crlf(self):
        self.agent='.agent/badwater'
        prefix=b'# Private\r\nHave existing conventions\r\n'
        (self.root/'AGENTS.md').write_bytes(prefix)
        self.write('cli/AGENTS.md','Nested')
        self.write('.agent/README.md','Local')
        self.write('.github/copilot-instructions.md','Extra')
        self.write('.cursor/rules/main.mdc','text')
        self.write('.claude/CLAUDE.md','agent')
        self.write('.codex/config.toml','local')
        self.write('.env','private')
        self.write('app.py','try:\n    pass\nexcept ValueError:\n    pass\n')
        self.write('README.md','TODO')
        self.r('init','--apply',fail=True)
        previous=self.snapshot()
        inv=json.loads(self.r('inspect'))
        for x in ['cli/AGENTS.md','.agent/README.md','.github/copilot-instructions.md','.cursor/rules/main.mdc','.claude/CLAUDE.md','.codex/']:
            self.assertIn(x,inv['guidance'])
        self.assertNotIn('.env',self.r('audit'))
        self.assertIn('R5',self.r('audit'))
        self.assertIn('C4',self.r('audit'))
        self.assertEqual(previous,self.snapshot())
        self.bootstrap()
        self.assertTrue((self.root/'AGENTS.md').read_bytes().startswith(prefix))
        self.assertEqual((self.root/'AGENTS.md').read_bytes().count(b'badwater-coding:begin'),1)
        for key,data in previous.items():
            if key!='AGENTS.md': self.assertEqual(data,(self.root/key).read_bytes())
        self.assertIn('.agent/badwater/',self.check('--context'))
        self.session('start','casual')
        self.check()
    def test_drift_blocks(self):
        self.init()
        self.write('.agent/codestyle.md','new')
        self.assertIn('codestyle.md',self.check(fail=True))
        self.check('--reviewed-guidelines',fail=True)
        self.r('bootstrap','--apply')
        self.assertEqual((self.root/'.agent/codestyle.md').read_text(),'new')
    def test_missing_block(self):
        self.init()
        self.write('AGENTS.md','No entry')
        self.check(fail=True)
        self.r('bootstrap','--apply',fail=True)
    def test_broken_link(self):
        self.init()
        self.write('agent/knowledgebase/more.md','[missing](some.md)')
        self.assertIn('broken local link',self.check(fail=True))
    def test_safe_symlink(self):
        with tempfile.TemporaryDirectory() as external:
            (self.root/'.agent').symlink_to(external,target_is_directory=True)
            self.r('bootstrap','--apply',fail=True)
            self.session('start','full',script=standalone,fail=True)
            self.assertEqual([],list(Path(external).iterdir()))
    def test_root_symlink(self):
        path=self.write('owned.md','mine')
        (self.root/'AGENTS.md').symlink_to(path)
        self.r('bootstrap','--apply',fail=True)
        self.assertEqual(path.read_text(),'mine')
        self.assertFalse((self.root/'.agent').exists())
    def test_kb_standalone(self):
        self.r('knowledge','--apply')
        self.assertEqual(list(self.snapshot()),['agent/knowledgebase/index.md'])
        self.write('agent/knowledgebase/index.md','# Home\n<!-- badwater:knowledge -->\nMine')
        self.r('knowledge','--apply')
        self.r('bootstrap','--apply')
        self.assertIn('Mine',(self.root/'agent/knowledgebase/index.md').read_text())
        self.assertTrue((self.root/'.agent/rules.md').exists())
    def test_ignored_home(self):
        self.write('.gitignore','.agent/\n')
        self.r('bootstrap','--apply')
        self.assertIn('ignored',self.check(fail=True))
    def test_prompt_modes(self):
        self.init()
        self.assertEqual('off', self.session('status')['mode'])
        self.assertFalse((self.root/'.agent/sessions/local').exists())
        opened=self.session('start','casual')
        sid=opened['session']
        self.assertRegex(sid,r'^[0-9a-f]{16}$')
        self.turn(sid,prompt='OMITTHIS')
        self.session('mode',sid,'gestapo')
        self.turn(sid,prompt='user prompt\npassword=HIDDEN')
        self.turn(sid,'--summary-only',prompt='OMITTHIS')
        self.session('mode',sid,'full','--summary-only')
        self.turn(sid,prompt='OMITTHIS')
        self.session('mode',sid,'full','--whole-prompts')
        text='αβ\n'*2500
        new=self.turn(sid,prompt=text)
        log=self.root/opened['log']
        self.assertEqual(text,(log.parent/new['attachment']).read_text())
        self.assertNotIn('OMITTHIS',log.read_text())
        self.assertNotIn('HIDDEN',log.read_text())
        self.assertIn('user prompt',log.read_text())
        self.assertIn('REDACTED',log.read_text())
        self.assertEqual(5,self.session('status',sid)['turns'])
        self.session('off',sid)
        self.turn(sid,fail=True)
        self.session('off',sid)
        self.assertEqual('off',self.session('status',sid)['mode'])
        self.assertEqual(10,len(self.session('show',sid)))
        self.assertNotIn('local/', self.git('status','--porcelain','-uall'))
        self.check()
        (log.parent/new['attachment']).write_text('tampered')
        self.session('show',sid,fail=True)
    def test_standalone_no_git(self):
        self.root=self.root/'project'; self.root.mkdir()
        (self.root/'.gitignore').write_text('')
        with tempfile.TemporaryDirectory() as d:
            self.root=Path(d)
            opened=self.session('start','full',script=standalone)
            self.turn(opened['session'],script=standalone)
            self.session('off',opened['session'],script=standalone)
            self.bootstrap()
    def test_two_sessions_and_chain(self):
        self.init()
        first=self.session('start','casual')
        second=self.session('start','full')
        self.turn(first['session'])
        self.session('off',first['session'])
        self.turn(second['session'])
        self.assertEqual(1,self.session('status',second['session'])['turns'])
        log=self.root/first['log']
        log.write_text(log.read_text().replace('Request','Changed'))
        self.session('show',first['session'],fail=True)
        self.session('status','../../etc',fail=True)
    def test_verified_commit(self):
        self.init()
        self.write('existing','first\n')
        self.git('add','.')
        self.git('commit','-qm','base')
        sid=self.session('start','full')['session']
        self.write('existing','staged by someone else\n')
        self.git('add','existing')
        self.write('path with spaces.txt','example\nsecond\n')
        self.git('add','path with spaces.txt')
        turn=self.turn(sid)
        entry=turn['entry']
        self.session('link',sid,entry,'HEAD',fail=True)
        self.git('commit','--only','-m','Fix','--trailer',turn['trailers'][0],'--trailer',turn['trailers'][1],'--','path with spaces.txt')
        linked=self.session('link',sid,entry)
        self.assertEqual(linked['commit'],self.git('rev-parse','HEAD').strip())
        recap=json.loads(self.cmd(sys.executable,'-I','-B',bw/'scripts/onboard.py','--session',sid))
        self.assertEqual(recap['previous'][0]['commits'],[linked['commit'][:12]])
        self.assertEqual('existing',self.git('diff','--cached','--name-only').strip())
        self.assertIn('@@ -0,0 +1,2 @@',self.session('show',sid)[-1]['hunks'])
        self.session('link',sid,entry,fail=True)
        self.session('link',sid,'0'*16,fail=True)
        self.assertIn(linked['commit'],self.git('log','--all','--fixed-strings','--grep=Badwater-Session: '+sid,'--format=%H'))
    def test_ambiguous_trailers(self):
        self.init()
        sid = self.session('start','full')['session']
        turn = self.turn(sid)
        self.write('file', 'content')
        self.git('add','file')
        self.git('commit','-qm', 'Fixture\n\n' + '\n'.join(turn['trailers'])
                 + '\nbadwater-entry: 0123456789abcdef')
        self.session('link', sid, turn['entry'], fail=True)
        self.assertEqual(self.session('status', sid)['commits'], 0)

    def test_summary_preference(self):
        self.init()
        opened=self.session('start','full','--summary-only')
        sid=opened['session']
        for target in ['gestapo','casual','full']:
            self.assertTrue(self.session('mode',sid,target)['summary_only'])
            self.turn(sid,prompt='SECRETREQUEST')
        self.assertNotIn('SECRETREQUEST',(self.root/opened['log']).read_text())
        self.session('mode',sid,'gestapo','--whole-prompts')
        self.turn(sid,prompt='WHOLEPROMPT')
        self.assertIn('WHOLEPROMPT',(self.root/opened['log']).read_text())
        self.session('mode',sid,'casual')
        self.assertFalse(self.session('mode',sid,'gestapo')['summary_only'])
    def test_seed_does_not_pass_for_existing(self):
        self.write('main.go','package main')
        self.r('bootstrap','--apply')
        old=(self.root/'.agent/policy.sha256').read_bytes()
        self.write('.agent/guidelines.md','# Policy')
        self.assertIn('knowledge seed',self.check('--reviewed-guidelines',fail=True))
        self.assertEqual(old,(self.root/'.agent/policy.sha256').read_bytes())
    def test_forced_tracked_session(self):
        self.init()
        opened=self.session('start','casual')
        self.git('add','-f','--',opened['log'])
        self.turn(opened['session'],fail=True)
        self.check(fail=True)
    def test_ignore_secret_dirs(self):
        self.write('src/feature.go','package feature')
        self.write('node_modules/ext/foo.js','throw')
        self.write('build/out.js','// generated do not edit')
        self.write('nested/.env.dev','foo')
        self.write('data/passwords.txt','private')
        data=self.r('audit')
        self.assertNotIn('.env.dev',data)
        self.assertNotIn('passwords.txt',data)
        self.assertIn('generated, locate source',data)
        self.assertNotIn('foo.js',data)
        self.assertIn('feature.go',data)


import runpy


class Sweep(Project):
    def track(self, *args, fail=False, data=None):
        answer=self.cmd(sys.executable,bw/'assets/sweep.py',*args,fail=fail,data=data)
        return answer if fail else json.loads(answer)
    def rows(self):
        script=runpy.run_path(str(bw/'assets/sweep.py'))
        old=os.getcwd()
        try:
            os.chdir(self.root)
            return script['read_tracker']()[1]
        finally:
            os.chdir(old)
    def mark_test_fixture(self):
        batch=[]
        for path,(kind,_,decision,_) in self.rows().items():
            if decision!='pending':continue
            action='keep' if kind in ('directory','file') else 'remove' if kind in ('absent','removed') else 'boundary'
            batch.append({"path":path,"decision":action,"evidence":'Fixture tested '+path})
        if batch:self.track('mark',data=json.dumps(batch))
    def finish(self,fail=False):
        return self.track('finish','--architecture','Reviewed folder ownership','--relationships','traced all imports','--docs','links checked','--checks','test harness',fail=fail)
    def test_inventory(self):
        self.write('.gitignore','cache/\n')
        self.write('cache/data','test')
        self.write('main.zig','test')
        self.write('vendor/file','test')
        self.write('unusual.noext','test')
        self.write('long', 'x'*(1024*1024+100))
        self.write('.env','secretToken')
        self.write('assets/image.bin','\0\1')
        self.write('conf/empty.cfg','')
        self.write('.agent/sessions/local/12345/secret','private')
        (self.root/'empty').mkdir()
        (self.root/'link').symlink_to('/no/such/file')
        self.track('start')
        rows=self.rows()
        self.assertIn('empty',rows)
        for key in ['long','vendor/file','unusual.noext','main.zig','assets/image.bin','conf/empty.cfg']:self.assertEqual(rows[key][0],'file')
        self.assertEqual('ignored',rows['cache'][0])
        self.assertEqual('private',rows['.env'][0])
        self.assertEqual('link',rows['link'][0])
        self.assertNotIn('.agent/sessions/local',rows)
        self.assertNotIn('secretToken',(self.root/'agent/knowledgebase/sweep.md').read_text())
        self.track('mark','.env','keep','read',fail=True)
        self.mark_test_fixture()
        self.assertTrue(self.finish()['state']['finished'])
    def test_resume_new_changed_deleted(self):
        self.write('src/old.js','1'); self.write('src/live.js','2'); self.write('keep','stable')
        self.track('start')
        self.mark_test_fixture()
        self.write('src/live.js','3')
        self.write('src/new.js','test')
        (self.root/'src/old.js').unlink()
        self.finish(fail=True)
        rows=self.rows()
        self.assertEqual(rows['src/old.js'][0],'removed')
        self.assertEqual(rows['keep'][2],'keep')
        for path in ['src','src/live.js','src/new.js','src/old.js','.']:
            self.assertEqual('pending',rows[path][2])
        self.track('mark','src/new.js','blocked','pending contract')
        self.mark_test_fixture()
        self.assertEqual(self.track('status')['remaining'],1)
        self.finish(fail=True)
        self.track('start','--fresh',fail=True)
        self.track('mark','src/new.js','split','Separated policy and I/O')
        self.assertTrue(self.finish()['state']['finished'])
        self.assertTrue(self.track('sync')['state']['finished'])
        self.track('start','--fresh')
        self.assertNotIn('src/old.js',self.rows())
    def test_paths_and_atomicity(self):
        key='src/strange `a` ü\nfile.txt'
        self.write(key,'sample')
        self.track('start')
        snap=self.snapshot()
        self.track('mark',data=json.dumps([
            {"path":key,"decision":"keep","evidence":"good"},
            {"path":"no","decision":"keep","evidence":"no"},
        ]),fail=True)
        self.assertEqual(snap,self.snapshot())
        self.track('mark', key,'simplify','kept unicode ü and `tokens`')
        self.assertEqual(self.rows()[key][2],'simplify')
        self.track('mark',key,'revisit','Callers changed')
        self.assertEqual(self.rows()[key][2],'revisit')
        self.write('agent/knowledgebase/.sweep.lock','lock')
        self.track('sync',fail=True)
    def test_review_needs_real_evidence_even_after_a_manual_edit(self):
        self.write('main.go','package main')
        self.track('start')
        self.mark_test_fixture()
        tracker = self.root/'agent/knowledgebase/sweep.md'
        text = tracker.read_text()
        tracker.write_text(text.replace('Fixture tested main.go', ''))
        before = self.snapshot()
        self.finish(fail=True)
        self.assertEqual(self.snapshot(), before)
        tracker.write_text(text.replace('**keep**', '**boundary**'))
        self.finish(fail=True)

    def test_collisions(self):
        self.write('agent/knowledgebase/sweep.md','# Manually written')
        snap=self.snapshot()
        self.track('start',fail=True)
        self.track('sync',fail=True)
        self.assertEqual(snap,self.snapshot())
    def test_symlink(self):
        (self.root/'agent').symlink_to(self.root/'foreign',target_is_directory=True)
        self.track('start',fail=True)
        self.r('bootstrap','--apply',fail=True)
        self.assertFalse((self.root/'foreign').exists())
    def test_orphaned_legacy(self):
        self.init()
        self.track('start')
        self.track('sync')
        self.check()
        self.track('mark','.agent/check.py','keep','Helper validated')
        self.assertFalse('sweep.md' in self.rows())
        self.assertNotIn('agent/knowledgebase/sweep.md',self.rows())
        self.mark_test_fixture()
        self.finish()
        self.check()
    def legacy(self,home):
        self.agent=home
        def prior(name):
            fixture = Path(__file__).parent / "fixtures" / "legacy" / name
            return (fixture if fixture.exists() else bw/"assets"/name).read_text().replace("@HOME@",home)
        tools=runpy.run_path(str(bw/'assets/check.py'))
        entry=prior('entry.md')
        self.write('AGENTS.md','# Custom instructions\n'+entry)
        self.write(home+'/knowledge/index.md','# Docs\n\nSee [rules](../rules.md) and [more](topic/extra.md).\n')
        self.write(home+'/knowledge/topic/extra.md','More info. Run `pytest` and see [style](../../codestyle.md)\n')
        self.write(home+'/knowledge/picture.png','sample')
        if home!='.agent':self.write('.agent/README.md','prior')
        locked={'AGENTS.md':tools['block'](entry),'guidelines.md':'# Local policies\n[Knowledge](knowledge/index.md)\n','sessions/.gitignore':'/local/\n'}
        for key,file in zip(['README.md','rules.md','codestyle.md','check.py','session.py','sessions/README.md'],['guide.md','rules.md','codestyle.md','check.py','session.py','sessions.md']):
            locked[key]=prior(file)
        for key,value in locked.items():
            if key!='AGENTS.md':self.write(home+'/'+key,value)
        self.write(home+'/policy.sha256',tools['fingerprint'](locked))
        self.check()
    def migrate(self,*args,**kwargs):return self.cmd(sys.executable,bw/'scripts/upgrade.py',*args,**kwargs)
    def test_io_mode_is_pinned_and_reversible(self):
        self.init()
        before=self.snapshot()
        self.assertEqual(json.loads(self.r("io")),{"io":"adaptive"})
        self.r("io","strict")
        self.assertEqual(before,self.snapshot())
        for mode in ["strict","off","adaptive"]:
            self.r("io",mode,"--apply")
            self.assertIn("In/Out mode: "+mode,self.check("--context"))
            self.migrate("--apply")
            self.assertEqual(json.loads(self.r("io"))["io"],mode)
        self.assertEqual(before,self.snapshot())
        self.write(".agent/rules.md","custom without review")
        frozen=self.snapshot()
        self.r("io","off","--apply",fail=True)
        self.assertEqual(frozen,self.snapshot())
    def test_io_upgrade_v2_with_collision(self):
        self.write(".agent/README.md","other")
        self.r("bootstrap","--apply")
        self.agent=".agent/badwater"
        home=self.root/self.agent
        self.write(self.agent+"/guidelines.md","# Local decisions")
        self.write("agent/knowledgebase/index.md","# Retain this")
        self.write(self.agent+"/sessions/local/example.txt","private")
        style=(home/"codestyle.md").read_text().split("## C13")[0].rstrip()+"\n"
        sweep=(home/"sweep.md").read_text().replace("Apply C13 in the project’s In/Out mode. Compare the opening boundary with actual dependencies and callers, including Zig","Include Zig")
        self.write(self.agent+"/codestyle.md",style)
        self.write(self.agent+"/sweep.md",sweep)
        tools=runpy.run_path(str(bw/"assets/check.py"))
        locked={key:(home/key).read_text() for key in tools["PIN"]}
        locked["AGENTS.md"]=tools["block"]((self.root/"AGENTS.md").read_text())
        self.write(self.agent+"/policy.sha256",tools["fingerprint"](locked))
        self.check()
        before=self.snapshot()
        self.migrate()
        self.assertEqual(before,self.snapshot())
        self.migrate("--apply")
        self.assertIn("In/Out mode: adaptive",self.check("--context"))
        self.r("io","strict","--apply")
        self.assertIn("In/Out mode: strict",self.check("--context"))
        self.assertEqual((home/"guidelines.md").read_text(),"# Local decisions")
        self.assertEqual((self.root/".agent/README.md").read_text(),"other")
        self.assertEqual((home/"sessions/local/example.txt").read_text(),"private")
        self.assertEqual((self.root/"agent/knowledgebase/index.md").read_text(),"# Retain this")
    def test_failed_setup_and_migration_restore_the_checkout(self):
        # Fail after several successful writes, not at preflight.
        injection = """
import sys
sys.path.insert(0, sys.argv[1])
import repo, upgrade
original = repo.put
calls = 0
def unreliable(*args):
    global calls
    calls += 1
    if calls == 4:
        raise OSError("fixture: write interrupted")
    original(*args)
repo.put = unreliable
root = repo.Path.cwd()
if sys.argv[2] == "setup":
    repo.setup(root, "bootstrap", True)
else:
    upgrade.upgrade(root, True)
"""
        self.write('.agent/README.md', 'Pre-existing guide')
        for action in ('setup', 'upgrade'):
            if action == 'upgrade':
                self.legacy('.agent/badwater')
            before = self.snapshot()
            dirs = {p for p in self.root.rglob('*') if p.is_dir()}
            failure = self.cmd(sys.executable, '-B', '-c', injection, bw/'scripts', action, fail=True)
            self.assertIn('fixture: write interrupted', failure)
            self.assertEqual(set(before), set(self.snapshot()))
            self.assertEqual(before, self.snapshot())
            self.assertEqual(dirs, {p for p in self.root.rglob('*') if p.is_dir()})
        self.verify_move()

    def test_upgrade(self):
        self.legacy('.agent')
        self.verify_move()
    def test_upgrade_collision(self):
        self.legacy('.agent/badwater')
        self.verify_move()
        self.assertEqual((self.root/'.agent/README.md').read_text(),'prior')
    def verify_move(self):
        before=self.snapshot()
        self.migrate()
        self.assertEqual(before,self.snapshot())
        self.migrate('--apply')
        self.check('--context')
        self.assertIn('# Custom instructions',(self.root/'AGENTS.md').read_text())
        self.assertFalse((self.root/self.agent/'knowledge').exists())
        self.assertEqual((self.root/'agent/knowledgebase/picture.png').read_text(),'sample')
        self.assertEqual('sample', (self.root/'agent/knowledgebase/picture.png').read_text())
        after=self.snapshot()
        self.migrate('--apply')
        self.assertEqual(after,self.snapshot())
    def test_abort_if_drift(self):
        self.legacy('.agent')
        self.write('.agent/codestyle.md','local custom')
        before=self.snapshot()
        self.migrate('--apply',fail=True)
        self.assertEqual(before,self.snapshot())
    def test_upgrade_foreign_index(self):
        self.legacy('.agent')
        self.write('agent/knowledgebase/index.md','foreign')
        before=self.snapshot()
        self.migrate('--apply',fail=True)
        self.assertEqual(before,self.snapshot())
    def test_staged_deletion_stays_confirmed(self):
        file=self.write('old','retired')
        self.git('add','old')
        self.git('commit','-qm','base')
        self.track('start')
        file.unlink()
        self.track('sync')
        self.mark_test_fixture()
        self.finish()
        self.git('add','--','old')
        self.assertTrue(self.track('sync')['state']['finished'])
    def test_standalone_legacy_collision(self):
        self.write('.agent/knowledge/index.md','# Docs\n<!-- badwater:knowledge -->\nGoals')
        snapshot=self.snapshot()
        self.r('knowledge','--apply',fail=True)
        self.r('bootstrap','--apply',fail=True)
        self.assertEqual(self.snapshot(),snapshot)

class Briefing(Project):
    def onboard(self,*args,fail=False):
        result=self.cmd(sys.executable,'-I','-B',bw/'scripts/onboard.py','--json',*args,fail=fail)
        return result if fail else json.loads(result)

    def test_scoped_policy_and_unchanged_worktree(self):
        self.write('.agent/README.md','keep existing instructions')
        self.agent='.agent/badwater'
        self.write('src/AGENTS.md','respect the scope')
        self.write('src/amount.py','initial')
        self.write('HANDOFF.md','read the design')
        self.bootstrap()
        self.r('io','strict','--apply')
        self.git('add','.')
        self.git('commit','-qm','private commit subject')
        self.write('src/amount.py','staged')
        self.git('add','src/amount.py')
        self.write('src/amount.py','unstaged')
        self.write('.env.local','do not read')
        before=self.snapshot()
        index=(self.root/'.git/index').read_bytes()
        result=self.onboard('--root','src')
        self.assertEqual({'home':self.agent,'io':'strict','fingerprints':'match'},result['policy'])
        self.assertIn('src/AGENTS.md',result['read'])
        self.assertEqual(result['handoffs'],['HANDOFF.md'])
        self.assertEqual(result['git']['staged'],1)
        self.assertEqual(result['git']['unstaged'],1)
        self.assertEqual(result['git']['untracked'],1)
        self.assertNotIn('.env.local',str(result))
        self.assertNotIn('private commit subject',str(result))
        self.assertEqual(before,self.snapshot())
        self.assertEqual(index,(self.root/'.git/index').read_bytes())

    def test_briefing_hides_private_path_names(self):
        self.write('.aws/credentials.ini','fixture')
        self.write('.gnupg/keys/example','fixture')
        self.write('app.py','print(1)')
        result = self.onboard()
        self.assertEqual(result['git']['sample'], [['??', 'app.py']])
        self.assertNotIn('.gnupg', self.r('audit'))

    def test_unmanaged_and_non_git_project(self):
        self.write('README.md','local project')
        self.write('AGENTS.md','local instructions')
        before=self.snapshot()
        result=self.onboard()
        self.assertIsNone(result['policy'])
        self.assertEqual(result['git']['recent'],[])
        self.assertEqual(result['anchors'],['README.md'])
        self.assertEqual(before,self.snapshot())
        with tempfile.TemporaryDirectory() as folder:
            result=self.onboard('--root',folder)
            self.assertIsNone(result['git'])
            self.assertEqual([],list(Path(folder).iterdir()))

    def test_saved_sweep_is_not_resumed(self):
        self.init()
        path=self.write('logic.py','code')
        self.cmd(sys.executable,bw/'assets/sweep.py','start')
        self.cmd(sys.executable,bw/'assets/sweep.py','mark','logic.py','blocked','ask for a decision')
        path.write_text('a later change')
        before=self.snapshot()
        result=self.onboard()
        self.assertEqual(result['sweep']['blocked'],1)
        self.assertEqual(result['sweep']['next'][0],'logic.py')
        self.assertEqual(before,self.snapshot())
        self.write('agent/knowledgebase/sweep.md','foreign file')
        self.assertIsNone(self.onboard()['sweep'])

    def test_selected_closed_history_only(self):
        self.init()
        opened=self.session('start','full')
        sid=opened['session']
        self.turn(sid,prompt='omitted private prompt')
        self.turn(sid,prompt='private large attachment'*400)
        self.session('off',sid)
        before=self.snapshot()
        self.assertNotIn('previous',self.onboard())
        report=self.onboard('--session',sid)
        self.assertEqual(len(report['previous']),2)
        self.assertEqual(report['previous'][0]['changes'],'Diff')
        for text in ['omitted private prompt','private large attachment','Request']:
            self.assertNotIn(text,str(report))
        self.onboard('--session','../../unknown',fail=True)
        self.assertEqual(before,self.snapshot())
        self.assertEqual(self.session('status',sid)['mode'],'off')
        log=self.root/opened['log']
        log.write_text(log.read_text().replace('Diff','Changed'))
        self.onboard('--session',sid,fail=True)
        self.assertNotIn('previous',self.onboard())

    def test_untrusted_files_are_never_executed(self):
        self.init()
        self.write('.agent/check.py','open("should-not-exist","w").close()')
        self.write('.agent/sweep.py','open("should-not-exist","w").close()')
        self.write('agent/knowledgebase/sweep.md','bad tracker')
        before=self.snapshot()
        result=self.onboard()
        self.assertEqual(result['policy']['fingerprints'],'unverified')
        self.assertIsNone(result['sweep'])
        self.assertEqual(before,self.snapshot())
