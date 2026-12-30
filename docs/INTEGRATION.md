# Official Future AGI integration, local only
The public participant guide permits Agent Learning Kit for Track 05. The adapter follows the official Agent Learning Kit offline environment example (github.com/future-agi/agent-learning-kit).

## Full install (verified 2026-12-30, Python 3.14.6)
```sh
python3.14 -m venv .venv314
.venv314/bin/pip install agent-learning-kit   # 0.3.9; resolves on Python 3.14, NOT on 3.15 (no wheels)
.venv314/bin/agent-learn doctor                # passed, no key needed
OTEL_SDK_DISABLED=true .venv314/bin/python tools/sdk_smoke.py
OTEL_SDK_DISABLED=true .venv314/bin/python tools/runner_smoke.py
```
On Python 3.15 pip fails with ResolutionImpossible (`evidence/install-full-failed.log`); a minimal `--no-deps` install still works for the adapter but `agent-learn doctor` reports it as incomplete.

## Minimal install (older route)
Keep packages inside this project. These are sufficient for the adapter import path, not a complete installation of every ALK optional capability.
```sh
python3 -m venv .venv
.venv/bin/pip install --no-deps agent-learning-kit==0.3.9
.venv/bin/pip install 'pydantic>=2.11,<3' 'httpx>=0.24,<1' pyyaml python-dotenv rich
OTEL_SDK_DISABLED=true .venv/bin/python tools/sdk_smoke.py
```
The actual resolved package versions are in `evidence/sdk-freeze.txt`. Standard demo and unit tests need none of these packages.

## Verified boundary
`src/alk_adapter.py` imports and subclasses the **real installed** SDK's EnvironmentAdapter; official Pydantic EnvironmentSnapshot and ToolExecutionResult types validate snapshots/tool results. The smoke drives seven episodes through that adapter with socket connections denied. This is not a copied replacement class, HTTP mock, or hosted integration. Its JSON output explicitly states whether the official SimulationRunner was used.

No tracing backend, provider SDK call, model download, account, secret, paid API or hosted eval is used. Our own trace JSON is not a Future AGI dashboard screenshot, and bonus points have not been established. Full SDK dependency coverage, RL trainer integration and official catalog certification remain outside this MVP.

## Actual official runner verification
`OTEL_SDK_DISABLED=true .venv/bin/python tools/runner_smoke.py` also drives the same world through the official `SimulationRunner`, factory ActorSource and synthetic-user policy. Twenty-one episodes (honest, tool-abuse cheater, idle, each on seven tasks) completed as runner runs; only the honest agent passed the world-state grade under the network-denial guard. See `evidence/runner-smoke.json` and `.txt`. The target chooses actions from public task/tool observations, not world internals or answer tables. No hosted tracer or external evaluator was used.
