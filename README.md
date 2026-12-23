# agent-estimate

Ask Claude how long an AI coding agent will take on a piece of work, and get a calculated answer instead of a guess.

For each task you get a best, likely and worst time, the time a person would need for the same work, and a warning when the task is too long for the model you plan to use. Give it several tasks and it also plans which ones can run in parallel.

## Try it

- "How long would an agent take to add OAuth login with Google and GitHub?"
- "Estimate these for two agents and tell me what can run in parallel: add rate limiting to the API, write integration tests for checkout, update the deployment docs."
- "Compare agent time with human time for adding dark mode to a React settings page."

In Claude Code, you can also type `/estimate` followed by the task.

## Where it works

The `agent-estimate` tool has to be installed wherever Claude runs its commands.

- **On your computer:** Claude Code in your terminal, editor or the desktop app. This is the easiest way to use it. Install the tool once, as shown below.
- **In the cloud:** Claude Code cloud sessions, chat on claude.ai, and most Cowork tasks. Claude can't use the copy on your computer there, but it can install its own if that session is allowed to download packages. If it doesn't, ask it to.

## Before you start

The plugin runs the `agent-estimate` command line tool. It needs Python 3.10 or newer.

```
pip install --upgrade agent-estimate
```

To estimate GitHub issues by number, the [GitHub CLI](https://cli.github.com) must be installed in the same place and signed in with `gh auth login`. That is easiest on your own computer. In Claude Code cloud sessions hosted by Anthropic, this may not work, and it can only reach repositories attached to the session. If it fails, describe the task instead.

## What it runs, reads, saves and sends

- **Runs:** the `agent-estimate` tool, in the same place as Claude's other commands. When you give it issue numbers, that tool runs the GitHub CLI.
- **Reads:** the tasks you describe, and any task, settings or results file you point it at. If the current folder has a file named `data.json`, it reads that too, to see whether an agent worked on something recently. The report can then show that agent's name and project. For GitHub issues, it reads their titles and descriptions.
- **Saves:** nothing by default when it estimates. It stores a finished task's real time in a database file only when you ask it to. If you turn on its optional activity log, each run adds a record to the log file you chose.
- **Sends:** nothing, except that estimating GitHub issues contacts GitHub through the GitHub CLI's sign-in. The tool sends no usage data to us or anyone else. Claude handles your request and the report like the rest of your conversation.

Estimates are predictions based on past agent work, so treat the range as a plan, not a promise.

## More

- [Full documentation](https://github.com/kiloloop/agent-estimate#readme)
- [Privacy policy](https://github.com/kiloloop/agent-estimate/blob/main/PRIVACY.md)
- [Report a problem](https://github.com/kiloloop/agent-estimate/issues)
