# vLLM serving config: what each knob actually limits

Tuning notes for the vLLM-backed service in a PaddleOCR-VL HPS deployment
(the `paddleocr-vlm-server` container). Verified against the running service.

## Where the config lives

The compose file mounts a server config into the container and passes it via
`--backend_config`. The gateway's compose service forwards it as
`./config/<customer>/vlm_server_config.yaml`. Values are flat YAML keys.

## What each knob limits

| knob | limits | consequence of exceeding it |
| --- | --- | --- |
| `max-model-len` | **per request**: prompt tokens + completion tokens | HTTP 400 `BadRequestError`, request rejected |
| `max-num-seqs` | how many requests run concurrently | extra requests queue |
| `gpu-memory-utilization` | fraction of device memory the engine may use | — |
| `max-num-batched_tokens` | prefill tokens per scheduler step | warning only |

`max-model-len` is a **per-request** budget, not a batch or rate limit. It is
the ceiling on the context window, and it applies to the *sum* of prompt and
generated tokens — a long prompt leaves less room for the answer.

The engine rejects over-long requests rather than truncating them. The error
quotes both numbers, which makes it a precise probe:

```
This model's maximum context length is 8192 tokens. However, your request
has 20008 input tokens. Please reduce the length of the input messages.
```

## Read the effective values from the startup log

vLLM logs the resolved configuration on boot:

```
non-default args: {... 'max_model_len': 8192, 'gpu_memory_utilization': 0.5,
                     'max_num_batched_tokens': 131072, 'max_num_seqs': 4}
```

Use this to confirm the mounted config actually took effect — a config mounted
from the wrong path silently falls back to defaults.

## KV cache sizing decides real concurrency

The engine reserves KV cache from whatever memory is left after weights and
activations, then reports what that buys:

```
Available KV cache memory: 6.23 GiB
GPU KV cache size: 362,736 tokens
Maximum concurrency for 8,192 tokens per request: 44.28x
```

The "Maximum concurrency" line is the number that matters: it is how many
**full-length** requests the KV cache could hold. When that is far above
`max-num-seqs`, `max-model-len` is not the memory constraint — `max-num-seqs`
is. Raising `max-model-len` in that situation does not increase VRAM use.

## The interactions that bite

- **A service-level `max_tokens` must fit inside `max-model-len`.** The
  context budget covers the answer, not just the input. A feature that asks
  the model for 8000 output tokens needs `max-model-len` comfortably above
  8000, otherwise that feature's requests are rejected even though ordinary
  short requests succeed.
- **`max_num_batched_tokens` defaults far above `max_num_seqs *
  max_model_len`** and the engine logs a warning about it. It is not fatal
  (chunked prefill still works) but it appears on every boot, so set it
  deliberately or expect the noise.
- **The model's own `max_position_embeddings` is the hard ceiling.** The
  config can only lower it. Check the model's `config.json` before choosing a
  value.

## Probing the limit

The vLLM port is internal to the compose network, so probe it from inside the
container rather than from the host:

```bash
docker exec <vlm-container> python -c "
import json, urllib.request
body = {'messages': [{'role': 'user', 'content': 'x' * 40000}], 'max_tokens': 50}
r = urllib.request.Request('http://127.0.0.1:8080/v1/chat/completions',
    data=json.dumps(body).encode(),
    headers={'Content-Type': 'application/json'}, method='POST')
try:
    urllib.request.urlopen(r, timeout=180)
except urllib.error.HTTPError as e:
    print(e.code, e.read().decode()[:400])
"
```

A 400 quoting "maximum context length is N tokens" confirms both that the
limit is enforced and that N is the configured value.
