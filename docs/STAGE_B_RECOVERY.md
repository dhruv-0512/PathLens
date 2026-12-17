# Stage B commitments and interrupted sessions

**Collection and publication remain on hold.** The deployment paths FREEZE
and REGISTRY in scripts/confirmatory_session.py are deliberately unset.
There is no command-line override or replacement mode. The exact live opt-in,
Linux, dedicated VM, root and fresh output requirements still apply.
Preview and both synthetic evaluators accept only the proposal fixture schema.

## Independent review before any future deployment

A reviewer must first approve the protocol, analysis, environment and source,
verify the loaded code corresponds to the reviewed checkout, and establish
seed freshness, secrecy, independence and prior commitment externally.
The controller cannot establish these properties. Public handoff and unit
fixture values are rejected in any stream even after relabeling. Other
public disclosures require updating the exclusion list before review.

The proposed measured input contract uses plan.json with status frozen-v1,
intervention_schedule private-v1, the full expected metadata and seeded
builds, separate study-seeds.json and ledger.json. Each stream uses the
existing stream-specific digest. The independent stage-b-v2 freeze binds the explicitly selected statistics object,
these commitments and the raw plan and ledger SHA-256 values. It also binds
source_sha256 over pyproject.toml, src/pathlens Python files and
scripts/confirmatory_*.py, and analysis_sha256 over CONFIRMATORY_PROTOCOL.md
and the design, dry-run, statistics and report scripts. Each tree uses the dry-run digest
of the relative-path to file SHA-256 mapping. Any change requires review.
Keep the independent freeze outside the plan directory, protected from
modification. No freeze or study material is supplied here.

## Reconciliation and recovery

Use one independently protected, persistent, dedicated registry for the
whole study. Review any pre-existing attempts across storage locations
before adoption. The registry cannot detect externally deleted evidence,
rolled-back storage or attempts outside its custody. A session claim reserves
all 40 IDs before output creation. Every block must be a fresh block-*
child. A missing or malformed claim, orphan entry, duplicate session,
incomplete prior block or failed replay stops further collection.

1. On interruption, suspend collection and scoring. Preserve the registry,
   claims, session headers, partial files and logs unchanged. Record the
   incident, time, operator and evidence locations separately. Never edit a
   marker, release a claim, switch registries or rerun a block.
2. Independently reconstruct the expected header from the frozen schedule.
   Compare claims and headers and check every scheduled ID across all roots.
   Use reconcile on a preserved copy to distinguish unstarted, interrupted,
   failed, invalid, cleanup-unresolved and complete attempts. A missing
   result in an existing directory means interruption. Missing or malformed
   cleanup evidence also requires review, including for failed attempts.
   Escalate uncertain ownership and cleanup to an independent operator.
3. Require verify_block with its default sealed check. A completion marker
   alone cannot certify replay or cleanup. Even 40 valid attempts without
   the marker require adjudication. Never synthesize missing evidence.
4. Obtain written independent adjudication before outcomes are examined.
   Record the reason, evidence references, affected IDs, exclusion decision,
   reviewer and date. Any proposed replacement needs a fresh ID linked to
   the original, a separately approved protocol and a new reviewed freeze.
   Preserve the original in all accounting. This implementation offers no
   automatic recovery or replacement path. Keep scoring suspended until
   reconciliation and separate authorization are complete.

## Failure classification safeguard

A technical-failure record is classified `failed` only when cleanup evidence
is internally consistent: the creation journal has no pending namespace, its
owned-name list agrees with the ownership journal, the before/during/after
inventories reconcile, and every owned namespace has a matching identity and
reverse-order removal record. Missing, contradictory or partial ownership
evidence, a nonempty pending creation, or an uncertain inventory is classified
`cleanup-unresolved`. It is never considered safely cleaned and blocks session
completion. The classification verifies recorded evidence; it does not replace
an independent audit of namespace cleanup.
