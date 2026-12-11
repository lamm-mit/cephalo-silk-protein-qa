# Cephalo-Silk: Protein Image–Property Question Answering

Code, benchmark results, datasets and model references accompanying the manuscript *Understanding Molecular-Property Prediction from Protein Structural Images with Vision–Language Models* (Wei Lu and Markus J. Buehler).

The study includes **2,177 spider-silk proteins** and **7,024 general proteins**, with **seven categorical image–property QA tasks per protein**. This repository provides the reference benchmark scripts, held-out prediction records, scoring results, and adapter configurations and weight checksums. Both image–QA datasets, all three adapters and the merged general-protein checkpoint are publicly available on Hugging Face.

## Reproduce the benchmark scores

Use Python 3.10+ with `numpy` and `pandas` (a Python 3.12 virtual environment is recommended):

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/score_benchmark.py --input-dir data/evaluations --out results/reproduced
```

For an existing uv-managed `.venv`, substitute `.venv/bin/python` for `python`.

| Adaptation profile | Held-out proteins | QA records | Base Cephalo zero-shot | Fine-tuned | Difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| Spider-silk only | 217 | 1,519 | 41.80% | 93.09% | +51.28 pp |
| General-protein only | 702 | 4,914 | 30.63% | 87.36% | +56.74 pp |
| General → spider-silk | 217 | 1,519 | 41.21% | 94.47% | +53.26 pp |

The zero-shot and fine-tuned results are paired **within each adaptation profile**. The spider-only and staged profiles have distinct held-out protein sets; they should not be treated as a paired comparison of training strategies. Results use strict whole-response categorical labels, so measured improvements can include response-format effects. See [methodology and interpretation](docs/REPRODUCIBILITY.md).

### Additional semantic-label evaluation

A supplementary semantic-label analysis evaluates categorical answers embedded in explanatory responses using ground-truth-blind extraction rules. This helps distinguish response-format compliance, answer availability, and classification performance.

For general proteins, zero-shot accuracy increases from 30.63% (strict) to 54.56% (semantic), compared with 87.36% after fine-tuning. On matched responses where both models provide extractable answers, fine-tuning retains an 18.72-percentage-point improvement (95% CI: 17.30–20.19 pp).

See the [semantic evaluation analysis](analysis/semantic_evaluation/README.md)
for complete results and reproducibility details.

## Contents

- [`scripts/score_benchmark.py`](scripts/score_benchmark.py): matched six-run scoring, per-task evaluation, paired protein-level bootstrap intervals and integrity checks.
- [`scripts/strict_labels.py`](scripts/strict_labels.py): categorical response normalization.
- [`data/evaluations/`](data/evaluations/): saved zero-shot and fine-tuned predictions with protein IDs, questions and gold labels.
- [`data/splits/`](data/splits/): held-out test protein identifiers for the three reported profiles.
- [`results/`](results/): benchmark tables and paired-bootstrap summaries.
- [`tests/`](tests/): benchmark regression and utility tests.
- [`scripts/build_qa_from_properties.py`](scripts/build_qa_from_properties.py): reference label-construction helper from precomputed DSSP and ProtParam descriptors.
- [`scripts/render_pdb_isometric.py`](scripts/render_pdb_isometric.py): example protein-structure rendering helper using VMD.
- [`models/adapter_manifest.json`](models/adapter_manifest.json): original LoRA checkpoint metadata and weights checksums.
- [`docs/`](docs/): benchmark reproducibility, model dependencies and reported training settings.
- [`analysis/semantic_evaluation/`](analysis/semantic_evaluation/): Ground-truth-blind semantic-label evaluation of archived predictions, including per-property metrics, class-aware analysis, paired bootstrap confidence intervals, and reproducible scripts.
- [`analysis/general_protein_scientific_analysis/`](analysis/general_protein_scientific_analysis/): Structure-conditioned physicochemical property analysis, subgroup performance, class-aware uncertainty, conditional randomization, and reproducible figures.
- [Training-sequence similarity, structural-descriptor baselines and opposite-label pairs](analysis/retrospective/README.md) includes the scripts, Figure 5 and ten data tables covering the general-protein analyses and paired spider-silk evaluation.

## Datasets and models

| Resource | Repository |
| --- | --- |
| Spider-silk protein image–QA dataset | [spidrion_image_QA.hf](https://huggingface.co/datasets/lamm-mit/spidrion_image_QA.hf) |
| General-protein image–QA dataset | [forcegen_image_QA.hf](https://huggingface.co/datasets/lamm-mit/forcegen_image_QA.hf) |
| Spider-silk-only LoRA | [lamm-mit/cephalo-silk-spider-lora](https://huggingface.co/lamm-mit/cephalo-silk-spider-lora) |
| General-protein-only LoRA | [lamm-mit/cephalo-silk-general-lora](https://huggingface.co/lamm-mit/cephalo-silk-general-lora) |
| Staged general-to-spider LoRA | [lamm-mit/cephalo-silk-staged-lora](https://huggingface.co/lamm-mit/cephalo-silk-staged-lora) |
| Merged base for the staged adapter | [lamm-mit/Cephalo_protein_predict_all_losstrack50_splitbyProtein_general-merged_Epoch4](https://huggingface.co/lamm-mit/Cephalo_protein_predict_all_losstrack50_splitbyProtein_general-merged_Epoch4) |
| LoRA configurations and checksums for all three models | [Checkpoint manifest](models/adapter_manifest.json) and [adapter configurations](models/) |
| Foundation VLM | [Cephalo-Llama-3.2-11B-Vision-Instruct-128k](https://huggingface.co/lamm-mit/Cephalo-Llama-3.2-11B-Vision-Instruct-128k) |

The direct spider-silk and general-protein adapters use the original Cephalo model. The staged adapter uses the merged general-protein checkpoint. [Model details and source revisions](docs/MODEL_RELEASE.md)

## Scientific interpretation

The benchmark assesses short categorical responses to protein renderings. Secondary-structure labels are derived from structural annotation, whereas physicochemical labels are derived from sequence-level ProtParam descriptors. Classification accuracy should not be interpreted as experimental validation of structural or materials properties. The saved-prediction scoring workflow is distinct from repeating GPU inference or model training; see [reproducibility](docs/REPRODUCIBILITY.md).

## Citation

[**Citation to be added**]
