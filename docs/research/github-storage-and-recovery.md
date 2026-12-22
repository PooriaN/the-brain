# GitHub storage, active replicas, and recovery

Checked: 2026-09-29. Research and conditional recommendation. No repositories, cloud accounts, deployments, or backup settings were changed or inspected.

## Direct answer

Yes. A private GitHub repository can be the active, versioned authority for a lean Brain containing canonical JSON records and Markdown articles. Alternatively, it can hold a versioned replica of an authority elsewhere. These are different designs: designate one accepted head or service as authoritative and define how changes reach it.

GitHub can reduce the need for a database and object-storage deployment at the beginning. It does not, by itself, supply the continuously available custom MCP endpoint, job orchestration, semantic search service, or authenticated interactive review application. Those need an actual runtime, which can be local or hosted by a suitable service. It need not be Azure or GCP specifically.

If Azure or GCP is selected later, backups can remain within that provider. A second cloud vendor is not inherently required. Whether that is sufficient depends on the failures we intend to recover from and the separation of credentials, deletion authority, regions, and retained recovery copies.

## A credible Git-backed v1

Proposed layout: canonical source manifests, evidence references, claims, arguments, accepted decisions, review records, and model/task configuration in structured files; readable articles in Markdown; small originals where appropriate. Stable IDs connect them. Generated indexes are disposable projections of an accepted commit, not competing authorities.

A single writer can collect a proposed change, validate the complete resulting state, then commit all related files together. Record the parent commit used for validation. Publish only if the branch still supports that update; otherwise refresh, reconcile, and revalidate. Git's local `update-ref` supports checking an expected old value. GitHub's reference API supports non-forced fast-forward updates, which reject divergent history. These are useful concurrency building blocks, not automatic semantic conflict resolution. [Git update-ref](https://git-scm.com/docs/git-update-ref), [GitHub references API](https://docs.github.com/en/rest/git/refs#update-a-reference)

Prefer serialized accepted writes for v1. A clean Git merge can still create contradictory claims or dangling relationships. Schema checks, reference checks, idempotent request IDs, and review policy remain application responsibilities. Ordinary repository access also should not be confused with claim-level authorization inside one organisation-wide brain.

## Size and binary-source limits

GitHub currently recommends keeping compressed repository size within 10 GB and pushes within six per minute. Individual Git objects are enforced at 100 MB and pushes at 2 GB. These are platform limits or recommendations, not healthy targets for a knowledge workload. GitHub recommends object storage for programmatically generated files. [Repository limits](https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits)

Git LFS stores pointer files in Git and the binary objects separately. Plan-specific per-file limits currently range from 2 GB to 5 GB. Changed binary versions consume additional storage, and downloads consume bandwidth. A repository containing pointers without the objects is not a usable source archive. Large recordings, frequent document revisions, or rapidly growing media can justify object storage before structured knowledge outgrows Git. [Git LFS](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage), [LFS billing](https://docs.github.com/en/billing/concepts/product-billing/git-lfs)

## Actions and HTML hosting

Actions can validate proposals, build views, and perform bounded ingestion batches. GitHub-hosted jobs currently stop after six hours; other usage and storage limits apply. A repository with workflows is therefore not an always-running custom server. A self-hosted runner is compute that someone must provide and maintain. [Actions limits](https://docs.github.com/en/actions/reference/limits)

GitHub Pages serves static HTML, CSS, and JavaScript. It could publish a generated wiki, but backend writes and authenticated retrieval still require an appropriate service. A private source repository does not automatically make its Pages website private. Private Pages publication requires the documented GitHub Enterprise Cloud organisation arrangement, with access based on repository read permission. Do not publish confidential knowledge to an ordinary public Pages deployment. [Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages), [Private Pages access](https://docs.github.com/en/enterprise-cloud@latest/pages/getting-started-with-github-pages/changing-the-visibility-of-your-github-pages-site)

## What constitutes a GitHub backup

An active remote copy protects against losing the laptop. Version history helps undo mistakes. Neither alone is an independent retained recovery copy against destructive remote administration or loss of the account.

GitHub documents mirror cloning for repository history and a separate `git lfs fetch --all` for LFS content. Wikis are separate repositories. Issues, discussions, packages, permissions, secrets, and other service metadata are not all captured by a Git clone. Migration archives include selected metadata but omit some resources and have no supported documented restore path on GitHub. Define what the Brain actually depends on before choosing a backup method. [Repository backup guide](https://docs.github.com/en/repositories/archiving-a-github-repository/backing-up-a-repository)

A practical proposal is a retained mirror plus all referenced source objects and a recovery manifest, stored somewhere the normal writer cannot erase. Test restoration into an empty location and rebuild the search index from a known commit. If job/review state lives outside Git, include it too.

## Recovery within Azure or GCP

Azure Blob Storage offers versioning, soft deletion, and point-in-time mechanisms. Azure Backup distinguishes operational protection inside the source account from vaulted copies stored separately. Azure PostgreSQL provides managed snapshot/WAL recovery within configured retention, while portable logical exports are a different mechanism. [Blob backup](https://learn.microsoft.com/en-us/azure/backup/blob-backup-overview), [PostgreSQL recovery](https://learn.microsoft.com/en-us/azure/postgresql/backup-restore/concepts-backup-restore)

GCP Cloud Storage offers Object Versioning and soft delete. Versioning alone does not protect against bucket deletion. Soft-delete recovery remains constrained by retention and, for project deletion, the project-recovery window. Cloud SQL PostgreSQL supports point-in-time recovery into a new instance. These are configurable capabilities, not proof they are enabled in the user's account. [Object Versioning](https://docs.cloud.google.com/storage/docs/object-versioning), [Soft delete](https://docs.cloud.google.com/storage/docs/soft-delete), [Cloud SQL PITR](https://docs.cloud.google.com/sql/docs/postgres/backup-recovery/pitr)

## Recommended decision boundary

For the first learning-synthesis proof, GitHub-backed JSON/Markdown plus a controlled writer is a reasonable candidate. Keep a restorable retained copy, and add only the runtime actually needed. Move bulky originals or high-write operational state when measured limits justify it, not merely because a cloud account exists.

For same-provider backups, separate recovery authority and retention from routine writes. A separate project, subscription, account, or backup vault can reduce shared deletion risk, depending on its real administrative boundary. Another provider adds independence against provider-wide or account-wide failure but also cost and operational work. Choose from explicit recovery-time and acceptable-data-loss objectives, then verify a restore. No configuration reviewed here proves a complete recovery design.
