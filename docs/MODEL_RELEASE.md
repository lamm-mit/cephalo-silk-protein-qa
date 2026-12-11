# LoRA model repositories and lineage

The three adapters and the merged general-protein checkpoint are available on Hugging Face. The manifest records the public and source repository revisions, original training checkpoint paths and SHA-256 values of the adapter weights. [Checkpoint manifest](../models/adapter_manifest.json)

| Adaptation profile | Training checkpoint | Public adapter | Required base model |
| --- | --- | --- | --- |
| Spider-silk only | `checkpoint-13720` | [lamm-mit/cephalo-silk-spider-lora](https://huggingface.co/lamm-mit/cephalo-silk-spider-lora) | [Original Cephalo](https://huggingface.co/lamm-mit/Cephalo-Llama-3.2-11B-Vision-Instruct-128k) |
| General-protein only | `checkpoint-44252` | [lamm-mit/cephalo-silk-general-lora](https://huggingface.co/lamm-mit/cephalo-silk-general-lora) | [Original Cephalo](https://huggingface.co/lamm-mit/Cephalo-Llama-3.2-11B-Vision-Instruct-128k) |
| General → spider-silk | `checkpoint-13720 (TwoStep)` | [lamm-mit/cephalo-silk-staged-lora](https://huggingface.co/lamm-mit/cephalo-silk-staged-lora) | [Merged general-protein checkpoint](https://huggingface.co/lamm-mit/Cephalo_protein_predict_all_losstrack50_splitbyProtein_general-merged_Epoch4) |

The staged adapter configuration points to the lab copy of the merged general-protein checkpoint. The five weight shards match the source snapshot. [Public checkpoint revision](https://huggingface.co/lamm-mit/Cephalo_protein_predict_all_losstrack50_splitbyProtein_general-merged_Epoch4/tree/8a9f04f8f88a5bb959443dce2b7b3471b38754cc) · [Source checkpoint revision](https://huggingface.co/wlululu/Cephalo_protein_predict_all_losstrack50_splitbyProtein_general-merged_Epoch4/tree/ade70351a15ed0b8ee6b3927205e6370ebd09610)

The repository's benchmark results were computed from saved historical predictions. Repeating live model inference additionally requires compatible inference libraries, model-loading code, image preprocessing, prompts and generation configuration. Model loading and evaluation should be validated independently of the offline scoring scripts.
