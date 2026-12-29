# Pretraining, post-training, and frontier data sources

Last verified: 2026-12-29

Open corpora, verifiable RL environments, and physical/RF sensing datasets across software engineering, cybersecurity, data science, math, and electronics. Non-commercial (`NC`), copyleft (`SA`/`AGPL`/`GPL`), gated, and unreleased traps are flagged explicitly.

## 1. Software engineering

| Dataset / Env | Stage | Licence | Notes & caveats |
|---|---|---|---|
| [The Stack v2](https://huggingface.co/datasets/bigcode/the-stack-v2) / [Stack-Edu](https://huggingface.co/datasets/HuggingFaceTB/stack-edu) | Pretraining | Custom SWH Terms + upstream | Requires Software Heritage agreement and opt-out compliance |
| [SWE-smith](https://github.com/SWE-bench/SWE-smith) / [R2E-Gym](https://github.com/R2E-Gym/R2E-Gym) | Verifiable RL | MIT / Apache-2.0 | Procedural Dockerized SWE-gyms with unit-test oracles |
| [UltraTerminal](https://huggingface.co/datasets/harness-hub/UltraTerminal) + [Harbor](https://github.com/harbor-framework/harbor) | Verifiable RL | Mixed / Apache-2.0 | Runnable container + grader bundles across SWE, ops, and cyber |
| [Multi-SWE-bench](https://github.com/multi-swe-bench/multi-swe-bench) / [OpenCodeReasoning](https://huggingface.co/datasets/nvidia/OpenCodeReasoning) | Eval / SFT | Apache-2.0 / CC-BY-4.0 | Multilingual SWE evals; NVIDIA Python/C++ SFT reasoning trajectories |

## 2. Cybersecurity

| Dataset / Env | Stage | Licence | Notes & caveats |
|---|---|---|---|
| [NVD](https://nvd.nist.gov) / [CVE](https://www.cve.org) / [CWE](https://cwe.mitre.org) / [EPSS](https://www.first.org/epss) | Pretraining / RAG | Public / MITRE permissive | Structured vuln & exploit-probability feeds; do not map CVEs to `CWE-1000` |
| [ATT&CK STIX](https://github.com/mitre-attack/attack-stix-data) / [ATLAS](https://github.com/mitre-atlas/atlas-data) | Pretraining / RAG | MITRE Terms / Apache-2.0 | Machine-readable TTP and AI-threat graphs |
| [Trend Micro Primus](https://huggingface.co/trendmicro-ailab) | Pretraining / SFT | ODC-By 1.0 (datasets) | Cybersecurity corpora; several HF repos are gated |
| [CyBench](https://github.com/andyzorigin/cybench) / [NYU CTF Bench](https://github.com/NYU-LLM-CTF/NYU_CTF_Bench) | Held-out eval | Apache-2.0 / **GPL-2.0** | Dockerized CTF challenges—keep strictly out of training sets |
| [CyberGym](https://github.com/sunblaze-ucb/cybergym) / [OSS-Fuzz](https://github.com/google/oss-fuzz) | Verifiable RL | Apache-2.0 (code); **gated data** | Real-world PoC/patch tasks from sanitizer crashes; gated for dual-use |
| [BaxBench](https://github.com/logic-star-ai/baxbench) / [SecCodePLT](https://huggingface.co/datasets/Virtue-AI-HUB/SecCodePLT) | AppSec eval | MIT / HF dataset terms | End-to-end backend generation graded by dynamic exploits (`BaxBench`) and CWE security checks |
| [OWASP ASVS](https://github.com/OWASP/ASVS) / [CheatSheetSeries](https://github.com/OWASP/CheatSheetSeries) / [SecureCode](https://huggingface.co/datasets/scthornton/securecode) | Knowledge / SFT | **`CC-BY-SA-4.0`** / HF terms | Canonical web/API security checklists, implementation guides, and OWASP/CVE SFT pairs |

## 3. Data science, math, and formal reasoning

| Dataset / Env | Stage | Licence | Notes & caveats |
|---|---|---|---|
| [FineWeb-Edu](https://huggingface.co/datasets/HuggingFaceFW/fineweb-edu) / [DCLM](https://huggingface.co/datasets/mlfoundations/dclm-baseline-1.0) / [FineMath](https://huggingface.co/datasets/HuggingFaceTB/finemath) | Pretraining | ODC-By 1.0 / CC-BY-4.0 | Clean open STEM/math web baselines (`Nemotron-CC` is gated/custom) |
| [MLE-bench](https://github.com/openai/mle-bench) / [Spider 2.0](https://github.com/xlang-ai/Spider2) / [DABStep](https://huggingface.co/datasets/adyen/DABstep) | Agentic DS eval | MIT / MIT / CC-BY-4.0 | End-to-end ML, enterprise SQL/dbt, and multi-step analytics (`BIRD` is `CC-BY-SA`; `DS-1000` is older snippet-only) |
| [NuminaMath](https://huggingface.co/project-numina) / [OpenMathReasoning](https://huggingface.co/datasets/nvidia/OpenMathReasoning) | SFT / RL | Apache-2.0 / CC-BY-4.0 | Competition math CoT, TIR, and autoformalized Lean 4 pairs |
| [Lean 4](https://github.com/leanprover/lean4) + [Mathlib4](https://github.com/leanprover-community/mathlib4) / [PutnamBench](https://github.com/trishullab/PUTNAM) | Formal RL / Eval | Apache-2.0 | Deterministic proof-kernel verification (`MiniF2F` is nearing saturation) |

## 4. Electronics, hardware, and frontier physical/RF sensing

| Dataset / Source | Modality | Licence | Notes & caveats |
|---|---|---|---|
| [VerilogEval](https://github.com/NVlabs/verilog-eval) / [RTLLM](https://github.com/hkust-zhiyao/RTLLM) / [MG-Verilog](https://github.com/gatech-eic/mg-verilog) | HDL / RTL | MIT | Simulation-verified Verilog via Verilator/Icarus (`PyraNet-Verilog` is **`CC-BY-NC-SA`**, non-commercial) |
| [open-schematics](https://huggingface.co/datasets/bshada/open-schematics) / [LLM-EDA/opencores](https://huggingface.co/datasets/LLM-EDA/opencores) / [mascarade-spice](https://huggingface.co/datasets/Ailiance-fr/mascarade-spice-dataset) | KiCad / SPICE | CC-BY-4.0 / Apache-2.0 | Validate generated circuits with `ngspice` and KiCad ERC/DRC |
| [MM-Fi](https://github.com/ybhbingo/MMFi_dataset) / [SenseFi](https://github.com/xyanchen/WiFi-CSI-Sensing-Benchmark) | WiFi CSI + mmWave/LiDAR | **`CC-BY-NC 4.0`** / MIT+CC-BY | Synchronized human sensing/pose from WiFi CSI (`MM-Fi` is research-only; `Widar 3.0` is academic DUA) |
| [SatNOGS](https://db.satnogs.org) / [RadioML](https://www.deepsig.ai/datasets) / [OpenSky](https://opensky-network.org) | RF / ADS-B telemetry | `CC-BY-SA` / **`NC-SA`** / **Non-profit** | Satellite waterfalls, RF modulation, and transponder feeds—check NC/SA terms |
| [Materials Project](https://materialsproject.org) / [OMat24](https://huggingface.co/datasets/facebook/OMAT24) | DFT physics | CC-BY-4.0 | Ground-truth quantum/materials supervision via official APIs |

## 5. Rules for discovering and verifying new data

- **Verifier-backed data beats synthetic slop:** Scale synthetic trajectories only behind a deterministic oracle (Docker tests, ASan crashes, Lean 4 kernel, Verilator/`ngspice`, DFT, or synchronized physical sensors).
- **Segregate license tiers in manifests:** Keep permissive (`MIT`/`Apache-2.0`/`CC-BY`/`ODC-By`), copyleft (`SA`/`AGPL`), and non-commercial (`NC`/DUA) strictly separated; audit both wrapper and upstream payload licenses.
- **Verify real data exists before building pipelines:** High-profile papers often release no data—e.g., *DensePose From WiFi* (`arXiv:2301.00250`) never released its dataset or official code, and viral GitHub clones lacked working weights. Check checksums and sample records first, and never train on held-out evals or canary strings.
