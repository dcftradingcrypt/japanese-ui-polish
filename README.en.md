# Japanese UI Polish

An evidence-led Japanese UI polishing skill for **Codex and Claude Code**. It helps an agent improve copy, typography, hierarchy, responsive layout, and interaction states while retaining product facts and working UI behavior.

[日本語](README.md) · [Skill](skills/japanese-ui-polish/SKILL.md) · [Checks](https://github.com/dcftradingcrypt/japanese-ui-polish/actions/workflows/checks.yml)

## Easiest: ask your coding agent

Open the project you want to improve in T3 or your coding agent, then paste:

```text
Follow this guide to install Japanese UI Polish in the project currently open, then inspect, improve, and verify its UI:
https://github.com/dcftradingcrypt/japanese-ui-polish/blob/main/AI_START.md
Preserve the brand, prices, claims, and functionality. Check desktop and mobile.
```

The [agent guide](AI_START.md) covers fetching the files, choosing the installation target, and explicitly reading the installed skill so work can continue in the same conversation. The agent needs file-editing and command-execution access. Installation defaults to the current project; ask for a user-wide installation if that is what you want. You can also request installation only or diagnosis only.

Once installed, ask the agent to use Japanese UI Polish on the current page. Add a page path or development URL when the target is ambiguous.

## Manual installation

Python 3.10+ is required. No package installation is needed for normal use.

```sh
git clone https://github.com/dcftradingcrypt/japanese-ui-polish.git
cd japanese-ui-polish
python3 install.py codex
```

Use `claude` or `both` instead of `codex` as appropriate. On Windows, use `py install.py codex`.

The default is user-wide installation. To scope it to one existing project:

```sh
python3 install.py both --project /path/to/project
```

`--dry-run` prints the intended locations without writes. Updates preserve the entire previous skill outside the skill-discovery folder. Identical installations are left untouched. The installer performs no downloads and edits no agent configuration.

## Use

Send the following to your coding agent, not to a shell:

```text
$japanese-ui-polish Polish this Japanese UI. Preserve its brand, prices, claims, links, and functionality. Check desktop and mobile and show what changed.
```

In Claude Code, use `/japanese-ui-polish` instead. Ask for a diagnosis only if you want suggestions without edits.

## What changes

- **Rendered evidence:** reads layout and computed styles rather than counting patterns in HTML source. External CSS and compiled Tailwind are handled as rendered output.
- **Contextual design:** no blanket ban on purple, gradients, rounded cards, bold type, or any other visual convention.
- **Content preservation:** unsupported claims are retained for review instead of silently deleted; image generation is opt-in to the authorized task.
- **Before/after checks:** flags missing protected strings, changed link targets, visible form structure, and monetary/percentage text.
- **Explicit coverage:** reports loading state, truncation, and excluded areas instead of treating missing evidence as a pass.

The skill guides the coding agent through inspection and changes. The scripts alone only inspect and compare; they never edit the target page or source files.

## Tools

- `skills/japanese-ui-polish/scripts/inspect-page.js`: a read-only browser-console script. Returns findings and a snapshot. It makes no requests and reads no cookies, storage, or form/editor values.
- `skills/japanese-ui-polish/scripts/compare-snapshots.py`: standard-library-only JSON comparison.

```sh
python3 skills/japanese-ui-polish/scripts/compare-snapshots.py before.json after.json --protect protected.json
```

`protected.json` is an array of exact visible strings to retain. Prices, quantities, conditions and other important wording should be protected together when they belong together.

These are review aids, not an AI detector, aesthetic score, accessibility certification, or proof that event handlers work. Contrast, overlays, frames, shadow DOM, keyboard use and functional interactions need separate inspection. The snapshots include visible page text and link destinations; keep private project data out of public examples.

## Tests

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m playwright install --with-deps chromium
python3 -m unittest discover -s tests -v
node tests/inspect-page-logic.cjs
```

Browser tests use only synthetic local pages. They check style equivalence, line-height units, intentional wrapping, label and overflow findings, input-value exclusion, unchanged DOM and input values, no requests during inspection, and content/form regressions. Missing browsers fail the suite instead of silently passing it.

## License and attribution

Original code: [MIT](LICENSE). Skill instructions and documentation: [CC BY 4.0](LICENSE-DOCS). See [credits](skills/japanese-ui-polish/references/credits.md) for the supplied `ai-ppoi-keshi` skill and its `unslop` inspiration. Their original scripts are not included.
