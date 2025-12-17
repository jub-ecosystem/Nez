# Deployer SDK

Overview
- The SDK provides the core set of capabilities to create, configure and deploy projects from the `deployer` service.
- It is designed as an internal Python library that exposes operations to manage projects, packaging, deployment and orchestration of background tasks, and it integrates with the included web interface.

Purpose
- Make deployment operations available to other components (CLI, webapp and scripts) without duplicating logic.
- Centralize configuration, validations and persistence of project state.

Main components
- Core module: `sdk.py` — implements high-level functions and classes that perform the main operations.
- Web application: `webapp.py` — adapts parts of the SDK to expose an HTTP/HTML interface (UI for project management via browser).
- Background task launcher: `background_launcher.py` — manages processes or jobs that must run outside the main thread.
- Dependencies: `requirements.txt` — lists Python libraries required.
- Container: `Dockerfile` — defines how to package the SDK/webapp into a container for reproducible deployments.

Relevant files and folders
- `sdk.py`: core SDK logic.
- `webapp.py`: integration with HTTP layer and templates.
- `background_launcher.py`: handling background jobs.
- `templates/`: HTML templates used by the webapp (`index.html`, `project.html`).
- `projects/`: example project structure with `state.json` files and `cfg-files/`.
- `scripts/`: helper utilities and scripts (for example `run_background.ps1`).
- CLI state files: `.puzzlemesh_current_project` and `.puzzlemesh_cli_state.json` (records active project/CLI state).

Highlighted features
- Project management: create, read and update project metadata and deployment state.
- Packaging and deployment: prepare artifacts, run validations and deliver to the configured target environment.
- Task orchestration: start and monitor long-running jobs (e.g., build or sync tasks) through the background launcher.
- Web interface: pages and views to list projects, view details and trigger SDK actions from a browser.
- CLI integration: the CLI uses SDK functions to implement user commands.

Requirements and environment
- Runs under Python (version compatible with the packages in `requirements.txt`).
- Ready to be containerized via the provided `Dockerfile`.
- Needs filesystem access to read/write the `projects/` folder and state files.

Configuration and state
- The SDK persists per-project state using JSON files (`projects/<project>/state.json`).
- It also relies on configuration files under `projects/<project>/cfg-files/` for project-specific parameters.

Security considerations
- Validate and sanitize inputs coming from the web or CLI before performing system operations.
- Restrict write/execute permissions on directories that contain artifacts and state files.
- Use secure secret management if the SDK requires credentials (do not store secrets in plaintext inside `projects/`).

Best practices and maintenance
- Keep `requirements.txt` up to date and test the `Dockerfile` after dependency changes.
- Version API changes in `sdk.py` to avoid breaking consumers (CLI, webapp, scripts).
- Provide clear logs from `background_launcher.py` and the SDK to ease debugging.

Common troubleshooting
- If the webapp does not show projects, check filesystem permissions and the presence of `projects/<project>/state.json`.
- If a background job does not start, review `background_launcher` logs and execution permissions for the associated script.
- Dependency errors: install libraries listed in `requirements.txt` and verify version compatibility.

Getting started
- See the `README.md` in this folder for high-level instructions.
- Inspect `projects/mi_proyecto/state.json` as an example of state structure.
