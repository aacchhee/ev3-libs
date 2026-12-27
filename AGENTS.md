# EV3 library development

Keep physical wiring in named values at the start of a program. Pass it into behaviours through parameters or a checked configuration. Validate socket families, duplicate assignments and required roles. Exercise alternative layouts in tests.

Keep compilation offline. Collect requirements where device checks are emitted for both compiler paths. A device snapshot must be read-only, with no change to sensor modes, files or motor state. Never infer a physical role from a device type. Preserve the brick's run-time checks even when a host has just checked the cables.

Run the normal and optimised test suites, including transport and simulator tests. Document physical verification separately. Keep private reports and development conversations out of public files and history. Use Andrey Chesnokov <aacchhee@gmail.com> for commits without co-author trailers.

Keep the library under GPL-3.0-or-later and preserve the ev3_dc attribution and upstream notice when packaging the runtime.
