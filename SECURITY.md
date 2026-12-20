# Security policy

Report vulnerabilities privately through [GitHub Security Advisories](https://github.com/code-by-alef/inventory-api/security/advisories/new). Include the version or commit, environment, affected endpoint, and reproduction steps using fictional records.

The API is designed for local use. The Windows launcher binds to `127.0.0.1`. The regular mode stores product data and movement history in a local SQLite file. The demo uses a temporary database. Keep the regular database and its journal files out of project archives and issue reproductions.
