> Historical engineering notes from the previous release. See the README for the current feature set.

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

Later residual Insights call-path review preserves all five proposal findings.
The exact ESLint -> flat-cache -> rimraf edge supplies `glob:false`. An instrumented
nonexistent-path probe observes zero glob matching calls and zero deletion calls:
only sentinel existence is adapted, native lstat sees ENOENT, and deletion functions
are denied. This narrows that edge of the
[glob ignore advisory](https://github.com/isaacs/node-glob/security/advisories/GHSA-c6wh-w8c3-cv3g),
without clearing other glob consumers. Vue language-core's consuming module has
three direct minimatch calls for compiler data/html attribute patterns and no
escape call; this distinguishes its observed path from the
[escape advisory](https://github.com/isaacs/minimatch/security/advisories/GHSA-c859-jr93-m5j4).
Attacker-controlled build sources/configuration remain relevant to the
[pattern amplification advisory](https://github.com/isaacs/minimatch/security/advisories/GHSA-g3hv-75wg-m249).
Typography calls the pinned selector parser on theme/config CSS selectors during
build. Upstream distinguishes trusted build inputs from untrusted synchronous
request parsing in its
[selector parser advisory](https://github.com/postcss/postcss-selector-parser/security/advisories/GHSA-rj75-hqrm-r3gf).
These are bounded source/edge observations:15source/manifest hashes are retained,
locks/packages unchanged, no adversarial load, package replacement or Node ws
clearance. The original audit inventory and remediation gates remain open.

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

Further isolated runtime review uses the exact candidate's real Desk assets and
normal login. Six synthetic markdown examples confirm native output sanitation
removes active tags/event attributes and rejects unsafe link schemes while
retaining tables; a native Quill control roundtrip and zero-page-error checks pass.
The candidate markdown converter sanitizes AFTER Showdown parsing. This mitigates
the observed output paths, not parser resource exhaustion. Quill2 native control
reads its root HTML; no `getSemanticHTML()` call was found in candidate Desk source.
The image plugin still imports a nested Quill1 and needs separate scope review.
The upstream [Showdown parser advisory](https://github.com/advisories/GHSA-rmmh-p597-ppvv)
and [Quill export advisory](https://github.com/advisories/GHSA-v3m3-f69x-jf25)
remain findings; these limited examples are not universal XSS or DoS clearance.

A concrete private compatible-range follow-up resolves Socket.IO4.8.4's declared
adapter `~2.5.2` to adapter2.5.9, whose ws range is `^8.23.0`; both that adapter and
the Engine.IO server now resolve ws8.23.1. Native local WebSocket acknowledgement,
polling-to-WebSocket upgrade and two-client room broadcast pass without overriding
any declared dependency range. Lodash/lodash-es4.18.1 also satisfy their original
parent ranges. The standalone graph audit still reports five affected dependency
nodes: the Quill/plugin chain and the Node Socket.IO client/Engine.IO/ws chain.
Engine.IO-client6.6.8 retains `~8.21.0` and resolves ws8.21.3. This is a separate
remaining pin; the server-side probe is not a clearance for that Node client.
Frappe imports the browser client through its declared browser transport mapping,
which differs from Node's ws transport. No shared package or realtime process was
changed. The separate unchanged-manifest Desk build passes70bundles, all3named native
browsers and the markdown/editor checks. Its full graph audit drops from62to55
unique advisories; the revised lock is a proposed remediation layer, not the exact
upstream tag. A further private within-range lock refresh/build/audit/browser gate
is running; unpatched and incompatible-range cases stay explicit.

The next unchanged-manifest refresh covers17 advisory-bearing packages/24 lock
entries, builds70Desk bundles and passes all3named browsers plus native editor
checks. It reduces the full graph to18unique advisories (one critical). Root
PostCSS is patched, but the direct legacy `@vue/component-compiler`4.2.4 still
requires PostCSS5/6, generic-names1, loader-utils0.2 and JSON50.5 through its old
CSS-module compiler chain; the fixed major versions do not fit those constraints.
No JS/TS/Vue source consumer of that legacy compiler was found across the copied
Frappe/ERPNext/recovery apps. A separate PRIVATE manifest proposal removes ONLY
that unused direct dependency. Its70-bundle build and audit pass, reducing the
inventory to8unique advisories (six moderate, one low, one high); all3named native
browser modules and native markdown/editor checks also pass. This changes the proposed framework manifest and requires
separate review. The exact-tag candidate and production copies remain untouched.

Remaining proposal findings are esbuild's development server, the two Quill
versions, three Showdown findings, Node-client ws and glob. Browser source maps
observe Quill in controls/web forms and Showdown in Desk. Server ws is patched;
the Node-client pin is separate. Dev-server/glob build paths and editor/markdown
input boundaries still require explicit applicability review. Removing an unused
compiler is not a blanket clearance or authorization to deploy a framework fork.

The selected site's READONLY installed-app inventory contains11 applications,
while the native candidate described above contains3. Their declared framework
ranges fit16.63.1, but a full-bench upgrade cannot be certified from those ranges
or the recovery tests alone. Eight additional app sources are copied privately;
a metadata/dependency dry-run is running against the private candidate environment
without modifying it. Full installed-app compatibility and residual-advisory scope
remain explicit gates before any framework authorization/deployment. The concrete
private framework/Node patch proposal is prepared with hashed evidence; it is not
an instruction to upgrade a live bench or activate new framework services.

The first additional-app-only dry-run proposed an unrelated PyPI distribution
named `frappe`0.0.1, because a local framework root was not explicit. That result
was rejected; nothing was installed. The corrected11-local-root solve exposes
an actual conflict: target Frappe requires SQLGlot~30.22.0, while the current
analytics app requires<30.18. Declared broad Frappe compatibility is insufficient.
The released [Insights v3.51.0](https://github.com/frappe/insights/releases/tag/v3.51.0)
manifest uses SQLGlot~30.22.0; the explicit11-local-root alternative solve passes.
Its native compatibility is unverified. The NEW private11-app editable
environment installs successfully, passes dependency checks and157 recovery unit
tests, and verifies all11 module/source origins against trusted private roots; no native
site install/hook activation or production upgrade is authorized by that waiter.

The subsequent independent audit of the actual eleven-app environment covers
240 PyPI distributions and excludes 13 local/VCS sources. It finds filelock 4.2.12
(30 advisory records), pdfkit 1.0.0 and bootstrap setuptools 80.9.0. This is a
different resolved environment from the earlier 206-distribution audit. The
reported filelock remediation is 4.3.0, outside Frappe's `~=4.2.4` requirement;
no package was forced or replaced. The reports distinguish Windows native-lock,
SQLite reader/writer, soft/strict-soft and asynchronous lock paths. Reviewed
Frappe synchronization and scheduler callers use synchronous `FileLock` on Linux,
with site/bench lock paths; that observation does not clear every transitive
consumer or deployment directory. Review those consumers and actual directory
ownership before accepting applicability or proposing a supported backport.
The raw per-advisory descriptions, excluded sources and exact resolution remain
private. No stable security clearance follows from the fresh-install gate.

A subsequent read-only review covers20 current live/private/default-cache
filesystem entries: no world-writable paths, POSIX access/default ACLs or writable
groups with other enumerated members were observed. A retained private
`WeakFileLock` probe acquires `UnixFileLock` in mode664 on the actual filesystem;
no soft fallback or model download runs. Source review confirms HuggingFace's
fallback to a separate `.soft` marker and its shared-blob lock mode666. This
narrows current directory exposure; arbitrary caller-selected `local_dir` caches,
future group/ACL changes and same-user privileged writers remain outside that
snapshot. It neither clears all30 records nor changes the framework pin.

A broader read-only literal Python inventory now reads24,541sources across the
private environment and eleven app roots. All62matching sources parse and retain
exact hashes. Thirteen external filelock-named import files separate into eleven
actual package consumers (seven non-test/four test) and two independent Whoosh
lock modules. Direct imports contain synchronous FileLock/SoftFileLock and their
base/timeout symbols; no literal external async or reader/writer import appears.
Reviewed Frappe synchronization wrappers cover monitor, Flow, OAuth token cache,
search, install/migrate/setup and the two Insights locking callers. Pip's cache
accepts a caller-supplied lock class, which requires separate caller review.
All302Insights Python sources outside node_modules match the refreshed overlay;
the initial overbroad comparison's changed flatted Python example is retained as
a harness failure, rather than evidence of a native Python change.

This inventory cannot resolve dynamic imports, indirect aliases, external plugins,
actual process/cache paths or fallback filesystems. HuggingFace's soft fallback
remains a relevant boundary. Upstream separately describes
[async release after executor submission failure](https://github.com/tox-dev/filelock/security/advisories/GHSA-8gxc-gmm5-cjc4)
and [soft-lock liveness with a foreign procfs mount](https://github.com/tox-dev/filelock/security/advisories/GHSA-h4mc-mqxc-5vrm).
No namespace manipulation, failure injection, model download or lock acquisition
runs in this static scan. All30reported findings remain and the native pin stays
unchanged; absence of a literal caller is not a vulnerability clearance.

For the residual JavaScript findings, Frappe's reviewed asset builder calls
`esbuild.build()` and uses `fast-glob`; the separately reported npm `glob` is a
different dependency. The [esbuild advisory](https://github.com/advisories/GHSA-67mh-4wv8-2f99)
concerns its HTTP development server, and the
[glob advisory](https://github.com/advisories/GHSA-c6wh-w8c3-cv3g) concerns absolute
ignore rules under roots containing braces. These are narrowed source-path
observations; transitive consumers and other installed apps remain in scope.
Frappe's native markdown converter enables tables and sanitizes generated HTML.
The [metadata-title finding](https://github.com/advisories/GHSA-cr32-g25g-vxjj)
requires complete-document output, while the
[table-header finding](https://github.com/advisories/GHSA-22g5-r2x5-97cx) affects
table parsing. Post-parse sanitation is not a mitigation for parser exhaustion.
Neither the two Quill versions nor Showdown receives a blanket clearance from
the existing six synthetic browser examples.

Full-stack native compatibility exposed another runtime boundary: with the
installed DuckDB1.4.5/Python3.14 combination, `import duckdb; gc.collect();
gc.freeze()` reproducibly reaches a fatal interpreter-shutdown error. No site is
needed. Importing DuckDB/Frappe followed by a benign child with `preexec_fn`
reproduces it on both reference and candidate Frappe. Import-only and a child
without `preexec_fn` exit normally in the recorded probes. Native
[Frappe GC optimization](https://github.com/frappe/frappe/blob/e8d41dd0061a32ee781caefe5d0b0d2bb7c15362/frappe/_optimizations.py)
registers the freeze before a fork; Python documents that
[freeze retains tracked objects in a permanent generation](https://docs.python.org/3.14/library/gc.html#gc.freeze).
This is observed compatibility evidence, not a claimed upstream diagnosis or
security advisory. Stopping Redis's owned invalidator thread does not fix it.

The supported backup succeeds with exit0 in a clean separate process which never
imports DuckDB, and its artifacts are fully verified. Benign fork probes with
Frappe's documented `FRAPPE_TUNE_GC=0` environment option also exit0 on both
framework versions. Those private experiments neither authorize changing a live
worker environment nor certify every analytics/worker shutdown path. No core,
DuckDB package or production environment setting was modified. Keep this runtime
gate alongside the package audit and the full-stack upgrade preservation gates.

Further private runtime checks pass with that environment option on both
framework versions: three independent RQ horses execute a real DuckDB query
through native Frappe job transactions, with unchanged raw Singles and Error Logs
and clean owner exits. The candidate's native FrappeWorker also passes with its
scheduler thread holding the private bench lock and an explicit paused-site
scheduler tick. A subsequent private preloaded Gunicorn check passes four workers
running native WSGI ping plus a wrapper's real DuckDB query, request-count recycling,
master HUP reload and graceful shutdown with exit0 and no frozen GC objects. All54
financial/recovery/settings/identity/Auth/roles/Error Log/config hash groups remain
exact. The network guard denied four urllib3 IPv6 loopback availability probes;
original verifier failures remain retained. This narrows the fork/shutdown boundary
with the native environment option; it does not certify full Insights workloads,
authorize a live environment change or fix the default-GC fatal reproduction. The populated
eleven-app native migration exits0, but independent preservation detects native
metadata/role-row regeneration, factory user-timezone cleanup and native settings
changes, including snapshot-report frequency. That preservation gate has NOT
passed; no repeat migration or production upgrade follows from a native exit0.

The supported Insights release has its own frontend graph. A private frozen-lock
installation succeeds with lifecycle scripts disabled and unchanged manifests/
lock. Its audit reports72 registry records, deduplicated by advisory URL into57
findings:1critical,33high,18moderate,5low. Multiple package-major records explain
the difference; dependency-path counts are a third measure. These findings are
additional scope beyond the framework proposal's8 residual advisories, with
browser/editor/parser, realtime and build-tool consumers still to review.
No automatic remediation or production package change occurred. Native frontend
patches apply privately; the framework's Reka UI patch reports2.10.1->2.10.4
version mismatch despite successful application, requiring runtime verification.
The native SPA and both Desk island builds pass;276 generated regular files,
entry/template bytes and four island registrations verify privately. Build
success does not clear that warning or the advisory gate. The eleven-app
recovery suite now passes27 native/race/RQ modules plus8 restricted HTTP modules;
combined browser and the separate failed upgrade-preservation gates remain.

The combined eleven-app Desk build subsequently passes 80 manifest entries while
preserving the new Insights islands. Only HRMS's small root html2canvas graph is
installed additionally, frozen with lifecycle scripts OFF; PWA/roster and POS
frontend builds are not executed. Two populated same-version migrations preserve
53 financial/recovery/settings/actor/auth groups and config, with only four
source-reviewed core Single modification timestamps changing. These checks do
not replace the failed old-to-new raw-settings gate or the residual dependency
reviews. All five combined recovery browser gates now pass; actual Insights island runtime remains separate.
The native Insights Workbooks SPA additionally boots on desktop/mobile without
unexpected page/HTTP errors or workbook/settings writes. This limited read-only
probe does not clear the shadow-DOM patch warning or wider Insights workflows.

A read-only scope inventory reads and hashes all124 generated Insights SPA source
maps. Four advisory-bearing modules occur in those maps: `@tiptap/core`,
`dompurify`, `prosemirror-view` and `socket.io-parser`, covering12 of57 advisory
URLs. The private report preserves each registry record's version/range and
dependency paths alongside the deduplicated GHSA entry. Package inclusion does
not prove vulnerable-function reachability; absence does not clear build tools,
Node services or unscanned island code. Native Dashboard text calls DOMPurify
with its default options; UI error messages do likewise and toasts specify
allowed tags. These call-site observations do not clear every sanitizer mode or
the separate editor/paste/parser findings. A separate private compatible-range
lock refresh is running with the unchanged native manifest and scripts disabled;
its audit, build and runtime results remain pending.

The native Insights shadow-root runtime now passes three independent browser
contexts through chart expansion, a segment's rows dialog, the nested filter
popover and its combobox. Exact fixture totals, exclusion to zero rows and
restoration to one row pass with zero unexpected page/HTTP errors. Earlier
selector/render-timing failures are retained. This verifies that exercised
boundary after applying the Reka patch with its recorded version warning; it
does not make that patch universally compatible or resolve package advisories.

The isolated compatible-range proposal subsequently installs with an unchanged
frontend manifest and exact pinned Git dependency. The audit falls from57 to5
unique advisories (6registry records;4moderate/1high);52 original URLs are no
longer reported. The freshly selected Reka2.12.0 fails a non-mutating native-patch
preflight. Retaining the previously tested native2.10.4 lock resolution within
`^2.9.9` passes reinstallation and re-audit with the same5 findings. Both reviewed
native patches then apply; the existing2.10.1->2.10.4 version warning is retained.
Native manifests/lock/graphs remain untouched. Proposal build/runtime checks are
separate gates, and no production change follows from this audit reduction.

| Residual proposal path | Declared constraint | Reported remediation | Review boundary |
|---|---|---|---|
| vue-tsc → language-core → minimatch | `^9.0.3` |11.0.8 covers both remaining findings | Typechecking patterns; fixed major exceeds parent range. |
| ESLint → flat-cache → rimraf → glob | `^7.1.3` |14.0.6 | File-cache cleanup; separate from Frappe fast-glob. |
| frappe-ui → Tailwind typography → postcss-selector-parser | Exact6.0.10 |6.1.5 | Build-time typography selector processing; fixed patch exceeds exact pin. |
| Socket.IO client → Engine.IO client → ws | `~8.21.0` |8.23.0 | Node WebSocket transport; Engine.IO maps browser imports to separate transports. |

A later official-metadata follow-up distinguishes published artifacts from a
moving development branch. The published
[Engine.IO client6.6.8 release](https://github.com/socketio/socket.io/releases/tag/engine.io-client%406.6.8)
and registry artifact still require ws~8.21.0. Its
[development manifest](https://github.com/socketio/socket.io/blob/main/packages/engine.io-client/package.json)
now requests^8.23.0 while still displaying6.6.8; that does not establish a
published compatible replacement. Official registry/tag responses are retained
with exact hashes. Static native/refreshed-framework resolution shows server
Engine.IO6.6.13 already using ws8.23.1, while both framework client6.6.7 and
Insights client6.6.8 resolve ws8.21.3. The server's fixed dependency does not clear
the client edge. No package installs, lock changes or finding reductions occur.
The latest Frappe release check still identifies16.63.1 with filelock~=4.2.4.

All five findings remain explicit. These parent-manifest checks explain why a
compatible-range refresh stops here; they do not authorize forced replacements
or clear other build inputs, Node clients or runtime configurations. The private
browser guard blocks WebSockets, so it cannot certify live realtime behavior.

The refreshed Insights proposal then passes its own SPA/two-island build. All202
regular output files and the four island registrations verify, including exact
HTML/template bytes. Three independent native populated query/chart/dashboard/nested-filter/
mobile/unmount browser contexts pass with zero unexpected page/HTTP errors, using
the proposal's modules and a private client manifest adapter for its island URLs.
This adapter does not validate a deployed boot manifest. Editor/sanitizer
workflows, all persisted placements, live realtime and combined framework Node
proposal compatibility remain separate; the original frozen native runtime
evidence must not be relabelled as refreshed-graph evidence.

A further native editor flow passes authoring, saving and reloading rich text,
including its rendered bold mark, then repeats the nested island path. Its one
synthetic text block is retained; this is a display-path compatibility check, not
universal sanitizer clearance. The combined eleven-app legacy Desk build using
both private Node proposals passes 80 manifest entries from separate source/output
copies. The subsequent strict combined SPA/island/nested-filter/mobile gate,
all five recovery browser gates and retained-editor open/change/cancel/reload
checks PASS. An initial 11 stale-asset404 failure came from native HTTP Link
preloads left outside the private HTML/JSON adapter. Mapping only those private
response URLs to the exact combined manifest passes without ignoring failures.
Native boot/cache/manifest files stay unchanged; deployed boot configuration is
still a separate gate. Only disposable
registry-cache directories born during this task were reclaimed to retain disk
reserve; prior caches, installed graphs, lockfiles, outputs and logs remain.

Live realtime is now exercised separately with the combined Desk graph and the
refreshed Insights SPA's own native socket. Two Desk clients and one SPA client
pass actual authentication, ping/pong, polling-to-WebSocket upgrade and exact
native Redis user-room payload delivery; Desk reconnect and invalid namespace
rejection also pass. The native Python server runs on a private Unix socket,
using supported configuration/embedding/stop APIs and an owned loopback proxy.
It exits 0; 45 financial/recovery/raw-Single/config groups stay exact. Private
client port adaptation does not change site settings. This browser/Python-server
boundary does not clear Node ws pins, every authorization case or a production
realtime configuration. Earlier WebSocket-blocked browser evidence stays separate.

The separate bounded native SQL/Ibis workload also passes 10,000 generated rows,
a 10-row lookup, derived join/count/sum, three executions, exact second-page IDs
and native permission-checked CSV/XLSX downloads parsed independently. All 45
financial/recovery/raw-Single/config groups remain exact. This does not exercise
full DuckDB/ETL workloads or clear arbitrary-volume and placement gates. Native
permissions remain enabled; scripts and production configuration are unchanged.

A separate private rehearsal now validates an owner-preservation procedure through
actual old-to-new and same-version repeat migrations:60 original tables,45
retained native field orders, frequency/factory timezones/defaults, grants, Auth
and config pass with exact native transformations/audits recorded. It uses 45
additive native field_order Property Setters, without rewriting custom-field idx
or replacing old setters. Original strict failures remain. Six standard native
User/Web Form field retirements are declared, including the removed list-sidebar
preference UI with its old stored User value intact. The original populated
upgrade remains separate evidence; this procedure does not grant production scope.

Native private CSV imports now exercise the real file-backed DuckDB engine with
10000 rows and a 10-label join, exact groups, three executions and independently
parsed CSV/XLSX exports. All 45 preservation groups remain exact. Scripts and
telemetry remain OFF. This is additional bounded workload evidence, not full
preloaded-worker/ETL-format/placement or advisory clearance.

The retained native file-backed query subsequently passes real authenticated
Frappe RPC under preloaded Gunicorn, max-request recycling, HUP and graceful
shutdown across four analytic worker generations. Three independent native
FrappeWorker horses also execute it, including the private native scheduler lock
and paused-site tick. Both owners exit0 with all 54 financial/recovery/identity/
Auth/role/setting/Error Log/config groups exact. These use the supported private
FRAPPE_TUNE_GC=0 option and retain the default fatal-shutdown evidence. They expand
the earlier SELECT42 boundary to actual native analytics; other formats, arbitrary
workloads, remaining advisories and production runtime settings stay in scope.

Additional native compatibility evidence now covers signed version-pinned Excel
extension acquisition/load with native signature/version checks enabled, private
site-only installation, exact XLSX preview/import and restricted/Guest refusals.
A saved mixed XLSX/JSON union/filter/mutate/reference/grouping pipeline, pagination
and parsed native exports also pass with45preservation groups exact. These do not
clear unrelated dependency findings. Native Workspace assembly passes37admin/
34auditor pages with57groups exact; broader rendering reaches37desktop/six mobile
pages but retains a Bank Balance417 caused by missing synthetic bank configuration.
A separate native no-cache chart-name Document-shape defect has a private bounded
patch proposal; native/shared source remains exact and other consumers/data paths
are not cleared. Native bounded snapshot Arrow copy/readback/repeat passes rollback
preservation, and committed native submit/copy/follow-up passes dedicated RQ with
50groups/original sync rows exact and no settings mutation or general-queue drain.
Enabled first-upgrade and unattended periodic selection remain separate gates.

The expanded private decorator proposal additionally preserves filters/date inputs
that the native no-cache branch discards. All seven installed consumers pass four
input shapes with exact native results;14authenticated HTTP results and7Guest
refusals also pass with native whitelist/type validation. All62preservation groups
and native source hashes stay exact. It remains a separate private proposal,
verified on current synthetic/mostly-empty rows; populated edge cases, other roles
and normal-cache regression are not cleared. It does not remediate package
advisories or authorize a framework fork/deployment.

Normal-cache and role review subsequently compares42native/proposal outcomes
across seven consumers, three actors and miss/refresh paths. A uniquely seeded
private cache key characterizes an inherited risk: chart-name-only cached data
returns before the native body checks permissions or filter/date scope. This
does not establish a native cache writer or production exploit. The next private
v4 proposal recomputes through the native consumer and forwards preview data on
the normal path. It passes the28no-cache input checks,42normal-path comparisons,
36populated task-count previews and14authenticated HTTP/seven Guest checks.
Seeded cache hits now produce exact native body results or permission refusals;
65preservation groups remain exact. Native read_only suppresses last-synced queue
writes during normal-path probes. Framework/shared sources stay unchanged.
This repairs the exercised inherited branch in a proposal; it is not package
remediation, all-consumer authorization proof or production adoption approval.

Source review also identifies a separate native Lending securities chart issue:
the consumer resets its filters to an empty mapping before reading company and
uses raw assignment/release aggregate queries. Empty-data native parity is not
proof of company isolation or authorized populated access for that consumer.
Its scope/permission behavior requires separate review before adoption. Actual
unchanged SQL traces confirm two aggregates lack a company predicate for an
explicit absent-company filter, both as Administrator and as a role without
assignment read. All61preservation groups stay exact. Current rows are empty;
this confirms the query boundary, not populated-data disclosure or security PASS.

Populated HTTP18 subsequently passes two filters/three native paths for named
Administrator/auditor and cookie-isolated Guest. A uniquely seeded stale payload
is never returned. Native whitelist/type validation remains active; native
read_only suppresses last-synced queue writes. All55strict preservation groups
stay exact, with every User column preserved except the two authenticated actors'
source-reviewed last_login/last_ip/last_active metadata. The native session layer
commits those fields during login; this is not a no-HTTP-commit claim. Initial
preview-UUID/hash and strict login-metadata assertion failures remain retained.

The native report-driven snapshot workload additionally passes six existing
report references selecting two synthetic ledger sources,54rows with every
consumed value exact. Full rollback restores58groups and discards11after-commit
callbacks without queue execution; new private files remain retained. This is
bounded selection/copy evidence, not unattended periodic or enabled-upgrade proof.
