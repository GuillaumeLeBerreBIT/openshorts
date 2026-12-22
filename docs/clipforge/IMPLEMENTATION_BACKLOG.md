# Implementation backlog

[Specs and local tickets](../../.scratch/clipforge) · [Architecture](ARCHITECTURE.md) · [Operations](OPERATIONS.md) · [Verification](TESTING.md) · [Decisions](DECISIONS.md)

| Ticket | Spec | Blocked by | Status |
|---|---|---|---|
| [01 Local baseline](../../.scratch/clipforge/issues/01-local-baseline.md) | [S1](../../.scratch/clipforge/specs/S1.md) | None | done |
| [02 Authorised projects](../../.scratch/clipforge/issues/02-authorised-projects.md) | [S1](../../.scratch/clipforge/specs/S1.md) | 01 Local baseline | done |
| [03 Local selection](../../.scratch/clipforge/issues/03-local-selection.md) | [S2](../../.scratch/clipforge/specs/S2.md) | 01 Local baseline | done |
| [04 Project dashboard](../../.scratch/clipforge/issues/04-project-dashboard.md) | [S2](../../.scratch/clipforge/specs/S2.md) | 02 Authorised projects | done |
| [05 Editing and exports](../../.scratch/clipforge/issues/05-editing-and-exports.md) | [S3](../../.scratch/clipforge/specs/S3.md) | 04 Project dashboard | done |
| [06 Recovery](../../.scratch/clipforge/issues/06-recovery.md) | [S3](../../.scratch/clipforge/specs/S3.md) | 03 Local selection, 05 Editing and exports | done |
| [07 Optional publishing](../../.scratch/clipforge/issues/07-optional-publishing.md) | [S4](../../.scratch/clipforge/specs/S4.md) | 06 Recovery | deferred |
| [08 Hosting assessment](../../.scratch/clipforge/issues/08-hosting-assessment.md) | [S4](../../.scratch/clipforge/specs/S4.md) | 06 Recovery | deferred |
| [09 YouTube source](../../.scratch/clipforge/issues/09-youtube-source.md) | [S5](../../.scratch/clipforge/specs/S5.md) | 02 Authorised projects, 04 Project dashboard | done |
| [10 Native Ollama and timed passages](../../.scratch/clipforge/issues/10-local-ranking.md) | [S6](../../.scratch/clipforge/specs/S6.md) | 03 Local selection, 06 Recovery | done |
| [11 Gaming and reusable content profiles](../../.scratch/clipforge/issues/11-game-profiles.md) | [S7](../../.scratch/clipforge/specs/S7.md) | 05 Editing and exports, 09 YouTube source, 10 Native Ollama and timed passages | done |
| [12 Play and reaction](../../.scratch/clipforge/issues/12-play-reaction.md) | [S7](../../.scratch/clipforge/specs/S7.md) | 11 Gaming and reusable content profiles | done |
| [13 Manual upload reports and Mac launcher](../../.scratch/clipforge/issues/13-upload-reports.md) | [S3](../../.scratch/clipforge/specs/S3.md) | 06 Recovery, 12 Play and reaction | done |

Tickets 01–06 cover the initial local app. Ticket 09 adds the requested optional YouTube import. Publishing and hosting stay deferred by choice. Each linked ticket contains its acceptance checklist.
