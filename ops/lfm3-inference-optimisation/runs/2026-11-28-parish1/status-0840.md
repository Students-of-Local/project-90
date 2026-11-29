# Status Checkpoint — 2026-11-28 08:40 ET

## `date`
```text
Sat Nov 28 08:41:20 AM EST 2026
```

## `parish-llm.service`
- `is-active`: `inactive`
```text
○ parish-llm.service - Qwen3.8-27B on the V100S eGPU and RTX 4080 (llama.cpp, port 8080, loopback and tailnet)
     Loaded: loaded (/home/baney75/.config/systemd/user/parish-llm.service; enabled; preset: enabled)
     Active: inactive (dead) since Sat 2026-11-28 08:22:52 EST; 18min ago
   Duration: 9h 22min 3.791s
 Invocation: 334d7b5145c243a8b2556def1ec73fce
    Process: 295020 ExecStart=/home/baney75/.local/bin/parish-llm-serve (code=exited, status=0/SUCCESS)
   Main PID: 295020 (code=exited, status=0/SUCCESS)
   Mem peak: 16.2G (swap: 2.2G)
        CPU: 7h 50min 5.295s
```

## `systemctl --user list-units 'p90-*' 'theon*' --all --no-pager`
```text
0 loaded units listed.
```

## `ps` (llama / hf download / p90, truncated to 300 chars)
```text
1784208       18:12 /home/baney75/opt/ollama/lib/ollama/llama-server --model /home/baney75/.ollama/models/blobs/sha256-3e4cb14174460404e7a233e531675303b2fbf7749c02f91864fe311ab6344e4f --port 40087 --host 127.0.0.1 --no-webui --offline -c 32768 -np 1 --log-verbosity 4 --no-log-prefix --no-log-timesta
1789559       17:06 bash -c mkdir -p ~/models/liquid && (   HF_HUB_DISABLE_TELEMETRY=1 uvx --from huggingface_hub hf download LiquidAI/LFM3-1.7B-GGUF ...
1789564       17:06 uv tool uvx --from huggingface_hub hf download LiquidAI/LFM2.5-8B-A1B-GGUF LFM2.5-8B-A1B-Q4_K_M.gguf --local-dir /home/baney75/models/liquid
1789565       17:06 uv tool uvx --from huggingface_hub hf download LiquidAI/LFM2.5-24B-A2B-GGUF LFM2.5-24B-A2B-Q4_K_M.gguf --local-dir /home/baney75/models/liquid
1860068       09:08 /home/baney75/opt/ollama/lib/ollama/llama-server --model /home/baney75/.ollama/models/blobs/sha256-183715c435899236895da3869489cc30ac241476b4971a20285b1a462818a5b4 --port 34975 --host 127.0.0.1 --no-webui --offline -c 32768 -np 1 --log-verbosity 4 --no-log-prefix --no-log-timesta
1865240       09:05 /home/baney75/opt/ollama/lib/ollama/llama-server --model /home/baney75/.ollama/models/blobs/sha256-4923ec14f06b968b74d663e5949867d2d9c3bf13a20b8be1a9f9af39989b2bb0 --port 44655 --host 127.0.0.1 --no-webui --offline -c 12288 -np 1 --log-verbosity 4 --no-log-prefix --no-log-timesta
1946708       05:34 /home/baney75/opt/ollama/lib/ollama/llama-server --model /home/baney75/.ollama/models/blobs/sha256-3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4 --port 46125 --host 127.0.0.1 --no-webui --offline -c 12288 -np 1 --log-verbosity 4 --no-log-prefix --no-log-timesta
1957502       05:27 /home/baney75/.local/opt/llama.cpp-b12823/llama-server -m /home/baney75/.ollama/models/blobs/sha256-3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4 --host 127.0.0.1 --port 18090 -c 8192 -np 1 -ngl 99 --jinja
2127003       00:11 /usr/bin/python3 -m p90 e2e conventional-commit --n 100 --pipeline code_plus_model --endpoint http://127.0.0.1:18090
```

## `nvidia-smi` (GPU + compute apps)
```csv
index, name, memory.used [MiB], memory.free [MiB], utilization.gpu [%]
0, NVIDIA GeForce RTX 4080 Laptop GPU, 2051 MiB, 9824 MiB, 11 %
1, Tesla V100S-PCIE-32GB, 17803 MiB, 14692 MiB, 98 %
```
```csv
pid, process_name, used_gpu_memory [MiB]
1780, /home/baney75/.local/opt/llama.cpp-b12359/ggml-rpc-server, 186 MiB
1781, /home/baney75/.local/opt/llama.cpp-b12359/ggml-rpc-server, 186 MiB
2021, /home/baney75/.local/share/hildegard/python/bin/python, 186 MiB
1957502, /home/baney75/.local/opt/llama.cpp-b12823/llama-server, 1444 MiB
2021, /home/baney75/.local/share/hildegard/python/bin/python, 308 MiB
1784208, /home/baney75/opt/ollama/lib/ollama/llama-server, 7642 MiB
1860068, /home/baney75/opt/ollama/lib/ollama/llama-server, 2438 MiB
1865240, /home/baney75/opt/ollama/lib/ollama/llama-server, 5634 MiB
1946708, /home/baney75/opt/ollama/lib/ollama/llama-server, 1762 MiB
```

## `ollama ps`
```text
NAME                                        ID              SIZE      PROCESSOR    CONTEXT    RUNNER      UNTIL
qwen3:4b                                    359d7dd4bcda    7.6 GB    100% GPU     32768      llamacpp    9 minutes from now
hf.co/LiquidAI/LFM2.5-8B-A1B-GGUF:Q4_K_M    0752bae3eacc    5.4 GB    100% GPU     12288      llamacpp    9 minutes from now
hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M        6adbd51f10db    1.3 GB    100% GPU     12288      llamacpp    7 minutes from now
qwen2.5:1.5b                                65ec06548149    2.1 GB    100% GPU     32768      llamacpp    6 minutes from now
```
(Note: `qwen3:4b` and `qwen2.5:1.5b` were unloaded at 08:22 ET via `ollama stop`, and reloaded on demand by other local services.)

## `ls -lh ~/models/liquid/*.gguf`
```text
-rw-r--r-- 1 baney75 baney75  612M Nov 28 08:36 /home/baney75/models/liquid/LFM3-1.7B-DSpark-F16.gguf
-rw-r--r-- 1 baney75 baney75  3.3G Nov 28 08:39 /home/baney75/models/liquid/LFM3-1.7B-F16.gguf
-rw-r--r-- 1 baney75 baney75  1.1G Nov 28 08:35 /home/baney75/models/liquid/LFM3-1.7B-Q4_K_M.gguf
-rw-r--r-- 1 baney75 baney75  1.8G Nov 28 08:36 /home/baney75/models/liquid/LFM3-1.7B-Q8_0.gguf
-rw-r--r-- 1 baney75 baney75 1001M Nov 28 08:30 /home/baney75/models/liquid/LFM3-1.7B-QAD-Q4_0.gguf
```
(All 5 student + DSpark GGUFs finished downloading; `LFM2.5-8B-A1B` and `LFM2.5-24B-A2B` comparators are still downloading in the background.)

## `git log --oneline -8` & `git status -sb`
```text
ca83460 (HEAD -> p90/inference-opt-2026-11-28) feat(p90): pass enable_thinking on openai backend, capture raw_responses, add --save-tag/--provenance-json
d504df8 ops(lfm3): capture parish1 before baseline and stop Qwen services
a584b94 ops(lfm3): add provenance, concurrent P90 HTTP load tester, and sweep runner
8ec94d3 ops(lfm3): upgrade inference-optimisation skill v2 and hybrid-KV ceiling calculator
895eac4 (t3/817882fb) feat(registry,site): scale catalog to 1,010 P-vs-NP tasks across 52 domains + live counter refresh
f96a6ac (main) feat(site): add zero-flash system dark mode and theme toggle
534b1a7 feat(registry): expand canonical P-vs-NP task catalog to 473 tasks across 26 domains
1ed35bf feat(site): uncluttered web-design-bar redesign and CI scoreboard fix
```
`## p90/inference-opt-2026-11-28`
