# Main application handoff

Work is on main. The command specification is in doc/README.md. The current
design uses separate Python CLI, controller and storage modules, per-command
handlers, Bash backend adapters and focused helpers in lib/.

- [x] Shared table engine and application store. The database API smoke test and isolated create, replace and traversal checks pass.
- [ ] Command parsing, dispatch, saved configurations and text/JSON lookup.
- [ ] Model resolution, cache preparation and backend scripts.
- [ ] Process supervision, resource monitoring and MCP integration.
- [ ] Interactive lookup and display helpers.
- [ ] Integration tests and user documentation.

Tests must use temporary table copies. Neither model backend is installed in
the current cloud environment. Check launch behavior with test executables.
