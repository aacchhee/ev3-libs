# EV3 library development

Generally choose efficient, pragmatic approaches over bombproof, overengineered ones.

Keep physical wiring in named values at the start of a program. Pass it into behaviours through parameters or a checked configuration. Validate socket families, duplicate assignments and required roles. Exercise alternative layouts in tests.

Keep compilation offline. Collect requirements where device checks are emitted for both compiler paths. A device snapshot must be read-only, with no change to sensor modes, files or motor state. Never infer a physical role from a device type. Preserve the brick's run-time checks even when a host has just checked the cables.

Run the normal and optimised test suites, including transport and simulator tests. Document physical verification separately. Keep private reports and development conversations out of public files and history. Use Andrey Chesnokov <aacchhee@gmail.com> for commits without co-author trailers.

## Checks and small errors

- Every push runs the offline tests of the library, about a minute. Keep the automatic checks that short.
- After a larger change, run the medium website tests of [Brick Studio](https://github.com/aacchhee/brickstudio/blob/main/AGENTS.md#checks-and-publishing) by hand with the new library, before its pin moves. A small fix needs only the short checks.
- Minor errors do not hold back a version. Put them on the list of small points and repair them together in one sweep.
- Fix a serious fault at once, one that makes a robot move unexpectedly, keeps it from stopping, loses a lesson or makes somebody get stuck.

## Licence

Keep the library under GPL-3.0-or-later and preserve the ev3_dc attribution and upstream notice when packaging the runtime.

## Briefs for long assignments

Save the full text of a long assignment as `checkpoints/<task>/BRIEF.md` in the project's private GitHub repository. Start the work with a short prompt that names the repository and the brief. Read the brief in full first, keep `PROGRESS.md` beside it and resume from both. To change a running assignment, change the brief. Independent reviewers get a neutral brief of their own.

## Regular GitHub checkpoints

Every worker must push a recoverable checkpoint for each substantial task. Start with the base revision and scope. Push the first useful changes immediately, then at each milestone and **at least every 10 minutes while unsaved work accumulates**, whichever comes first. Push before long builds, renders, reviews, waits or handoffs and as soon as costly results arrive. Skip empty commits. Never wait for a shutdown request.

Save unfinished work in the project’s private GitHub repository. Include the base SHA, local commits or a complete patch, new files, essential inputs and findings, test status and the exact next action. Exclude secrets, caches and restricted sources. Use a separate path per task and worker. Verify that GitHub has the commit and that the files can be restored. The coordinator checks every active workspace. If a push fails, keep the local copy, report the gap and retry promptly without force-pushing. A checkpoint never authorises publication or deployment.

## Shutdown and resumption

On **shutdown soon** or **shutdown now**, immediately save and push work from every assigned cloud workspace and worktree to the project’s private GitHub repository. Include unfinished changes, new source files and a short recovery brief. Start the backup before waiting for any process. Never put private checkpoints in public history. Verify the remote commit. Do not start new work under either command.

- **Shutdown soon** allows running tasks, including long ones, about 20 minutes in total to finish. Save results as they arrive. Stop anything still running in time to save the final state.
- **Shutdown now** interrupts running work immediately. Do not wait for reviews, renders or tests. Preserve partial results and mark interrupted checks as unfinished.

For both commands, update the brief and push again for any changes since the first snapshot. Include the base revision, last completed step, open issues, evidence, interrupted work and exact next action. Report any unsynced files. On resumption read the latest private brief first and restore in an isolated checkout before continuing.
