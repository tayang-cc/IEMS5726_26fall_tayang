# Model links

## Official baseline (not trained by this project)

[MiniMind-3 full_sft_768.pth at the pinned revision](https://huggingface.co/jingyaogong/minimind-3-pytorch/resolve/edba70ec15e06bc4280fbb96ac3383d73a7eab91/full_sft_768.pth)

SHA256: `5b8c49f6c9d965092e651cafeeaeb8705558632b3fd4ac8ab319cbc5a3cbc4a0`.
License metadata: Apache-2.0. Local CPU/MPS loading verified in P0.

## Project Travel-SFT

Run `formal-001` completed on AutoDL on 2026-12-05 (Asia/Shanghai): 2,000 training
trajectories, 2 epochs, 1,000 actual optimizer updates. Four independent weight
and recovery versions have been saved, copied to persistent storage and returned
to Mac. All 80 source backup files passed SHA256 checks; all four inference and
four recovery models loaded strictly on CPU. Mac validation NLL on 200 val rows
is 0.0191881893; three first-tool-call probes parsed successfully.
Subsequent locked 200-task evaluation measured feasible success49/170 and correct
infeasible refusal23/30; official baseline scored0/170 and0/30 under the same
strict protocol. E3 system finalization changed refusal to26/30 with no feasible
gain. Actual evaluation: `results/p4_test/test-001/`; local Web acceptance and
screenshots: `results/p5_app/`. These results do not establish general travel accuracy.

Local run: `models/travel/formal-001/`.
Selected inference weight: `checkpoints/group001000_epoch02_batch0000/weights.pth`.
SHA256: `ceea0f994738811260ec229a19d8e199e190464a89801ee9c12ae1da7d71896e`.
Model card/loading instructions: [MODEL_CARD_FORMAL_001.md](../docs/MODEL_CARD_FORMAL_001.md).

Not published yet; no public download URL exists. Before final submission, add
the authorized accessible checkpoint link, SHA256, tokenizer/config, source
revision, model card and verified loading command. Publication requires user
authorization. Inference weights and recovery checkpoints stay outside the
course source ZIP. Current evidence: `results/p3_formal/acceptance.json`.
