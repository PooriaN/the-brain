# Obsidian and a cloud-hosted professional brain

Checked: 2026-09-28. Status: research and conditional recommendation, not a deployment decision.

## Recommendation

Use Obsidian as a reading, editing, and exploration interface if its local Markdown experience appeals to you. Azure or GCP can host the ingestion, synthesis, retrieval, and governance backend. Hosting an Obsidian desktop session in a virtual machine is a different proposition and would not be my default for this project.

Official Headless Sync now makes a server-side vault replica possible without running the desktop interface. However, it still uses Obsidian's Sync service. If all storage and synchronization must remain inside your own cloud account, that route does not satisfy the requirement. If browser-only access, fine-grained permissions, or simultaneous editing are central, evaluate a web interface over the same backend and keep Obsidian optional.

## What cloud hosting could mean

| Meaning | Role in this project |
| --- | --- |
| Cloud storage | Preserve originals, attachments, exported knowledge, and backups |
| File synchronization | Reconcile vault files between local devices and a server replica |
| Cloud compute | Run importers, extraction, synthesis, search, evaluation, and APIs |
| Remote desktop | Run the installed Obsidian application on a VM and transmit its interface |
| Published website | Serve selected notes for readers |

These are separate capabilities. None automatically provides the others. In particular, an object-storage bucket is not an Obsidian collaboration server.

## What Obsidian currently provides

**Local applications and files.** Official downloads cover Windows, macOS, Linux, iOS, and Android. A vault is a folder on the local filesystem. The inspected official material does not offer a general browser-hosted vault editor. A browser showing a remotely streamed desktop would still be using the desktop application, an architectural inference rather than a tested deployment here. [Downloads](https://obsidian.md/download), [Vaults](https://obsidian.md/help/vault)

**Hosted Sync, not a self-hosted server package.** Official Sync documentation describes remote vaults hosted by Obsidian on DigitalOcean. No supported method to deploy that Sync backend into your Azure/GCP account was found in the inspected official docs. Alternative file-sync methods and community plugins exist, but are separate choices requiring evaluation. End-to-end encryption protects the remote vault; Obsidian explicitly does not encrypt the local vault. A cloud worker therefore becomes another endpoint with access to plaintext when it processes the files. [Sync security](https://obsidian.md/help/sync/security), [Sync methods](https://obsidian.md/help/sync-notes)

**Headless Sync is real and currently open beta.** It runs independently of the desktop app, requires Node.js 22+ and an active Sync subscription, and supports one-shot or continuous synchronization. Its modes include bidirectional, pull-only, and mirror-remote; conflict handling is configurable. Official guidance says not to run desktop Sync and Headless Sync on the same device. Headless is a client of the hosted service, not its self-hostable replacement. [Headless](https://obsidian.md/help/headless), [Headless Sync](https://obsidian.md/help/sync/headless)

**Publish is a reading surface.** Publish hosts selected notes as a website. Publishing collaboration does not automatically synchronize collaborators' local vaults; the docs warn about overwriting changes and recommend separate synchronization. It should not be treated as a browser editing application or the authoritative workflow for maintaining the brain. [Publish](https://obsidian.md/help/publish), [Publish collaboration](https://obsidian.md/help/publish/collaborate)

**Shared vaults have consequential limits.** Every collaborator needs Sync. Fine-grained permissions are not supported: collaborators receive the owner's permissions except invitation authority. Same-file live co-editing is unsupported; simultaneous changes merge through synchronization. The documented limit is 20 collaborators. Selective synchronization should not be mistaken for an authorization mechanism. [Shared vault collaboration](https://obsidian.md/help/sync/collaborate)

**Properties and graph are useful representations.** Properties store small typed values as YAML, including links, dates, lists, and status-like fields. Nested property editing is unsupported in the regular properties interface. The graph visualizes notes and their internal links. My inference: these can display knowledge structure, but do not themselves establish typed factual relationships, evidence strength, conflict resolution, or claim-level permissions. [Properties](https://obsidian.md/help/properties), [Graph view](https://obsidian.md/help/plugins/graph)

**Attachments need a separate capacity decision.** Obsidian embeds PDFs, images, audio, and video; playback depends on device codecs. DOCX and PPTX are not among the documented native formats. Sync currently limits individual files to 5 MB on Standard and 200 MB on Plus; attachment version history lasts two weeks. Original recordings and large documents may therefore belong in the backend, with durable references and derived text in the vault. [Formats](https://obsidian.md/help/file-formats), [Sync limits](https://obsidian.md/help/sync/faq)

## Sensible Azure or GCP roles

Both providers offer object storage appropriate for original source material: Azure Blob Storage or Google Cloud Storage. Neither cited product is a turnkey Obsidian backend. Choosing one requires existing identity, region, operational, and integration requirements, not a preference about Markdown. [Azure Blob Storage](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-blobs-introduction), [Google Cloud Storage](https://cloud.google.com/storage/docs/introduction)

Both also offer compute for backend software, for example Azure Virtual Machines and Google Compute Engine. These establish feasibility, not a recommendation to select VMs over managed execution. An account or service identity does not establish a deployed stack or approved processing policy. [Azure compute](https://learn.microsoft.com/en-us/azure/virtual-machines/overview), [GCP compute](https://cloud.google.com/compute/docs/overview)

Proposed design: keep stable source identities, evidence versions, accepted decisions, permissions, and processing history in a backend with explicit contracts. Generate an Obsidian-compatible Markdown view containing citations and review status. Decide whether edits to that view are canonical updates or proposals returned to the backend. Do not permit two silently competing sources of truth.

Historical proposal: a server could consume a pull-only Headless replica and produce reviewed changes through one controlled writing path. The video exclusion in effect when this research was written was later superseded by D-013; the current local M1 boundary is in BUILD_PLAN.md. Test any selected synchronization arrangement before enabling concurrent human/agent writes. If the vault itself becomes canonical, define file ownership, versioning, conflict resolution, and backups explicitly instead of assuming synchronization supplies them.

For organisational use, produce only authorized knowledge for each client or use a backend-mediated interface. Once a whole vault is copied onto a device, removing remote access cannot by itself retract copies already downloaded. That is an architectural consequence of local replication, not a claim of a product defect.

## Evidence limits and next decision

This was an official-document review, not a runtime, security, performance, or cost test. No cloud accounts were inspected. Third-party sync plugins and remote-desktop packages were not assessed. Headless beta status and current service limits should be checked again before implementation.

The next decision is whether you primarily want local Obsidian plus always-available agents, or an organisational browser application with Obsidian as an optional client. Also establish whether using Obsidian-hosted encrypted Sync is acceptable. Those choices determine the integration boundary before Azure versus GCP matters.
