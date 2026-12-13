# MiniMax H3 native-video reader 01

This is an offline implementation candidate for the approved Qwen3VL-32B MiniMax H3 NVFP4 route. It is not installed and is not a product acceptance result.

## Scope

- Base files are byte-for-byte copies of the currently installed ReaVideo `nodes.py` and `rea_clip/vlm.py` observed during preparation.
- Adds optional `reader_input_mode=minimax_native_video`; the existing `legacy` and `timestamped_images` modes and default remain unchanged.
- Uses `minimax_ref_items` with native video data and analysis-copy timestamps. It refuses wrong or absent temporal-pair bindings before `clip.generate`.
- Candidate LVW image/video workflow graphs pin `qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors`, `CLIPLoader.type=minimax`, and (video only) `reader_input_mode=minimax_native_video`.
- `deploy.py` installs only the two ReaVideo source files, verifies the baseline and candidate hashes, creates non-overwriting backups, and supports hash-checked rollback. Use it only after the candidate review is complete and the operator is ready to reload their shared ComfyUI.

## Offline checks

From the package directory:

```bash
python3 -m pytest tests/test_minimax_native_video.py tests/test_deploy.py -q -p no:cacheprovider
```

The native-tokenizer test extracts the installed `MiniMaxH3Tokenizer` class and drives its actual binding method with a CPU text-token stub. It proves frame-pair and time-anchor construction. It does not load weights, use GPU, call Comfy, establish model quality, or prove the running Comfy process registered the candidate.

## Deployment boundary

The shared Comfy service must remain running and undisturbed. Do not clear its queue, cancel another prompt, interrupt, unload, stop, or restart it. Installing files while Comfy is already running does not change that process's imported Python code. Before an operator reloads Comfy, save their work and confirm the queue is idle through their normal UI; restart/reload and rollback are operator actions outside this package's authority. A successful file copy alone is not evidence that the node is registered.
