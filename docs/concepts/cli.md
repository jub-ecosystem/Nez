# SDK Deployer CLI

Overview
- The CLI is the command-line interface that allows users and scripts to interact with the SDK to manage projects, orchestrate deployments and run auxiliary tasks.
- It serves as a convenience layer that validates inputs, maintains local state and delegates heavy logic to `sdk.py`.

Purpose
- Offer a simple, predictable set of commands to create, select, package and deploy projects.
- Keep the user experience consistent between the web interface and the command line.

Typical workflow (summary)
- Select or create project: choose the active project or initialize a new one.
- Prepare: validate project configuration and prepare necessary artifacts.
- Deploy: invoke SDK routines that perform deployment to the configured target.
- Monitor: check the status of deployments and background jobs.

Commands and actions (described without syntax)
- Project commands: list projects, select active project, show project state.
- Packaging/deployment commands: run preparation sequence and deploy artifacts.
- Background commands: start, stop or query jobs executed by the `background_launcher`.
- Help and diagnostics: show CLI status and basic logs.

Configuration and state files
- `.puzzlemesh_current_project`: indicates which project is currently active in the CLI.
- `.puzzlemesh_cli_state.json`: stores CLI metadata and possibly preferences or history.
- `projects/<project>/cfg-files/`: project-specific configuration read by the SDK and CLI.

Integration with the SDK
- The CLI calls functions exposed by `sdk.py` locally rather than reimplementing business logic.
- This ensures validations and effects on project state are consistent.

Auxiliary scripts
- `scripts/run_background.ps1`: example script to start background processes in Windows/PowerShell environments; the CLI can interact with such scripts or with the `background_launcher` depending on configuration.

Requirements
- Python and the dependencies listed in `requirements.txt`.
- Appropriate permissions to read/write project paths and to spawn processes (if the CLI starts local jobs).

Best practices for use
- Keep CLI and SDK versions aligned to avoid compatibility issues.
- Use example projects (`projects/mi_proyecto`) to test commands before running them against production projects.
- Inspect `.puzzlemesh_cli_state.json` when encountering unexpected CLI behavior (e.g., different active project than expected).

Common troubleshooting
- Command not found or import error: verify dependency installation and `PYTHONPATH` if needed.
- Inconsistent state between CLI and webapp: check `projects/<project>/state.json` and `.puzzlemesh_current_project`.
- Background job failures: verify permissions and review `scripts/run_background.ps1` and `background_launcher` logs.

Developer tips
- Add meaningful logs at CLI entry points to improve traceability.
- Avoid breaking changes in the SDK API without clear versioning; document new or modified commands in this `cli_en.md`.
