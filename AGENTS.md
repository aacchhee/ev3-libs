# EV3 library development

Keep physical wiring in named values at the start of a program. Pass it into behaviours through parameters or a checked configuration. Validate socket families, duplicate assignments and required roles. Exercise alternative layouts in tests.

Keep compilation offline. Collect requirements where device checks are emitted for both compiler paths. A device snapshot must be read-only, with no change to sensor modes, files or motor state. Never infer a physical role from a device type. Preserve the brick's run-time checks even when a host has just checked the cables.

Run the normal and optimised test suites, including transport and simulator tests. Document physical verification separately. Keep private reports and development conversations out of public files and history. Use Andrey Chesnokov <aacchhee@gmail.com> for commits without co-author trailers.

Keep the library under GPL-3.0-or-later and preserve the ev3_dc attribution and upstream notice when packaging the runtime.

## Shutdown and resumption

On **shutdown soon** or **shutdown now**, immediately save and push work from every assigned cloud workspace and worktree to the project’s private GitHub repository. Include unfinished changes, new source files and a short recovery brief. Start the backup before waiting for any process. Never put private checkpoints in public history. Verify the remote commit. Do not start new work under either command.

- **Shutdown soon** allows running tasks, including long ones, about 20 minutes in total to finish. Save results as they arrive. Stop anything still running in time to save the final state.
- **Shutdown now** interrupts running work immediately. Do not wait for reviews, renders or tests. Preserve partial results and mark interrupted checks as unfinished.

For both commands, update the brief and push again for any changes since the first snapshot. Include the base revision, last completed step, open issues, evidence, interrupted work and exact next action. Report any unsynced files. On resumption read the latest private brief first and restore in an isolated checkout before continuing.
