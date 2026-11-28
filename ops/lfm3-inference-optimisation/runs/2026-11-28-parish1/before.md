# Parish1 "Before" Baseline & Qwen Teardown (2026-11-28)

Captured prior to stopping `parish-llm.service` and unloading Ollama Qwen models.

## 1. Before State

### `nvidia-smi --query-gpu=index,name,driver_version,memory.used,memory.total,utilization.gpu --format=csv`
```csv
index, name, driver_version, memory.used [MiB], memory.total [MiB], utilization.gpu [%]
0, NVIDIA GeForce RTX 4080 Laptop GPU, 580.178.04, 823 MiB, 12282 MiB, 0 %
1, Tesla V100S-PCIE-32GB, 580.178.04, 18185 MiB, 32768 MiB, 97 %
```

### `nvidia-smi` (full)
```text
Sat Nov 28 08:21:09 2026
+-----------------------------------------------------------------------------------------+
| NVIDIA-SMI 580.178.04             Driver Version: 580.178.04     CUDA Version: 13.0     |
+-----------------------------------------+------------------------+----------------------+
| GPU  Name                 Persistence-M | Bus-Id          Disp.A | Volatile Uncorr. ECC |
| Fan  Temp   Perf          Pwr:Usage/Cap |           Memory-Usage | GPU-Util  Compute M. |
|=========================================+========================+======================|
|   0  NVIDIA GeForce RTX 4080 ...    Off |   00000000:01:00.0 Off |                  N/A |
| N/A   68C    P8             13W /   80W |     823MiB /  12282MiB |      0%      Default |
+-----------------------------------------+------------------------+----------------------+
|   1  Tesla V100S-PCIE-32GB          On  |   00000000:0C:00.0 Off |                    0 |
| N/A   73C    P0            149W /  150W |   18185MiB /  32768MiB |     97%      Default |
+-----------------------------------------+------------------------+----------------------+

Processes:
  GPU 0: 1780 ggml-rpc-server (186 MiB), 1781 ggml-rpc-server (186 MiB),
         2021 hildegard/python (186 MiB), 295020 llama.cpp-b12823/llama-server (214 MiB, sleeping idle)
  GPU 1: 2021 hildegard/python (308 MiB), 295020 llama.cpp-b12823/llama-server (396 MiB, sleeping idle),
         1691904 ollama/llama-server (5638 MiB), 1714844 ollama/llama-server (2438 MiB),
         1742223 ollama/llama-server (7640 MiB), 1769022 ollama/llama-server (1746 MiB)
```

### System RAM (`free -h`)
- Total: `31 GiB`, Used: `19 GiB`, Available: `11 GiB` (Swap: `11 GiB / 62 GiB`)

### `parish-llm.service` (before stopping)
- **Unit:** `parish-llm.service` (`/home/baney75/.config/systemd/user/parish-llm.service`, `enabled`)
- **Active:** `active (running)` since Fri 2026-11-27 23:00:47 EST (Main PID `295020`, sleeping idle via `--sleep-idle-seconds 600`)
- **ExecStart:** `%h/.local/bin/parish-llm-serve` (runs `$HOME/.local/opt/llama.cpp-b12823/llama-server --host "$HOSTS" --port 8080 ...`)
- **Args file path:** `/home/baney75/.config/parish-llm/qwen38-27b.args`
- **Restore command:** `systemctl --user start parish-llm.service`

#### `systemctl --user cat parish-llm.service`
```ini
[Unit]
Description=Qwen3.8-27B on the V100S eGPU and RTX 4080 (llama.cpp, port 8080, loopback and tailnet)
After=network-online.target

[Service]
Environment=LOCAL_STUDIO_FLEET_OWNER=parish-llm
ExecStart=%h/.local/bin/parish-llm-serve
Restart=on-failure
RestartSec=30
TimeoutStopSec=60
KillMode=mixed

[Install]
WantedBy=default.target
```

#### `~/.config/parish-llm/qwen38-27b.args` (no secrets present)
```text
-m /srv/magnus-data/models/llm/qwen3.8-27b-rvn-heretic/RVN-Q6_K-multilingual-mtp.gguf
--alias qwen3.8-27b,qwen3.8-27b-abliterated
-dev CUDA1,CUDA0
-ts 12,1
-sm layer
-ngl 999
-fa on
-c 262144
-np 2
-kvu
-ctk q8_0
-ctv q8_0
-b 4096
-ub 2048
--poll 100
--spec-type draft-mtp
--spec-draft-n-max 2
--cache-ram 4096
--sleep-idle-seconds 600
--jinja
--metrics
--no-mmproj
--temp 0.6
--top-p 0.95
--top-k 20
--min-p 0.0
```

### `ollama ps` (before unload)
```text
NAME                                        ID              SIZE      PROCESSOR    CONTEXT    RUNNER      UNTIL
qwen3:4b                                    359d7dd4bcda    7.6 GB    100% GPU     32768      llamacpp    9 minutes from now
qwen2.5:1.5b                                65ec06548149    2.1 GB    100% GPU     32768      llamacpp    4 minutes from now
hf.co/LiquidAI/LFM2.5-8B-A1B-GGUF:Q4_K_M    0752bae3eacc    5.4 GB    100% GPU     12288      llamacpp    4 minutes from now
```

### `ollama list`
```text
NAME                                                   ID              SIZE      MODIFIED
artex-qwen3-14b-abliterated-q5:latest                  0a611ebba2a7    10 GB     14 hours ago
hf.co/RootMonsteR/Qwen3-14B-Abliterated-GGUF:Q5_K_M    baa427965cac    10 GB     14 hours ago
artex-emergency-cpu:latest                             84cbcecff82f    986 MB    9 days ago
hf.co/RootMonsteR/Qwen3-14B-Abliterated-GGUF:Q4_K_M    907ed282709d    9.0 GB    10 days ago
hf.co/LiquidAI/LFM2.5-24B-A2B-GGUF:Q4_K_M              4423b270881b    14 GB     11 days ago
hf.co/LiquidAI/LFM2.5-8B-A1B-GGUF:Q4_K_M               0752bae3eacc    5.2 GB    11 days ago
hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M                   6adbd51f10db    1.1 GB    11 days ago
qwen2.5:1.5b                                           65ec06548149    986 MB    3 weeks ago
qwen3:4b                                               359d7dd4bcda    2.5 GB    3 weeks ago
```

### Running User Services (names only)
`artex-llama-rpc-tailscale.service`, `artex-llama-rpc.service`, `artex-m5-gateway.service`, `artex.service`, `at-spi-dbus-bus.service`, `bfleet-egress-peer.service`, `bookmark-sync-webdav.service`, `bt-agent.service`, `claude-remote-control.service`, `cloister1-speaker-tunnel.service`, `cloister1-stt.service`, `cloister1-tts.service`, `csi-sensor.service`, `dbus-:1.41-org.a11y.atspi.Registry@0.service`, `dbus-broker.service`, `egpu-thermal.service`, `gantrel-track1-evolve.service`, `gnome-keyring-daemon.service`, `grok-bot.service`, `gvfs-daemon.service`, `gvfs-metadata.service`, `gvfs-mtp-volume-monitor.service`, `gvfs-udisks2-volume-monitor.service`, `helives-audio.service`, `hildegard.service`, `lastbook-model-router.service`, `lastbook-model-tunnel.service`, `lastbook-server.service`, `life-study.service`, `local-studio-controller.service`, `magnus-location.service`, `magnus-proton-bridge.service`, `ollama.service`, `omarchohard-native-prewarm.service`, `omarchy-fcitx5.service`, `omarchy-sleep-lock.service`, `omarchy-tailscale-receive.service`, `owed.service`, `parish-llm.service`, `parish-media-studio.service`, `pipewire-pulse.service`, `pipewire.service`, `polymarket-go.service`, `theon-c5-web-q3.service`, `wayland-session-bindpid@1579.service`, `wayland-wm-app-daemon.service`, `wayland-wm@hyprland.desktop.service`, `wireplumber.service`, `xdg-desktop-portal-gtk.service`, `xdg-desktop-portal-hyprland.service`, `xdg-desktop-portal.service`, `xdg-document-portal.service`, `xdg-permission-store.service`

---

## 2. "Before" Ollama `LFM3-1.7B` Speed Baseline

Endpoint: `http://127.0.0.1:11434/api/generate`, model: `hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M`, `options: {"seed": 42, "temperature": 0, "num_predict": 320}`, `think: false`. Raw JSON saved in `before_ollama_baseline.json`.

> **Perturbation note:** `theon-c5-web-q3.service` and `gantrel-track1-evolve.service` were active against Ollama during capture (V100S utilization ~97%), adding queueing wait to wall time and competing for V100S compute/bandwidth.

| Run | Prompt Tokens | Prompt Eval (tok/s) | Eval Tokens | Decode (tok/s) | Wall (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 55 | 795.28 | 320 | 73.14 | 15.730 |
| 2 | 55 | 832.30 | 320 | 72.48 | 25.419 |
| 3 | 55 | 823.28 | 320 | 72.74 | 24.603 |
| **Median** | **55** | **823.28** | **320** | **72.74** | **24.603** |

---

## 3. Teardown Actions & After State

- Executed `systemctl --user stop parish-llm.service`: confirmed `is-active = inactive`, `is-enabled = enabled` (NOT disabled, unit & args untouched).
- Executed `ollama stop qwen3:4b` and `ollama stop qwen2.5:1.5b` (unload only; never `ollama rm`; left `hf.co/LiquidAI/LFM2.5-8B-A1B-GGUF:Q4_K_M` untouched for Theon/Gantrel).
- **Restore command:** `systemctl --user start parish-llm.service`

### `nvidia-smi` immediately after teardown
```csv
index, name, driver_version, memory.used [MiB], memory.total [MiB], utilization.gpu [%]
0, NVIDIA GeForce RTX 4080 Laptop GPU, 580.178.04, 602 MiB, 12282 MiB, 5 %
1, Tesla V100S-PCIE-32GB, 580.178.04, 13605 MiB, 32768 MiB, 93 %
```
(GPU 0 dropped from 823 MiB to 602 MiB; GPU 1 dropped from 18,185 MiB to 13,605 MiB while `qwen3:4b` was still draining its active Theon request.)
