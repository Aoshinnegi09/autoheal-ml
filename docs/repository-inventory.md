# Release inventory and checklist

[Candidate file list](release-manifest.txt) is a proposed working-tree snapshot. T indicates unchanged tracked, M modified tracked and U untracked. Include all required code, tests, lockfiles, build/configuration, CI, documentation and evidence after review. The manifest cannot make files appear in a clone. This snapshot records the pre-staging state. Use git status for current state.

- Include the full Alembic chain. The tracked p2_initial is followed by untracked p3_ingestion, p4_lineage, p4_supervision and p6_backend. Preserve revision order and definitions.
- Review entries marked host for personal paths. The operator pin intentionally blocks use on a different workstation. Review visual entries for private material and the redaction fixture for dummy-only content. The heuristic scan checks nonignored candidate text for selected key/token patterns and flags binary, missing, symlink and oversized files. It does not cover history, ignored contents, every secret format or pixels.
- Keep credentials, XML, private keys, clipboard files, logs, database backups, private datasets and machine-specific IDE state ignored. Recreate .venv, frontend/.tools, node_modules, dist, coverage, caches, runs and model binaries. Preserve versioned small research manifests, plans, results and deliberate demonstration images.
- Before publication, confirm the owner-approved MIT notice, review third-party rights and image privacy, reconcile machine paths, review lock provenance and include required untracked files. Run the release scan and diff checks. Rebuild in a private clean environment and compare evidence. Require successful hosted jobs, isolated browser evidence and separate Step 66B acceptance before claiming live persistence.
- Release preparation should package the approved snapshot, validate a fresh checkout, capture immutable checksums and document reviewer decisions. No publication or production promotion follows automatically.

## Step 67 snapshot

35 tracked files including 13 modifications across the existing workspace, 203 untracked candidates including 63 under src, and 25 ignored entries using Git directory collapsing. Of 238 candidate paths, 14 screenshots, five machine-path references and one digest-pinned logging fixture require manual review. No candidate over 1 MiB or unexpected binary was flagged. Rerun `python3 tools/release_review.py` before packaging. Never bulk-stage the output.

## Final working-tree reconciliation

The former 238-path inventory was protected before editing. The final candidate list contains 257 paths. T, M and U record Git state at review time. The following mapping classifies every candidate and excluded category.

| Manifest label or category | Decision | Evidence |
|---|---|---|
| include | INCLUDE | Versioned source, workflow, documentation, dependency locks, tests and synthetic evidence |
| visual | INCLUDE after visual review | 14 synthetic captures. The gallery labels the incomplete loading view. |
| review-redaction-fixture | INCLUDE after manual review | tests/unit/test_logging.py matches the exact reviewed digest across both historical commits. |
| Secrets, private credentials, databases, external data, backups and private notes | PRIVATE | Outside the candidate file list |
| Cache, node_modules, venv, dist, model binaries, logs and temporary output | REGENERATE | Excluded from publication |
| Machine-specific local overrides and IDE state | EXCLUDE | Repository ignores |
| External benchmark dataset | OPTIONAL | Deferred. Only the adapter and documentation are included. |

Four public instructions now refer to the project root. The operator compares the resolved path against its original pinned digest. No new operator path was authorized. Neither screenshot review nor selected secret patterns prove absence of hidden information. Recheck the actual staged diff before publication. Git directory collapsing counts ignored groups rather than every file in dependency trees.

No remote is configured. After explicit authorization only, stage the reviewed allowlist, verify staged whitespace, names, sizes and identity, then request a separate commit decision. Use a new private empty repository first only after repository creation and upload are approved. Validate the hosted jobs and a clean clone before considering public visibility. Keep existing legitimate commits. Never force push.

## Rights and attribution review

The npm lock metadata includes MIT, ISC, Apache, BSD, MPL, Blue Oak and mixed expressions. Python metadata includes two LGPL declarations and 14 entries without a structured License-Expression. Legacy metadata and bundled notices still need review before distributing the corresponding third-party code. No dependencies, native wheels, node_modules or generated JavaScript bundles belong in the proposed source release. Preserve upstream notices when packaging dependencies separately. The project license applies only to material the owner has authority to license. External PaySim data is excluded.
