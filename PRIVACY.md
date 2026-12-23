# Privacy Policy

**agent-estimate** is an open-source CLI tool that runs entirely in the environment where it is installed. When Claude runs its commands on your computer, as in Claude Code in your terminal, that is your computer. In Claude Code cloud sessions, chat on claude.ai, and most Cowork tasks, it is a separate cloud environment.

## Data Collection

This plugin does **not** collect or transmit any personal data, telemetry, or usage analytics. Any records it keeps are files in the environment where it runs, as described below, and it does not send them anywhere.

## Local Operation

All estimation calculations, calibration data, and wave planning run in that environment. The tool sends no data to external servers, apart from the optional GitHub requests below.

- **Files it reads:** the files you give it. If the current folder contains a `data.json` file, an estimate also reads recent work history from it, and the report can show an agent name and project name found there.
- **Files it writes:** none by default when it estimates. It stores observations in a local database only when you ask it to, and it writes an audit log only if you turn that on.

When you use the tool through Claude, your request and the tool's report are part of your conversation with Claude, which Anthropic handles under its own terms.

## Optional GitHub Integration

When using the `--issues` flag, the tool runs the `gh` CLI in that environment to read issue numbers, titles and descriptions from GitHub. These requests are read-only and use the credentials `gh` has there. We do not run a server in between and do not receive this data. The environment itself may route or restrict the requests. For example, Claude Code cloud sessions hosted by Anthropic send GitHub traffic through Anthropic's proxy.

## Third-Party Services

This plugin does not integrate with any third-party analytics, advertising, or tracking services.

## Contact

For questions about this policy, open an issue at <https://github.com/kiloloop/agent-estimate/issues>.
