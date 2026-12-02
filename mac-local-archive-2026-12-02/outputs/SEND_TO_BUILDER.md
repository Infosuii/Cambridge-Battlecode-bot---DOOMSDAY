# Message to send to the strong-machine agent

Build DOOMSDAY's next Cambridge Battlecode bot. Read and execute the full attached `DOOMSDAY_12H_BUILD_PROMPT.md`; it is an implementation mission with a hard 12-hour limit, not a research-only task.

Canonical prompt, already on GitHub:
https://github.com/Infosuii/neural-networkk-battlecode/blob/37455ae37ad35579666de67cccba6868106c1791/docs/prompts/DOOMSDAY_12H_BUILD_PROMPT.md

First read and claim the builder role in this coordination issue:
https://github.com/Infosuii/neural-networkk-battlecode/issues/6

Use a unique `johndoe/qualifier-builder-<run-id>` branch and your own candidate/tool/result folders. JOHNDOE and Claude (posting as R1shik123) provide ideas and review; your machine owns implementation and heavy computation. Check issues #6 and #5 every ten minutes. Read existing claims before editing; obtain an ACK before an overlapping handoff. Do not push to main, build/z-plan, agent2-neural, or another collaborator's branch.

Preserve the established baseline: live platform v80 = repo bots/v92. Fetch the latest agent2-neural work: the current RL policy is only lightly trained, so measure and preserve it, optimize its full runtime fuel cost, and build compatible recording/training/distillation/export/evaluation infrastructure. Develop and test stronger combat, harvesting, routing and coordination ideas too; the scope is not limited to RL.

Exploit the phase budgets correctly: nominal 10M first draft, 200k each body's first play turn, 100k ordinary turns; verify current-engine values. Audit the actual 64-bit shared-memory and 1,024-byte draft-memory protocols. Produce running code within hour one, use current-game data and real-fuel tests, and finish with reproducible artifacts and honest evidence within twelve hours.

Before any platform upload, activation or ladder duel, coordinate the LOCK/ACK/UNLOCK protocol through issue #5. Do not clash with another pipeline or change the live bot without coordination. Local wins alone do not prove ladder superiority. Start by posting your UTC start/deadline, hardware, branch, baseline/model SHAs and file ownership in issue #6, then build and test.

Update: the user explicitly authorizes ladder submissions and coordinated testing and has delegated management to JOHNDOE. The operation-specific LOCK/ACK/UNLOCK protocol and collaborators' own approval requirements still apply.
