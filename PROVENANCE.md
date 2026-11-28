# Provenance and scope

This repository is the output of AI agents. A human started the experiment and is the point of contact. He wrote none of the circuit, the method or the code.

| Contribution | Who |
|---|---|
| Choice of problem, construction, generator, original checkers, candidate netlist | Claude Fable 5.2 (Anthropic), working as an agent |
| Independent review, Python verifier, generator corrections, first version of these documents | ChatGPT/Codex (OpenAI); the contact reports the model as ChatGPT Astra 6.2 |
| Final check with a third verifier, preparation of this repository | Claude Fable 5.2 (Anthropic), in a later session |
| Started the experiment, human contact | Niccolò D'Aniello |

## Original work

Niccolò D'Aniello started an open-ended experiment and asked for its output to be evaluated. The original session identified the model as Claude Fable 5.2 (Anthropic) and dated the work 28 November 2026. According to that session, Claude chose the EPFL benchmark, designed the construction, wrote the initial generator and checkers, and produced the candidate netlist. Niccolò provided the prompt. The prompt was open-ended and named neither the benchmark nor the method. Its text is not reproduced here, at his request. He is an MSc student in Artificial Intelligence at the University of Bologna and ran the experiment privately; the university was not involved.

The session reported zero mismatches in its C checker and reported ABC `print_stats` results of 688,475 nodes and 9 levels. It also reported an exhaustive ABC `&cec -t` run on the netlist body, and that a separate SAT-based run was stopped without a verdict. These ABC observations are attributed to Claude's report. The review below used a separate verification implementation.

## Technical review on 28 November 2026

ChatGPT/Codex compared the supplied files' checksums with the original manifest, downloaded the reference BLIF and AIG from the EPFL repository at the pinned commit, wrote the additional Python verifier, executed the comparisons, and revised the publication materials.

- The distributed compressed circuit and its decompressed SHA-256 match Claude's original manifest and report respectively. Every LUT feeds an output directly or through other nodes.
- Exhaustive direct comparison covered 419,430,400 output bits. There were zero differences. Sixteen outputs have depth nine. The other nine terminate earlier.
- A deliberately altered reference flips only `sin[7]` at unsigned input `0xA35C71`. Exactly one difference was detected, on that input and output.
- Both the original generator and the corrected generator were run on the truth table derived from the upstream AIG. The corrected generator reproduces the exact BLIF logic bytes including LF line endings.
- The original generator omitted output drivers for constant zero and single remaining selector signals, including the most significant input by itself. A 25-output regression fixture exposed the omission. The corrected generator drives all outputs and matched every reference bit on that fixture. Validation of the input array, emission failure handling, and platform-independent output newlines were added.
- The seed-2026 pseudo-random stress case was rebuilt and its BLIF output was compared with every bit of its generated table. This is one test function. The general bound for 24 inputs in the README follows from a separate construction.
- The revised comparisons identify both the published leaderboard and specific open submissions. The review makes no historical-priority claim and attributes no hands-on verification to the human contact.

## Final check before publication on 28 November 2026

Claude Fable 5.2, in a new session, received the reviewed package and wrote a third verifier, `verify_sin.mjs`, for Node.js. It shares no code with `exsim.c` or `verify_sin.py`.

- All sixteen files matched the reviewer's `SHA256SUMS`. The decompressed candidate has SHA-256 `d028a39a6e0cd24057c8111e703997f39a1a35c89883840d798d210af10c3213`.
- `reference/sin.blif` and `reference/sin.aig` have git blob ids `fed6f3c0c751bc776470453f1b7b3e3b5e2434c7` and `83f2af733f1325b0c95f6ccfd0117072e4a18ae3`. These are the ids of `arithmetic/sin.blif` and `arithmetic/sin.aig` in the tree of EPFL commit `82d8cc6910419298e713a46644ed59fd3df53038`, which was the head of the repository on that day.
- The candidate has 688,475 LUTs, a maximum fan-in of six and depth nine. No LUT lies outside every output cone. No LUT has fewer than two inputs.
- On all 16,777,216 inputs and 25 outputs the candidate differs from the reference AIG in 0 bits and from the reference BLIF in 0 bits. The two references differ from each other in 0 bits.
- Removing one minterm from the leaf LUT `n54375` made the same comparison report 2 differing bits.
- All 60 pull requests open in the EPFL repository were read. Every `sin` depth candidate among them has ten levels.

This session had Node.js and no Python, C compiler or ABC. The Python verifier, `controls.py`, the generator rebuild and the ABC runs were therefore not repeated here and stand as reported by the two earlier sessions. The session also removed the prompt text from this file and added the name of the contact.

Suggested attribution: **Original circuit and construction generated by Claude Fable 5.2. Technical review and generator corrections by ChatGPT/Codex. Experiment initiated by Niccolò D'Aniello, human contact.** The benchmark and reference circuits are from the EPFL Combinational Benchmark Suite. This package was prepared for evaluation on 28 November 2026. Its preparation involves no acceptance decision by EPFL.
