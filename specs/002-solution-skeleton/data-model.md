# Data Model: Solution Skeleton

No runtime data. The entities of the spec are documentation and test data.

| Entity | Fields | Where it lives |
|---|---|---|
| Project | name, responsibility, allowed references, enforced by (test names) | `docs/architecture/layering.md` table |
| Dependency rule | id, statement (allowed or forbidden), test that enforces it | same table; test display names carry the id |
| Justification | project or package id, reason, alternative rejected | same file; checked by test R7 |

Allowed reference matrix (rows reference columns):

| | Domain | Application | Contracts | Infrastructure | Cli |
|---|---|---|---|---|---|
| Domain | - | no | no | no | no |
| Application | yes | - | no | no | no |
| Contracts | no | no | - | no | no |
| Infrastructure | yes | yes | yes | - | no |
| Cli | no (transitive only) | yes | no | yes | - |

Rules asserted (ids used in test names): AR-01 Domain references nothing of ours; AR-02 Application references only
Domain; AR-03 Contracts references nothing of ours; AR-04 Infrastructure does not reference Cli; AR-05 no cycles;
AR-06 Domain and Application public surface has no provider or serialization types; AR-07 Cli references only
Infrastructure and Application; AR-08 every package has a justification entry.
