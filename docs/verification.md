# Verification and integration references

## Candidate 0.4.1-rc.1

Local Linux checks used Node 22.24.0, npm 10.9.9, Python 3.14.10, Git 2.56.1
and Pi 1.10.0. The release lane repeats the Node and Python suites, Pi RPC
and demo self-check on both the checkout and the extracted candidate.

- **Data safety:** injected a failure midway through setup and a legacy
  knowledge move. The original code left files after a failed setup. The new
  tests compare every original file and directory. A separate 0.4.0 migration
  test exercised preview, apply, repeat and strict-mode preservation.
- **Recording:** reproduced stale status after trust loss and a cancelled
  command incorrectly saved as the next prompt. Coverage includes changes
  of project, conversation, fork, explicit resume, stop, omitted text,
  attachment integrity, ignored logs and ambiguous case-variant trailers.
- **Review:** private directory names are omitted from briefing samples. Blank
  evidence and incompatible decisions in saved checklists are rejected.
  Changing reviewed paths reopens them and blocked work prevents completion.
- **Pi:** real RPC with synthetic responses checks startup without a request,
  skill expansion, the footer, explicit recording, stop and manual compaction.
  The interactive trial was also checked in a real pseudo-terminal. It does
  not prove model quality or exercise a paid provider.
- **Other clients:** OpenCode 2.5.0 showed both skills in the live skills menu
  and refreshed the footer to strict. Antigravity 1.5.29 displayed the badge
  in the unauthenticated setup UI; ACP initialization and session creation
  succeeded. Signed-in discovery was not exercised. Codex, Claude Code and
  T3 Code were not installed; companion links and settings round trips used
  disposable profiles, not signed-in clients.
- **C13:** tested ES module exports and Python `__all__` in a disposable
  project through adaptive, strict, off and back. The programs stayed
  byte-identical and their public-interface tests passed. This checks that
  changing policy does not edit code, not that every language follows it.

The following older versions and client results are historical handoff evidence.

## Session onboarding in 0.4.0

- Pi 1.10.0 discovered both skills. A real RPC request for `/bw onboard refund policy` expanded the briefing procedure with the focus intact and left recording off. The fixture checks the messages reaching the model.
- The briefing was also exercised on a sample billing project containing a scoped design decision, uncommitted changes, a public handoff and a blocked sweep. A fresh agent located the open decision and identified the local edits. Project file checksums were unchanged.
- Codex, Claude Code and OpenCode returned both skills in their discovery interfaces using isolated profiles. Antigravity CLI required authentication for session creation. T3's interface was not tested.
- The automated suite covers unmanaged and non-Git directories, fallback policy locations, nested instructions, incomplete policy, saved progress, closed historical recordings and integrity failures.

## Integration baseline

- Pi 1.10.0 on Node 24, Linux x64. Installed a real local package, listed resources over RPC, ran slash commands, verified skill expansion, workspace reminders, recorder tool calls, summary-only mode and stop. The real terminal showed the badge at startup, after a strict-mode change, during casual recording and after stopping. The end-to-end fixture uses a deterministic local model server. It validates integration behavior independently of model quality.
- Claude Code 2.1.346. The control protocol returned the Badwater command during initialization.
- Codex CLI 0.172.0-alpha.2. The app server returned the skill in skills/list without discovery errors.
- OpenCode 1.19.6. Its debug skill inventory returned Badwater. OpenCode CLI 2.5.1 loaded the optional TUI adapter in an isolated profile, showed IO AUTO and refreshed to IO STRICT.
- Antigravity CLI 1.5.30. The skill link and its path were checked. ACP initialization worked. Starting a session required Google authentication, so skill discovery in a signed-in session remains unverified.
- T3 Code uses the selected provider. The Pi RPC side was tested. The T3 user interface was not run.

The Claude Code and Antigravity CLI status scripts were tested with representative JSON input and configuration round trips in temporary homes. Their live status bars have not been verified. The portable status command reports project readiness without looking at session logs.

## Reproduce

Run `npm test` from the package directory for the portable workflow suite, local install and removal checks, Claude import handling, context behavior, consent boundaries and verified local commit linking. Run `npm run test:pi` with Pi in PATH for the real extension test. These tests use disposable workspaces.

For manual checks, start a new trusted session in the installed client. In Pi use `/bw doctor`. In Codex or T3 open the skill picker. In Claude Code or Antigravity look for `/badwater-coding`. In OpenCode 2 use the `/skills` menu; older versions provide `opencode debug skill`. For a managed project, inspect AGENTS.md and run the project's policy check. A successful discovery check does not imply an agent has reviewed your project.

## Upstream interfaces

- [Pi packages](https://docs.pi.dev/latest/packages), [extensions](https://docs.pi.dev/latest/extensions) and [skills](https://docs.pi.dev/latest/skills)
- [T3 Code Pi provider](https://github.com/pingdotgg/t3code/blob/main/docs/user/providers-pi.md)
- [Antigravity skills](https://antigravity.google/docs/skills/)
- [Claude Code skills](https://code.claude.com/docs/en/skills)
- [Codex skills](https://developers.openai.com/codex/skills/)
- [OpenCode skills](https://opencode.ai/docs/skills/)
- [Claude Code status line](https://code.claude.com/docs/en/statusline)
- [Antigravity CLI status line](https://antigravity.google/docs/cli/statusline/)
- [OpenCode CLI plugins](https://opencode.ai/docs/cli/plugins) and [TUI slots](https://opencode.ai/docs/build/plugins/cli)
