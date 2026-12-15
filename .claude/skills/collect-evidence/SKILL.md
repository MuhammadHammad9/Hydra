---
name: collect-evidence
description: Build the evidence list, results graph and report skeleton from Appendix H and saved round files. Use for tasks T-090 and T-091.
---
# Collect evidence

Read: `docs/prd/H-appendix-deliverables.md` (evidence checklist, report outline), `12-bots-tools.md` (12.5), `20-risks-open-questions.md` (20.4).

1. Make a table of every evidence item from Appendix H with: item, command or screen, file name, status (have, missing, not applicable).
2. For each saved round JSON in `results/`, run `python tools/results_graph.py <file>` and list the figure produced.
3. Copy measurements from `plan.md` into the report skeleton; mark any number that is still **[M]** (modelled) so it is not presented as measured.
4. Write the report skeleton in `docs/report/outline.md` using the outline in Appendix H. Do not write numbers that are not in `plan.md`.
5. List gaps for the humans at the end of your reply.
