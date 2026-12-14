# Site readiness checklist for offline evaluation

Use this checklist when a hospital or research site is asked to run OpenMed
for an offline evaluation. It collects the prerequisites that are otherwise
spread across the install, offline-mode, and evaluation pages. Work through
it on the machine that will run the evaluation, before the evaluation window.

## 1. Supported Python

- [ ] CPython 3.11.5 or newer is installed. This is the `requires-python`
      floor in `pyproject.toml`; older interpreters cannot install the
      package.

```bash
python --version
```

## 2. Install OpenMed

- [ ] OpenMed and its Hugging Face runtime are installed from the site's
      approved package index:

```bash
python -m pip install "openmed[cli,hf]"
```

- [ ] Sites that take part in federated rounds also install the
      experimental private-learning extra:

```bash
python -m pip install "openmed[federated]"
```

A machine with no network access at all can install from a kit built on a
connected machine and checked again after transfer:

```bash
openmed airgap bundle ./openmed-airgap
openmed airgap verify ./openmed-airgap
```

See [Offline and air-gapped installation](../offline-install.md). For package
mirrors and proxies, see
[Low-bandwidth, mirror, and proxy installation](../low-bandwidth-install.md).

## 3. Download models before going offline

- [ ] Check the download size of each model against the disk budget. This
      reads local metadata only:

```bash
openmed models size disease_detection_tiny
```

- [ ] With the offline variables unset, warm the Hugging Face cache during
      an approved network window. Rerunning it is safe; cached files are
      reused.

```bash
unset OPENMED_OFFLINE HF_HUB_OFFLINE TRANSFORMERS_OFFLINE HF_DATASETS_OFFLINE
python -c "from openmed import prefetch_model; print(prefetch_model('disease_detection_tiny'))"
```

Use the same `HF_HOME` for the download and for the offline run.

## 4. Turn on offline mode

| Variable | Set by | Effect |
|---|---|---|
| `OPENMED_OFFLINE` | The operator | Enables OpenMed's local-only mode and its outbound socket guard. |
| `HF_HUB_OFFLINE` | OpenMed, when `OPENMED_OFFLINE` is on | `huggingface_hub` reads from the cache only. |
| `TRANSFORMERS_OFFLINE` | OpenMed, when `OPENMED_OFFLINE` is on | Transformers loads cached files only. |
| `HF_DATASETS_OFFLINE` | OpenMed, when `OPENMED_OFFLINE` is on | Datasets reads from the cache only. |

- [ ] `OPENMED_OFFLINE=1` is exported in the environment that launches the
      evaluation. When OpenMed builds its configuration in local-only mode
      it sets the three Hugging Face variables to `1` itself; exporting them
      as well is harmless.

```bash
export OPENMED_OFFLINE=1
```

A model that is missing from the cache now fails with an error instead of
being downloaded.

## 5. Run `openmed doctor`

- [ ] Run the local diagnostic and keep the JSON report with the site's
      evaluation records:

```bash
openmed doctor
openmed doctor --json
```

It performs no network request. Confirm that `openmed_offline` reports
enabled, `hf_cache` points at the warmed cache, and the proxy and Hub
endpoint lines match the site's network configuration.

## 6. Commit the holdout

- [ ] Before any submission is inspected, publish a digest-only commitment
      of the case, label, template and randomization manifests with
      `commit_holdout_manifests`, as described in
      [Sealed holdout commitments](../evaluation/holdout-commitments.md).
      Keep the private manifests at the site.
- [ ] For federated evaluation, review the
      [federated update metadata](federated-update-metadata.md) contract and
      [sealed evaluation at independent sites](../evaluation/sealed-federated-evaluation.md).

## 7. Disk and memory

- [ ] Free disk covers the sum reported by `openmed models size` for every
      model, plus the evaluation data and output directory. The default
      air-gap kit is capped at 900,000,000 bytes.
- [ ] `openmed doctor` reports `low_resource_memory` with the effective
      physical or cgroup-limited RAM and warns below 4 GiB. Below 8 GiB, set
      `OPENMED_PROFILE=low_resource`; see the
      [low-resource benchmark](../benchmarks/low-resource.md).
