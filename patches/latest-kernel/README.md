# Patches for the latest-mainline kernel workflow

These patches are what `.github/workflows/build-pmos.yml` applies
(sorted) to the mainline kernel named by its `kernel_ref` input (default
verified 7.4.0-rc7 `c7e6e95444f8`) to build the pmOS image on mainline
instead of the msm89x7-mainline fork. They come from two sources:

- 11 patches copied verbatim from `nura/pmaports`
  `device/testing/linux-postmarketos-qcom-msm89x7/APKBUILD` (fork `v7.1.3-r1`;
  now numbered `0011` and `0016`–`0025` here). `pmaports` remains the source
  of truth for those: after editing a patch there, sync it:

  ```sh
  cp ~/pmaports/device/testing/linux-postmarketos-qcom-msm89x7/00*.patch \
     moto-g5s-pmos/patches/latest-kernel/
  ```

  (adjust paths to your clone; re-apply this directory's numbering after
  copying). New pmaports patches go here too, numbered in apply order; the
  workflow applies them sorted (`0001-`, `0002-`, ...) and needs no workflow
  edit to pick up a new file.

- 15 patches from the mainline (b4) worktrees in `nura/repos/`, for changes
  that are not (yet) in pmaports: R63350 panel binding+driver (`0001`–`0002`),
  CS35L35 binding-to-dtschema + Class-H fix (`0003`–`0004`), MSM8937 MPSS
  remoteproc node (`0005`), MSM8937 ADSP/LPASS remoteproc+APR series
  (`0006`–`0008`), the upstream Motorola Moto G5S (montana) base DTS +
  binding doc (`0009`–`0010`, needed by the pmaports montana patches), the
  apq8016_sbc external-codec series (`0012`–`0013`), the apq8016_sbc
  `mi2s_clk_count` leak fix (`0014`), the ASoC DAPM widget-overwrite warn fix
  (`0015`), and the wcn36xx lost-link indication (`0026`). Regenerated with
  `git format-patch <cover-commit>..HEAD` in each worktree
  (`r63350-panel-b4-wt`, `cs35l35-b4-wt`, `wt-msm8937-mpss`,
  `wt-msm8937-adsp`, `montana-dts-b4-wt`, `apq8016-sbc-ext-b4-wt`,
  `apq8016-sbc-b4-wt`, `soc-dapm-b4-wt`, `wcn36xx-b4-wt`) — the bottom commit
  in each stack is an empty b4 cover placeholder. Note the older exported
  copies (`repos/*-format-patch.txt`, `repos/tmp/patches-adsp/`,
  `repos/tmp/apq8016-ext-patches/`, `repos/wcn36xx-lost-link.patch`) are stale
  revisions of these series; the worktree HEADs are authoritative.

## Patch lifecycle: when a patch lands upstream, delete it here

1. Run the workflow (`build-pmos.yml` is strict: it fails if any patch
   does not apply; `build-kernel-only.yml` defaults to `report` so a
   push produces a testable kernel APK despite the known gaps below). The
   pre-flight step (`scripts/check-patches.sh`) applies every patch
   sequentially against the fetched tarball and reports per patch:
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

Verified locally by applying the series sequentially against a mainline base
tree (`36727e33d`, the base of the local b4 worktrees): all 15 patches added
from the worktrees (`0001`–`0010`, `0012`–`0015`, `0026`) apply cleanly in
order, as do `0016` (smsm) and `0025` (drm/msm). (`scripts/check-patches.sh`
applies patches sequentially, so its report now matches that sequential
result: `0002` and the montana patches that build on `0010` are judged
against a tree that already has their in-series prerequisites.) `0019`
reverse-applies,
i.e. the cpuidle-psci probe-deferral fix has already landed upstream in that
base too — delete it here per the lifecycle above once confirmed against the
workflow's fetched release.

Still failing, all pre-existing fork-vs-mainline gaps in the pmaports patches:

- `0011` needs `MI2S_QUINARY`/`quin_iomux` in `apq8016_sbc.c`, which is
  fork-only. Note `0012`–`0014` are the upstreamable versions of parts of
  `0011` (internal-codec-only default MCLK, codec DAI fmt/BCLK,
  `mi2s_clk_count` rollback): they apply after `0011` is skipped, but if
  `0011`'s fork prerequisites ever land, expect context conflicts in
  `apq8016_dai_init()`/`msm8916_qdsp6_startup()` and rebase one against
  the other.
- `0017`, `0018`, `0021`–`0024` were written against the fork's
  `msm8937-motorola-montana.dts`; the upstream base DTS now carried by
  `0010` differs (e.g. no `&lpass_codec` label for `0018`, no `memshare`
  reference for `0017`), so they need rebasing onto `0010`'s file.
- `0024` also touches the fork's generated panel drivers
  (`panel-motorola-montana-nt35596-inx.c`,
  `panel-motorola-montana-r63350-tianma.c`); the upstream R63350 driver in
  `0002` does not provide those files/compatibles.
- `0020` (cpuidle/PSCI idle states, with `0019`) depends on fork
  `msm8937.dtsi` properties (`force-psci-domains`) absent upstream.

Until those fork patches are rebased, expect `strict` runs to fail at
pre-flight. That failure is the intended signal — it tracks exactly how far
mainline is from booting this device. Keep using `build-pmos.yml` (7.1.3
fork) for known-good flashable images.

## Kernel-only workflow

`.github/workflows/build-kernel-only.yml` runs the same pipeline (resolve
version → extract tarball → sequential patch check → `olddefconfig` →
`prepare-apkbuild.py`) but builds only the
`linux-postmarketos-qcom-msm89x7` APK (`pmbootstrap build`), not a full
image. It triggers on push to `main` when this directory, `scripts/` or the
workflow itself changes (on push: latest stable kernel, `patch_mode=report`),
and on manual dispatch with `strict`/`report`/`patches_check_only` options.
Its artifact (`montana-kernel-<ver>-<run_id>-UNVERIFIED`) contains the
`.apk`, extracted `vmlinuz*` and `*montana*.dtb`, `BUILD_INFO.txt`,
`patch-check.log` and `SHA256SUMS`; the job fails if the APK lacks
`boot/vmlinuz`, a montana DTB or `lib/modules/<ver>/`.

## Flash safety

Artifacts from these workflows are named `...-UNVERIFIED`. CI proves a patch
applies and code compiles; it cannot prove runtime behaviour (s2idle,
modem, display, audio). Boot-test on hardware over USB SSH before treating
any image as a daily driver, and keep the stable 7.1 image as fallback.
