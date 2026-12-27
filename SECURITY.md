# Security policy

## Report a vulnerability

Use **Report a vulnerability** in the repository's **Security** tab. Please do not open a public issue.

Include the version, and a file or steps that show the problem. The latest release receives fixes.

## Scope

rbx-asset-lint parses files that may come from strangers, for example in a pull request. These are vulnerabilities:

- a file that makes the tool run code, or read or write other files;
- a small file that uses far more memory or time than its size explains;
- a name inside a file that forges report lines or CI commands.

The tool makes no network requests and never writes to the files it checks.
