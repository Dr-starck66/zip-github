# ASTRA MOTION TRANSFER Ω — Oli research benchmark

Public scientific reproducibility release — 5 December 2026.

This branch is an isolated publication of the 36-file audited benchmark package, not the private ASTRA repository. Download [astra-motion-transfer-oli.zip](astra-motion-transfer-oli.zip) and extract it. It contains the benchmark source, protocols, raw GMR baseline, supported GMR and ASTRA comparisons, archived outcomes, and negative results. No third-party motion binaries, robot meshes, credentials or unrelated ASTRA engines are bundled.

## Reproduce from a fresh environment

Linux x86_64, Python 3.13, Git, and internet access to public dependencies. No robot connection.

```bash
sha256sum -c SHA256SUMS
unzip astra-motion-transfer-oli.zip -d oli-benchmark
cd oli-benchmark
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install --no-cache-dir -r paired_audit/requirements.txt nodejs-wheel==24.19.0
node --version
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python paired_audit/reproduce_independent.py holdout --root /tmp/astra-oli-inputs --output /tmp/astra-oli-holdout
```

Use a new empty input directory for the first run; Node must report v24.19.0. Allow the simulations to finish. Use multisession in place of holdout for the larger archived study. Compare reports against evidence/holdout/gain_1.5/report.json and evidence/holdout/gain_1.25/report.json, matching clip and method, completion, joint angle/speed exceedance sample counts, and failure-penalized arm/orientation error (absolute tolerance 1e-6 degrees).

## Evidence and limitations

A fresh internal Deepnote run completed successfully on 2026-12-05. All 16 holdout simulations matched archived arm and orientation metrics exactly (0° maximum deviation), including completion and joint-limit sample counts. See CLEAN_REPLAY_RECEIPT.json. This does not establish superiority on all gestures, physical safety, or independent external replication. Historical negative results remain in the archive. Later V4 safety work is outside this frozen package.

## Provenance and rights

See THIRD_PARTY.md and pinned source references inside the archive. LimX model Apache-2.0, LimX GMR MIT; applicable third-party terms remain in force. ASTRA source is published for review; no additional software license is granted. Contact the author for further permissions. This benchmark is for offline civilian research only, not hardware deployment. No real-robot operation is authorized.
