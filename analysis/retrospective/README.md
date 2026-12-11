# Supplementary Data 1

This supplement accompanies Figure 5, the paired spider-silk results and Supporting Information Tables S7–S9 of *Understanding Molecular-Property Prediction from Protein Structural Images with Vision–Language Models*, by Wei Lu and Markus J. Buehler. It reuses the archived Cephalo answers to the isometric image of each test protein and fits decision trees to the released structural descriptors. The analyses run on a CPU.

## Inputs

The reference labels, predictions and test identifiers are from benchmark revision `22459034f7308c3d390ddd67dd239f40c63fd38c`. The general-only evaluation contains 702 proteins. The direct and staged spider-silk evaluations each contain 217 proteins and share 23 identifiers. The paired comparison of the two adapted models scores the same 161 questions for those 23 proteins. [Benchmark snapshot](https://github.com/lamm-mit/cephalo-silk-protein-qa/tree/22459034f7308c3d390ddd67dd239f40c63fd38c)

The analysis reads the sequence, structural fractions, length, view inventory and question labels from two public dataset snapshots. The script verifies the archived reference answers against the deposited labels for all seven tasks. [General proteins](https://huggingface.co/datasets/lamm-mit/forcegen_image_QA.hf/tree/46da48bcb8d82ddad8d0e4ad4e86b235ee0e35e8) · [Spider silk](https://huggingface.co/datasets/lamm-mit/spidrion_image_QA.hf/tree/f92d10ed93e863aeb17d77f29d46099bee3f304b)

## Reproduce the analysis

The analysis used Python 3.12.7 and MMseqs2 revision `89f75fec7fdbb0f3be99801a7b2b75e8f2895c5f`. Make the `mmseqs` executable available on your path. Plotting uses Arial or Helvetica. Run these commands in the directory containing this file. [MMseqs2](https://github.com/soedinglab/MMseqs2)

```sh
python -m pip install -r requirements.txt
git clone https://github.com/lamm-mit/cephalo-silk-protein-qa.git benchmark-data
git -C benchmark-data checkout --detach 22459034f7308c3d390ddd67dd239f40c63fd38c
python analyze.py --benchmark benchmark-data --cache work/cache --out work/results
python plot_results.py --results work/results
```

## Files

| File | Contents |
| --- | --- |
| `dataset-inventory.csv` | Protein counts, chain lengths and view counts for each dataset and held-out partition. |
| `training-sequence-matches.csv` | Exact full-length sequence matches and highest detected training-sequence identity per test protein and profile. A blank identity indicates no hit at 30% identity, 80% coverage of both sequences and E ≤ 0.001. The staged search includes both adaptation stages. |
| `similarity-subgroup-scores.csv` | Physicochemical scores by evaluation profile and sequence-similarity group, including the 20,000-resample intervals used in Figure 5a. |
| `general-task-class-counts.csv` | Reference support, correct answers and recall by class for all seven general-protein tasks in each sequence-similarity group. |
| `hydrophobicity-by-structure-and-similarity.csv` | General-protein hydrophobicity counts and correct answers by structural category, reference label and training-sequence similarity. |
| `structural-baselines.csv` | Full general-protein test results for Cephalo and four decision-tree specifications per task. |
| `baseline-by-similarity.csv` | Scores for the same fitted classifiers in the sequence-similarity subgroups. The primary tree uses helix fraction, sheet fraction, chain length and balanced class weights. |
| `shared-silk-scores.csv` | Correct answers for each adapted spider-silk model and paired outcome counts for the shared test identifiers, by task and overall. |
| `matched-pairs.csv` | Identifiers, predominant structure and descriptor differences for opposite-label pairs. |
| `matched-pair-scores.csv` | Counts of both-correct, same-answer and both-reversed pairs. The optional one-sided sign tests compare the two orders among discordant answers, with Holm correction across tasks. |
| `additional-controls.pdf` | Vector version of Figure 5. |

CSV scores and identities are fractions from 0 to 1. Difference intervals for the trees use 10,000 paired, reference-class-stratified bootstrap samples of individual test proteins with the fitted classifiers held fixed. Within each task, the pair assignment maximizes the number of disjoint eligible pairs, then minimizes summed descriptor distances. Protein identifiers can recur across different tasks.
