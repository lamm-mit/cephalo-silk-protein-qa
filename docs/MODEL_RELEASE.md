# LoRA model repositories and lineage

The public release includes configurations for the three PEFT LoRA adapters. Their original checkpoint paths, historical Hub identifiers and weight SHA-256 values appear in the [checkpoint manifest](../models/adapter_manifest.json). The authors maintain the fine-tuned weights separately.

| Adaptation profile | Source checkpoint | Adapter configuration | Required base model |
| --- | --- | --- | --- |
| Spider-silk only | `checkpoint-13720` | [Spider LoRA configuration](../models/spider_only_adapter_config.json) | [Original Cephalo](https://huggingface.co/lamm-mit/Cephalo-Llama-3.2-11B-Vision-Instruct-128k) |
| General-protein only | `checkpoint-44252` | [General LoRA configuration](../models/general_only_adapter_config.json) | [Original Cephalo](https://huggingface.co/lamm-mit/Cephalo-Llama-3.2-11B-Vision-Instruct-128k) |
| General → spider-silk | `checkpoint-13720` (TwoStep) | [Staged LoRA configuration](../models/spider_staged_adapter_config.json) | General-protein-adapted, merged Cephalo checkpoint |

The staged adapter was trained on the merged general-protein-adapted checkpoint. Its configuration records that dependency.

The repository's benchmark results were computed from saved historical predictions. Repeating live model inference additionally requires compatible inference libraries, model-loading code, image preprocessing, prompts and generation configuration. Model loading and evaluation should be validated independently of the offline scoring scripts.
