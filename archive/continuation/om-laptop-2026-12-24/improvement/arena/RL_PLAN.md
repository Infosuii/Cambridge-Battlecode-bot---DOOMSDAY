# RL improvement loop

Use the same replay store, version manifest, quota, paired evaluation and upload transaction as the heuristic bot. Only one candidate owns the live team at a time.

## Recovered implementation

Recent branch `claude/rl-env-1104`, commit ecc4e2e, supplies the native bot and tools in ../rl-source. Its collector supports legal decision features, selected and actually executed actions, likelihoods, logging eligibility and suspension-aware decision intervals. Native target-head training/export tools already exist; reuse their contract rather than inventing an incompatible feature vector.

Linux compatibility change: collect.py now respects CAMBC. SDK5/engine3 workspace initialized separately. Sources and training code are recovered, not a claim that any old checkpoint beats v111. Recent results: RL160 failed the 37-family held-out panel; RL1024 failed the 666-game strength evaluation. Keep both out of deployment.

## Data hierarchy

1. Current ranked/unranked summaries become map-separated critic examples with match/group IDs. `python arena.py rl-data` produces them. They contain aggregate retrospectively visible team differences: suitable for a centralized critic, never a legal deployed actor. No summary-only PPO, no action imitation from invisible enemy decisions.
2. Own full replays with an already deployed compatible logger can supply policy traces. Validate schema, actor observation legality, action masks, exact policy/version hash, chosen-vs-executed action, reward and duration. Reject truncated logs and mismatched ABIs. Deterministic traces with no behavior probabilities are imitation/value data, not on-policy PPO data.
3. Run the recovered local native collector with release logging and a small stochastic exploration mixture. Include current champion, historical champions and different opponent styles. Keep true compute limits and compare logging/no-logging behavior before online instrumentation. Replay inspection must not leak hidden information into actor inputs.
4. Top-team replays supply strategy labels or legal-view imitation only where observation reconstruction is verified. Otherwise use them for curriculum/opponent selection. A small imitation auxiliary loss must earn its weight in held-out tests.

## Training and promotion

First restore exact v111 source/weights and pin the observation ABI, engine build, map hashes, reference pool and logging mode. Start with 4-8 local episodes, validate complete trajectories and export parity, then a short training run. Use duration-aware returns for variable decision spacing and separate episode termination from death/respawn and collector truncation.

Train a small critic first, with chronological and map-family validation. Use calibration/Brier loss against an Elo-only baseline before letting it rank interventions. For native policy training use tools/rl_env_1104/native/train_head.py (or its current verified successor), export with head_export.py, and build using make_head_bot.py. Always run each tool's --help: do not transplant flags from the obsolete agent2/nn_rl6 trainer.

Mix replay curriculum roughly 50% recent own failures, 25% diverse reference games, 25% older successful coverage. Cap any single map/opponent's contribution. Increase opponent strength gradually as independently measured performance improves. Keep replay importance ratios bounded when behavior probabilities are valid; otherwise separate offline imitation from fresh on-policy updates.

Evaluate checkpoints against a frozen multi-lineage panel on both sides with family-clustered paired intervals. Full release at 100k fuel; require no new faults and investigate compute regressions. A local checkpoint winner goes to the same platform candidate queue, never directly to upload. Stop after three failed platform generations and revisit data/ABI/curriculum. One AI account/day coordinates both systems; local training consumes compute, not AI messages. No cloud GPU or paid API expenditure is configured.

## Remaining integration

The summary-critic export is implemented and tested on real downloads. The recovered native policy collector completed one full engine3 release episode: 1,600 decisions, 12 reassigned actions, 18 decision intervals touched by compute exhaustion, no parser problems, and shard validation OK. This collection build lost 304–1,007; data validity is separate from strength. Basic collection no longer imports PyTorch; head training/export still requires PyTorch and NumPy. An end-to-end retraining generation has not been run. `trainer_command` is deliberately unconfigured until exact live-source parity is established. A model checkpoint must never silently become a source upload.
