# Fine-tuning on our dataset

`health.py` teaches `Qwen/Qwen3-1.7B` (Apache 2.0) to answer health questions the way our dataset does. **Study project, not medical advice.**

Method: QLoRA (4-bit base model, rank-16 adapter) on 932 examples, 314 steps, about 53 minutes on an RTX 3050 with 4 GB. The training error went from 2.06 to 0.46. The environment is separate from the app: `C:\Users\tahab\.cache\maintidoc-train\venv`. Stop Ollama first.

```powershell
& "$HOME\.cache\maintidoc-train\venv\Scripts\python.exe" training\health.py train
```

```powershell
& "$HOME\.cache\maintidoc-train\venv\Scripts\python.exe" training\health.py eval
```

## Before and after, 152 questions never seen in training

| | Before | After |
|---|---|---|
| With the WHO page: words shared with our reference answer | 42% | 60% |
| With the WHO page: length | 50 words | 30 words |
| Without a page: words shared | 22% | 23% |

- Shared words measure style and content together. **They are not a percentage of correct answers.**
- Reading 30 answers against their pages: with the page, 3 clearly bad after training and 2 or 3 before, so accuracy did not improve. Without a page, more than half were wrong.
- So training improved the style, not the facts. The assistant therefore always gives the model the pages and checks what it writes.

## Install in Ollama

`health.py merge` writes the full model, llama.cpp's `convert_hf_to_gguf.py --outtype q8_0` converts it, and `ollama create maintidoc-health -f Modelfile.health` installs it from the folder that holds the GGUF file. Already done on the original machine.

`medical.py` is an earlier experiment on exam questions. `health.py` still uses its training functions; its model is no longer used by the assistant.
