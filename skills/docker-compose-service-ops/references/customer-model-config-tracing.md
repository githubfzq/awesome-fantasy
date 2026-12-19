---
author: Hermes Agent
license: MIT
---

# Customer-specific GPU model config tracing

Use this when `ARG CUSTOMER`, customer folders, encrypted config files, or mounted model assets determine what a GPU service loads.

## Trace the selected config

1. Inspect the exact image and runtime command, not just the source Dockerfile. Record the image ID, `Entrypoint`, `Cmd`, relevant non-secret environment variables, mounts, GPU device request, and Compose command override. Build arguments are not automatically runtime arguments; check every place the value is consumed.
2. Follow the customer value through the Dockerfile: `ARG` to `ENV`, any build-time scripts that prune directories or encrypt files, then the final `CMD` path. Read the actual encryption helper to learn how filenames are transformed. Do not infer filename behavior from comments or from a different helper with the same function name.
3. Inspect the config actually selected by the running process. Compare `model_class`, model/version labels, batch and shape settings, and every `model_file` or `engine_path`. A customer-specific `*_ori.py` can reference another customer's model directory, so it is not automatically the plaintext equivalent of the production `*_enc.py`.
4. Resolve every referenced path inside the container and check that it exists. Compare the contents with SHA-256 hashes, not filenames, directory names, or version labels alone. If the checkout is sparse, tracked files may be absent from the worktree; use `git show` or a selected `git archive` to materialize only the needed config and model assets into a separate bundle.

Example for a plain MMCV-style Python config inside the container:

```bash
docker exec <container> python3 - <<'PY'
import os
from mmcv import Config
c = Config.fromfile('src_configs/<customer>/<config>.py')
for key in ('detection_config', 'imageregular_config', 'recognition_config'):
    section = c.get(key, {})
    model = section.get('model_config', {})
    path = model.get('model_file') or model.get('engine_path')
    if path:
        print(key, section.get('model_class'), path, os.path.isfile(path))
PY
```

## Make a local plaintext equivalent

Start from the exact config selected by production, then inspect the build-time encryption routine and reverse only its filename transformation for plaintext model assets. Preserve the customer-specific model paths and inference settings. Confirm the local runtime's file-encryption switch is disabled for plaintext assets, and verify all resolved files before starting inference. Never substitute a neighboring customer config merely because its filename ends in `_ori.py`.

## Verify runtime selection and memory

After recreation, inspect `docker inspect` and `docker top` to confirm the effective command and service PID. Many inference servers load models lazily: send one approved smoke request before measuring idle memory, then let the service return to idle. Attribute memory by mapping host PIDs from `docker top` to `nvidia-smi --query-compute-apps`; keep the device-wide number separate. A second container shares the same physical VRAM and Docker GPU reservations do not impose a VRAM cap, so check headroom before side-by-side testing.
