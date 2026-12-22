# Terms of Service

**Reader.** A person deciding whether to use The Docket, who knows how to run a coding agent on a git repository and
does not know what the plugin's maintainer promises, or what stays their own responsibility. **Purpose.** State the
terms the plugin is offered on. **Source.** `LICENSE`, `PRIVACY.md`, and the rulings cited by number from
`docs/DECISIONS.md`.

Last updated: 2026-12-22.

**The Docket is software you run, not a service.** There is no account to open, nothing hosted for you and no fee to the
maintainer, [@AlastairZeved](https://github.com/AlastairZeved). The [MIT License](LICENSE) grants your rights to use,
copy, change and distribute it. These terms describe what using it involves and take none of those rights away; where
the two differ, the license governs.

## What stays yours

Your code, your ledger and everything the plugin writes in your project are yours. The maintainer claims no right in
them and has no access to them. The plugin collects no data; the [Privacy Policy](PRIVACY.md) says what it stores on
your machine and what reaches your model provider.

## What you are responsible for

- **Your accounts and their cost.** The judge runs as a session of your coding agent, under your account, and uses it
  as any session does (D10). Your provider's terms, limits and charges apply to it.
- **What you let it read.** Run it only on code and conversations you are allowed to send to your model provider.
- **Your review.** The judge is a model reading text. It can pass a change that breaks a ruling and block one that does
  not. A PASS is no assurance that code is correct, secure or lawful, so review the work as you would without it.

## No warranty

The plugin is provided "as is", without warranty of any kind, and the limits on liability in the [MIT License](LICENSE)
apply. The maintainer owes no support, updates or continued availability.

## Other people's services

Claude Code, your model provider and GitHub each have their own terms, which are between you and them. The Docket is
an independent project, and none of them is responsible for it.

## Ending and changes

Stop at any time by uninstalling the plugin. The files in your project stay until you delete them, and the witness
copied to `test/docket.js` goes on working without the plugin (D9). A change to these terms is a commit to this file; it
does not alter the license on a copy you already have.

For a question, open an issue on [AlastairZeved/The-Docket](https://github.com/AlastairZeved/The-Docket); issues are
public.
