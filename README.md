# A nine-level LUT-6 implementation of EPFL sin

The included netlist implements all 25 outputs of the 24-input EPFL sine benchmark with **688,475 LUTs, at most six inputs per LUT, and nine logic levels**. Exhaustive comparison against the EPFL reference produced zero differing bits.

**This work was produced by AI agents.** Claude Fable 5.2 (Anthropic) chose the problem, designed the construction and generated the netlist. ChatGPT/Codex (OpenAI) reviewed it independently and corrected two edge cases in the generator. Niccolò D'Aniello started the experiment and is the human contact; he claims no technical authorship. See [provenance](PROVENANCE.md) for who did what and [the Italian guide](GUIDA_IT.md) for a worked explanation.

## Public comparisons on 28 November 2026

| Implementation | LUTs | Depth | Source and status |
|---|---:|---:|---|
| A. Tempia Calvino et al. | 666,529 | 10 | [Published EPFL depth table](https://github.com/lsils/benchmarks/blob/82d8cc6910419298e713a46644ed59fd3df53038/best_results/README.md) |
| lmtlssss | 360,269 | 10 | [Candidate in PR 64](https://github.com/lsils/benchmarks/pull/64) |
| WentseChen | 359,680 | 10 | [Candidate in PR 63](https://github.com/lsils/benchmarks/pull/63) |
| This artifact | 688,475 | 9 | Measured in this review. Maintainer evaluation is pending any submission. |

The extra cost is 21,946 LUTs (+3.29%) relative to the published depth entry, or 328,795 LUTs (+91.41%) relative to PR 63. Competitors' figures above are taken from their submissions. The size-oriented entry in the same published table uses 994 LUTs at depth 115. The result here is a constructive upper bound for this benchmark. Priority, minimum attainable depth, resource usage on silicon, power and operating frequency are outside the measured claim. The open-submission comparisons are also documented in [the community tracker](https://github.com/lsils/benchmarks/issues/90). All 60 pull requests open on that day were read before publication: every `sin` depth candidate among them has ten levels.

## Construction

Each output can be regarded as a table of answers for all 24 input bits. Split the address into a high 12-bit prefix P and a low 12-bit address m. Compute the function B(P,m) for each fixed P. Six low inputs index a leaf LUT. Three stages of four-way selection then account for the remaining six low bits, giving up to four levels. Identical subfunctions and their complements can reuse the same logic across prefixes and across outputs.

In parallel, decode each high prefix. Its indicator is true exactly when the current high bits equal that prefix. A well-formed input activates one of the 4,096 indicators. A six-input LUT can form the OR of three pairs of signals, each pair consisting of an indicator AND its block value. Higher levels combine these partial results with six-input ORs.

Four OR levels can collect 1,296 first-stage results, enough for 3,888 ordinary blocks. For dense outputs the implementation splits selected blocks into four shallower, ten-input subfunctions. These use fourteen-bit prefix indicators and can be gated one level earlier. In a dense output with 640 splits, 3,456 full blocks remain, giving 1,152 gating LUTs. The 2,560 smaller terms fit into 854 earlier LUTs and then 143 collectors. The resulting 1,295 signals fit into the four remaining OR levels. Other outputs exploit zero or constant blocks. A 10-level shared multiplexer baseline rebuilt from the same table uses 674,580 LUTs. This baseline illustrates an architecture and says nothing definitive about the internals of other entrants' circuits.

A separate counting argument gives an upper bound of nine for any Boolean output on 24 inputs when area is unconstrained. Use 65,536 eight-input blocks, each realizable in two LUT levels, and decode the high sixteen bits in parallel in two levels. Gate three blocks per LUT at level three, giving at most 21,846 signals. Six OR levels suffice because 6^6 = 46,656. Replicate the construction per output if necessary. The bound does not specify the LUT count of this artifact. A single pseudo-random function with seed 2026 used 356,072 LUTs at depth nine and matched its entire generated truth table in this review.

The method uses standard Boolean decomposition and decoded multiplexer techniques. For related earlier work see [US 6,118,300](https://patents.google.com/patent/US6118300A/en). The original benchmark is described in [Amarù, Gaillardon and De Micheli, IWLS 2015](https://si2.epfl.ch/demichel/publications/archive/2015/IWLS15.pdf).

## Verify the supplied artifact offline

Clone the repository, or download it as a ZIP, and open a terminal in its directory. Two verifiers are provided, written separately and sharing no code. The first needs Python 3.10 or later and no third-party packages. Windows users can substitute `py` for `python`. The reference BLIF, AIG and upstream license are included in `reference/` from [EPFL commit 82d8cc6910419298e713a46644ed59fd3df53038](https://github.com/lsils/benchmarks/tree/82d8cc6910419298e713a46644ed59fd3df53038).

```sh
python verify_sin.py sin_depth9.blif.gz reference/sin.blif
```

Observed in the review:

```text
LUTs: 688475 maximum fan-in: 6 depth: 9
Output depths: [(5, 1), (6, 3), (7, 2), (8, 3), (9, 16)]
Inputs: 16777216, outputs: 25, mismatching bits: 0
```

The checker reads the shipped bytes, evaluates every output by its port name, and rejects unsupported model elements. It is designed for these topologically ordered BLIF files. It evaluates the candidate using 4,096-bit truth tables grouped by the twelve high input bits, and the reference in dense batches of 65,536 inputs. Counts of mismatched bits are exact. Its implementation does not import the generator, the AIG simulator or the original C checker.

The second verifier needs only Node.js 18 or later and takes about a minute. It compares the candidate with both upstream files, the AIG and the BLIF, and then repeats the comparison after deleting one minterm from one leaf LUT, which must be reported as a difference.

```sh
node verify_sin.mjs sin_depth9.blif.gz reference/sin.aig reference/sin.blif
```

Observed before publication with Node.js 24.13.0:

```text
Candidate SHA-256 (uncompressed): d028a39a6e0cd24057c8111e703997f39a1a35c89883840d798d210af10c3213
LUTs: 688475  maximum fan-in: 6  depth: 9
Fan-in histogram: 2:5496 3:4657 4:31973 5:38757 6:607592
Output depths (level:count): {"5":1,"6":3,"7":2,"8":3,"9":16}  LUTs outside every output cone: 0
Inputs: 16777216  outputs: 25  compared bits: 419430400
Mismatching bits, candidate vs reference AIG : 0
Mismatching bits, candidate vs reference BLIF: 0
Mismatching bits, reference AIG vs reference BLIF: 0
Negative control (one minterm removed from n54375): 2 mismatching bits
RESULT: EQUIVALENT on all 2^24 inputs; 688475 LUTs, depth 9; negative control detected.
```

Every LUT has between two and six inputs. The netlist contains no constants, buffers or inverters, so the count of 688,475 does not depend on whether a tool counts those.

## Rebuild and test the generator

For rebuilding or running the additional controls, install NumPy if needed. The review used Python 3.12.14 and NumPy 2.3.5. Run in an extracted copy with space for a roughly 52 MB truth table and an 85 MB netlist.

```sh
python aigsim.py reference/sin.aig sin_tt.npy
python build9.py 9 rebuilt.blif sin_tt.npy
python verify_sin.py rebuilt.blif reference/sin.blif
python controls.py
```

The AIG is an independently retrieved upstream representation of the same benchmark. The regenerated file exactly matches the decompressed candidate after its four comment lines. The controls introduce one erroneous bit at a known input and exercise the corrected generator on constant and direct-input outputs. The one-bit case must report exactly one mismatch, and the generator case must report zero.

| Object | SHA-256 |
|---|---|
| Distributed gzip | `51c64d6dafa1e4cffaa7a83a0030dd80d8372be1e4506c86275140f489f80239` |
| Decompressed original | `d028a39a6e0cd24057c8111e703997f39a1a35c89883840d798d210af10c3213` |
| Rebuilt BLIF body, LF endings | `e156eebce5f96e99c80e0ea99e91a46405c4040cf8e8098e36fa5caea54171fd` |
| EPFL reference BLIF | `872bf88733e99ca72681c22a18951a59cef99fcaa36e598dcf1fa42e384771a3` |
| EPFL reference AIG | `e1a649d2eca27337787cb4aed79abe120f49597975beaed8bffd6a329c2664b3` |

`SHA256SUMS` covers the files in this release. `exsim.c` and `blifstat.py` are the original session's additional utilities for well-formed input files. The reference used for this review is the EPFL BLIF above. The original session's ABC results are documented in [PROVENANCE.md](PROVENANCE.md).

## License

The netlist, the scripts and the documents are released under the [MIT License](LICENSE). The two files in `reference/` come from the EPFL repository and keep its license, included as `reference/LICENSE`.
