# Patches for the latest-mainline kernel workflow

These 11 patches are verbatim copies of the ones currently listed in
`nura/pmaports` `device/testing/linux-postmarketos-qcom-msm89x7/APKBUILD`
(fork `v7.1.3-r1`), kept here so `.github/workflows/build-latest-kernel.yml`
can build the same pmOS image on the latest `torvalds/linux` instead.
`pmaports` remains the source of truth: after editing a patch there, sync it:

```sh
cp ~/pmaports/device/testing/linux-postmarketos-qcom-msm89x7/00*.patch \
   moto-g5s-pmos/patches/latest-kernel/
```

(adjust paths to your clone). New patches go here too, numbered in apply
order; the workflow applies them sorted (`0001-`, `0002-`, ...) and needs
no workflow edit to pick up a new file.

## Patch lifecycle: when a patch lands upstream, delete it here

1. Run the workflow (default `patch_mode=strict`). The pre-flight step
   (`scripts/check-patches.sh`) tries every patch against the fetched
   tarball and reports per patch:
   - `APPLIES` — still needed, still applies.
   - `ALREADY-UPSTREAM` — reverse-applies cleanly, i.e. the change is
     already in the tree. **Delete the file from this directory** and
     re-run to confirm the build stays green without it.
   - `FAIL` — context drift or a missing prerequisite from the
     msm89x7-mainline fork (see below). Rebase the patch, or add the
     missing prerequisite as its own patch earlier in the series.
2. In `patch_mode=report` the workflow skips `FAIL`/`ALREADY-UPSTREAM`
   patches and builds anyway — useful for seeing how far the build gets,
   but the resulting image is **not flashable as a Moto G5S image** if a
   DTS patch was skipped (the workflow warns and checks for the montana
   DTB; in strict mode a missing DTB fails the job).

## Known gap: this stack does not (yet) make mainline boot montana

Verified locally against mainline 7.4.0 (`git apply --check` via
`scripts/check-patches.sh`): only `0002-...smsm...` applies cleanly;
`0005-...cpuidle-psci...` reverse-applies, i.e. it has already landed
upstream in 7.4 (delete it from this directory); `0011` is already the
HEAD commit of the local 7.4 test worktree; the rest fail. Reasons, all
pre-existing fork-vs-mainline gaps:

- `msm8937-motorola-montana.dts` does not exist in mainline — it is carried
  by the msm89x7-mainline fork. Patches `0003, 0004, 0007–0010` modify it.
  **First rebase task:** add a base patch creating montana DTS (extracted
  from the fork's `v7.1.3-r1` diff vs mainline 7.1) as `0000-...` here.
- `0010` also references the fork's out-of-tree panel driver
  (`panel-motorola-montana-nt35596-inx.c`), and `0003` references `memshare`;
  neither driver exists in mainline yet.
- `0001` needs `MI2S_QUINARY`/`quin_iomux` in `apq8016_sbc.c`, which is
  fork-only. `0005`/`0006` (cpuidle/PSCI idle states) depend on fork
  `msm8937.dtsi` properties (`force-psci-domains`) absent upstream.

Until those prerequisites are carried as patches here (or land upstream),
expect `strict` runs to fail at pre-flight. That failure is the intended
signal — it tracks exactly how far mainline is from booting this device.
Keep using `build-pmos.yml` (7.1.3 fork) for known-good flashable images.

## Flash safety

Artifacts from this workflow are named `...-UNVERIFIED`. CI proves a patch
applies and code compiles; it cannot prove runtime behaviour (s2idle,
modem, display, audio). Boot-test on hardware over USB SSH before treating
any image as a daily driver, and keep the stable 7.1 image as fallback.
