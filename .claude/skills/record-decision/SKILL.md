---
name: record-decision
description: Add a new decision record (next free D-number) or supersede an existing one, in decision.md. Use whenever you choose between alternatives, deviate from the PRD, or change a tuned constant.
argument-hint: "[short title]"
---
# Record a decision

Title: `$ARGUMENTS`

1. Find the next free id: the highest `D-0xx` in `decision.md` plus one. Never reuse an id.
2. Append to the section "Decisions made during the build" in `decision.md`:

```
### D-0xx Title
- **Decision.** What is now true.
- **Alternatives considered.** At least one real alternative.
- **Why.** The reason, with the evidence tag [P], [D] or [M] where relevant.
- **Consequence and trade-off.** What it costs or limits.
- **Status.** Decided | Open | Supersedes D-0yy.
- **Date and task.** YYYY-MM-DD, T-0xx.
```

3. If it supersedes a record, change that record's status line to `Superseded by D-0xx` and leave the rest of its text.
4. If it changes a field name, endpoint, constant or limit, also change the matching PRD chapter or Appendix C in `docs/prd/` (the human approves edits there) and the code and tests in the same commit.
5. If it spends money, opens a port, or weakens a control, stop and ask the human before acting.
