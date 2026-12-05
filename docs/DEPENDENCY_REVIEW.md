# Phase 10 dependency review

Final release remains pending. The reference bench is managed by Frappe; the app
does not install replacement framework packages. A clean `pip check` establishes
requirement consistency, not security. Findings below are from the 2026-12-05
private PyPI advisory audit and source call-graph review. Raw reports remain
private. No exploit payloads or production credentials are needed for this review.

The scan returned 84 records across ten installed distributions, with duplicate
pdfkit and setuptools IDs. Framework/local distributions were not audited through
PyPI. That omission is not a vulnerability clearance.

| Distribution | Reference version | Candidate | Applicability and release action |
|---|---|---|---|
| Pillow | 12.3.0 | 13.0.0 | Native image upload, EXIF stripping, thumbnailing and optimization load caller-provided images. Parser/memory-safety findings cannot be dismissed because recovery exports escape HTML. Candidate conflicts with the installed Frappe pin. |
| pypdf | 6.19.0 | 6.21.4 | Frappe reads/merges generated PDFs and also parses supplied PDFs through native print/file helpers. Generated recovery exports passing does not clear native parser denial-of-service findings. Candidate conflicts with Frappe's exact pin. |
| filelock | 3.20.4 | 4.2.1 | Frappe uses Unix FileLock for scheduler/install/search synchronization. Windows-only and newer SQLite ReadWriteLock findings do not establish a reachable Linux path, but the Unix truncation/hard-link finding requires lock-directory ownership review. Candidate conflicts with Frappe's pin. |
| GitPython | 3.1.62 | 3.2.1 | App recovery requests do not consume untrusted Git repositories/refspecs. Maintenance/installation and repository parsing remain trusted operator boundaries. Candidate conflicts with Frappe's pin. |
| oauthlib | 4.0.0 | 4.0.1 | Native Frappe OAuth/OpenID uses this library. The device-code issue requires the affected grant/client configuration; do not infer that no recovery OAuth endpoint means the entire framework is unaffected. Patch fits the declared Frappe range; native authentication compatibility still needs verification. |
| opentelemetry-api | 1.45.1 | 1.45.2 | Trace extraction from untrusted carriers is the affected boundary. Deployment instrumentation and all matching SDK/exporter constraints require review. Candidate trace-context smoke passes. |
| pyasn1 | 0.6.4 | 0.6.5 | BER/CER/DER decoding can occur through authentication/integration dependencies. No app-supplied ASN.1 parser was found; native integrations remain part of the bench review. Candidate DER smoke passes. |
| soupsieve | 3.0.4 | 4.0.0 | BeautifulSoup selectors over nested untrusted HTML are the affected boundary. Native print/HTML consumers remain relevant even when app statement strings are escaped. Candidate works with installed BeautifulSoup in the synthetic selector smoke. |
| setuptools | 80.9.0 | 84.1.0 | Reported macOS source-distribution normalization and Windows legacy wheel-installation paths differ from this Linux runtime. Build/install environments still need their own review; runtime deployment is not a build-tool clearance. |
| pdfkit | 1.0.0 | No fixed version in audit | Recovery PDF HTML is escaped, uses fixed options and disables JavaScript/local-file access. Frappe suppresses caller meta-option injection. Those mitigations are verified for the app export path; native custom HTML/print templates remain a separate trust boundary. |

Primary upstream examples: [Pillow bundled decoder advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-78g4-xqwv-q3g8),
[pypdf incomplete-file loop advisory](https://github.com/py-pdf/pypdf/security/advisories/GHSA-5849-834g-hvw5),
[Unix FileLock path advisory](https://github.com/tox-dev/filelock/security/advisories/GHSA-69hj-f68j-2879).
The installed framework manifest, rather than a moving upstream branch, determines
the four concrete pin conflicts above.

An independent private Python 3.14 environment installed the nine candidates.
Its own dependency check passes and all 13 installed candidate distributions have
zero findings in the recorded audit. Eight site-free checks pass: synthetic
PNG/JPEG/TIFF roundtrips, PDF read/write/append and Frappe PDF imports, file-lock
contention/timeout, local Git initialization, native OpenID Server construction,
valid trace-context extraction, DER roundtrip and BeautifulSoup selectors.
This environment does not replace the bench environment. These limited API
checks do not certify a framework upgrade or resolve the pdfkit finding.

The reviewable remediation is a supported Frappe dependency release/backport
covering the four pin conflicts, plus review of pin-compatible patches and PDF
trust boundaries. Test that candidate against private fresh/upgrade namespaces,
native upload/print/authentication, scheduler/RQ and the complete app gate before
any selected production upgrade. An unsupported in-place `pip install --upgrade`
would violate the reference framework requirements and is not a release step.
Do not issue a stable release or claim the installed bench vulnerability-free
from the candidate audit. Remaining app review and isolated QA can continue.

Upstream follow-up found the released
[Frappe v16.63.1 manifest](https://github.com/frappe/frappe/blob/042b58972f7c9292cbf629e4fbac336d29391195/pyproject.toml),
with filelock `~=4.2.4`, GitPython `~=3.2.1`, Pillow `~=13.0.0` and pypdf
`==6.21.4`. This exact tag is privately checked out for review. It also changes
other framework dependencies and code; the nine-package smoke environment is
not equivalent to that supported release. A clean private requirements solve,
native/app compatibility gates are still pending. The pinned resolution audits
206 PyPI distributions with only the duplicate pdfkit record remaining; framework
and two pinned VCS sources are explicitly excluded. The complete private framework
environment and copied ERPNext/app install successfully, dependency checks pass,
and157 site-free app tests pass on that runtime. Private fresh installation and
legitimate owner setup,27 native/race/RQ modules,8 HTTP modules and3 named browser
modules pass. Native authenticated private image upload/EXIF/optimization, generated
PDF parsing and four same-version preservation migrations also pass. A subsequent
controlled mobile-delay test reproduced an app chart lifecycle defect; after native
chart disposal was added, that same strict browser check passes. These results alone do
not prove an old-to-new framework upgrade. A separate synthetic namespace now
passes the actual16.53.0->16.63.1 migration and one repeat, with original contents
across47 financial/recovery/native scope tables, raw owner settings and User role
rows unchanged. A supported pre-upgrade backup is fully verified. The native
Flow migration adds one generated site-config secret; every original config value
remains exact and the new config is stable on repeat. The initial strict-byte
assertion failure and exact native provisioning provenance remain private.
The installed reference framework remains unchanged. A production framework
upgrade requires its own reviewed authorization and release procedure.

The candidate's frozen-lock JavaScript dependency audit is a separate gate from
its Python audit. The 2026-12-05 scan reports118 dependency-path findings, representing
62unique advisories:2critical,34high,24moderate and2low. These are candidate lockfile
findings, not a claim that the installed production runtime has that exact set.
The app introduces no Node package dependency. Ignoring package lifecycle scripts
during isolated installation does not eliminate vulnerabilities in bundled code.

The two critical paths are `launch-editor > shell-quote` and the Vue component
compiler's `generic-names > loader-utils`. Source inspection finds the editor
listener only in Frappe's build watch mode and its installed caller uses `parse()`;
the upstream shell-quote finding concerns attacker-controlled operator objects
passed to `quote()`. The installed generic-names caller uses `interpolateName()`;
the loader-utils finding concerns `parseQuery()`. These are narrowed call-path
observations, not blanket package clearances. Primary advisories:
[shell-quote operator quoting](https://github.com/advisories/GHSA-w7jw-789q-3m8p),
[loader-utils query parsing](https://github.com/advisories/GHSA-76p3-8jx3-jpfq).
Runtime browser/editor/realtime dependencies including Quill, Showdown, Lodash
and ws still require actual installed-version, call-path and supported-remediation
review. A newer framework Python environment alone cannot close the entire
framework dependency gate. Raw findings and the deduplicated inventory remain
private; no exploit payload or automatic shared-package update was performed.

Inspection of85generated candidate source maps observes advisory-bearing
`quill`, `lodash-es`, `showdown` and `source-map-js` code in generated bundles.
Absence from those maps is not an applicability clearance for Node services.
Read-only installed-resolution checks show reference Engine.IO6.5.4 and its
Node client6.5.3 resolve ws8.11.0; the candidate resolves Engine.IO6.6.13 to
ws8.23.1, its Node client to8.21.3, and its adapter still to8.11.0. The adapter's
observed path only calls `Sender.frame()` with an unmasked Buffer, while the
Engine.IO server owns live WebSocket receivers. Treat these paths separately.
The upstream [automatic-pong advisory](https://github.com/websockets/ws/security/advisories/GHSA-37g9-w4hg-h9qr)
requires8.23.0 in that release family; the separate
[close-reason disclosure](https://github.com/websockets/ws/security/advisories/GHSA-58qx-3vcg-4xpx)
concerns a TypedArray passed to `close()`. No attack or production load test ran.

A standalone private ws8.23.0 audit has zero findings, but the adapter declares
`~8.11.0`: an attempted declared-range API probe correctly stopped at that pin
conflict before opening a socket. It did not pass compatibility. Do not force a
replacement package into that transitive pin or infer the reference realtime
service is cleared by the candidate's different Engine.IO resolution. Supported
framework/dependency remediation and complete native candidate verification remain
required; no shared Node package, realtime process or production framework changed.
