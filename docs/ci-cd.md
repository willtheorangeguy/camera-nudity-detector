# CI/CD

The repository uses three workflows. Only the documentation deployment
writes to GitHub Pages. No workflow installs services on camera hosts.

| Workflow | Trigger | Checks or output |
| --- | --- | --- |
| CI | Push to main, pull request or manual run | Ubuntu, Python 3.11 and 3.12, ShellCheck, pinned model smoke test and unit tests |
| Docs Lint | Documentation pull request or manual run | Shared Markdown rules, strict build and link checks |
| Docs | Push to main or master affecting documentation, workflow files, overrides or license, or manual run | Shared Material build and Pages deployment |

## Preview

Clone the [shared MkDocs repository](https://github.com/willtheorangeguy/mkdocs)
next to this checkout. Run the helper from the project root. It stages the
shared theme assets and configuration for a strict build.

```powershell
../mkdocs/scripts/docs-serve.ps1 -Build
```

Open the generated site over HTTP with `python -m http.server 8000 --directory site`.
For deployment failures, inspect the build and deployment jobs separately in
[Actions](https://github.com/willtheorangeguy/camera-nudity-detector/actions).
Keep the Pages source set to GitHub Actions.
