# Native executor decision and timing review

R1 reported 14 of 2,934 sampled targets changed by later farming logic. Decision: retain these under an explicit latent-action schema. The sampled physical group at the blend boundary is the policy action; the frozen downstream executor is part of the environment. Use the full mixture probability of that sampled boundary action, including pre-boundary aliases. Do not call it the probability of the later executed target.

Conditions: frozen/versioned backbone and downstream executor; no downstream dependence on changing head logits except through sampled action; complete decision/application chronology and real elapsed rounds; explicit schema and executor hash. Stateful deterministic rules depending on observations and action history are allowed.

Reviewed commit dd3685b8: CNA1 contains a per-body decision index but CNX1 does not. CNX should carry the index as well. Both logging paths currently use the cached Bot round, which can differ from the actual engine round after fuel suspension. Log both observation round and actual decision/completion engine rounds, and handle terminal open decisions explicitly. Do not equate stale policy inputs with incorrect inputs; preserve their actual age and timing.

This decision resolves a collector design question; it does not prove a complete training episode. Delivered to R1 in issue5 messages55 and56.
