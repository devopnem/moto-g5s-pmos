# HANDOFF — Moto G5S (montana) mainline kernel: build + live device test

> **New session? Read this whole file first, then act. Do not re-explore the
> repo/history or re-derive anything below.** User preference: minimize token
> spend — this file is the complete context. User says e.g. "read HANDOFF.md
> and continue Phase 1".

## 1. Goal

Build a **mainline torvalds/linux kernel APK** for Motorola Moto G5S
(codename `montana`, SoC MSM8937) via GitHub Actions, then **live-test it on
the real phone** (currently running Nura OS = postmarketOS/Alpine, Phosh,
booted via lk2nd) and produce a triage report. The full device test plan is
in §8. The build side is in §5–§7.

## 2. Hard rules (do not violate)

**Bandwidth (user's connection is limited):**
- NEVER download Alpine/pmbootstrap chroots or a kernel tree locally.
  Test builds **on GitHub**; read failures from GitHub logs (§7).
- Offline local tests only, on tiny synthetic fixtures (create under the repo
  in a scratch dir, delete after, verify `git status` clean).
- The kernel APK artifact is ~40–50 MB — download it from GitHub **only when
  the user confirms** (needed for Phase 1). Reading job logs by streaming
  `gh api … | grep/python` (no local copy) is OK and cheap.

**Files/temp:**
- NEVER use `/tmp` for artifacts/logs/temp files. Persistent paths only:
  - host log dir: `/home/void/Downloads/Projects/nura/kernel-tests/logs/`
    (+ per-run subdir `<timestamp>_<target_ver>/`, §8)
  - phone staging: `~/kernel-test/`

**Device safety (non-negotiable before installing any kernel APK):**
1. Verify APK integrity (`sha256sum -c SHA256SUMS`) AND contents via
   `tar --ignore-zeros -tzf` (apk = two concatenated tarballs; plain
   `tar -tzf` sees only the control part): must contain `boot/vmlinuz*`,
   `*montana*.dtb`, `lib/modules/<new_release>/`. Abort if any missing.
2. Dump the **currently working** boot partition to the host as
   `boot-known-good.img`, check non-zero (~16–64 MB) + record its sha256,
   record currently installed kernel APK name — **before touching anything**.
3. NEVER: `dd` to block devices, `fastboot erase`, `mkfs`, `pmbootstrap
   install` on the phone. Install only via `apk add --allow-untrusted`,
   and verify `mkinitfs` succeeded before rebooting.
4. No unattended long suspend/s2idle test without explicit user approval.
5. Git: do not commit/push/modify repos automatically. (Exception already
   used: user explicitly asked to push the workflow changes in Dec 2026.)

**Device access:** SSH `user@172.16.42.1` (password provided by user in the
original test plan; deliberately not stored in this committed file — ask if
needed). Phone runs Nura OS / Phosh via lk2nd.

## 3. Repo / file map

Repo: `devopnem/moto-g5s-pmos` (local: this working directory).

| Path | What |
|---|---|
| `.github/workflows/build-kernel-only.yml` | **The kernel-APK workflow** (§5). Push-triggered + manual. |
| `.github/workflows/build-latest-kernel.yml` | Full pmOS *image* on latest **stable** kernel. Untouched by kernel-only work. |
| `.github/workflows/build-pmos.yml` | Known-good pmOS image on msm89x7-mainline fork 7.1.3-r1. Fallback. |
| `patches/latest-kernel/*.patch` (26) | Patch queue applied to mainline, plus `README.md` (source/lifecycle/gaps — read it before touching patches). |
| `scripts/check-patches.sh` | Sequential patch checker (§5). |
| `scripts/prepare-apkbuild.py` | Rewrites pmaports kernel APKBUILD for a mainline tarball (§5). Backward-compatible 6-arg form still used by `build-latest-kernel.yml`. |

## 4. Current state (as of last update of this file)

- **`6aecd7d` pushed** — added kernel-only workflow + 26-patch queue.
- **Run 48735648974: SUCCESS (50m17s)** on kernel.org **stable 7.3.8**
  (that workflow version). Artifact `montana-kernel-7.3.8-48735648974-UNVERIFIED`
  (49,840,991 B): `linux-postmarketos-qcom-msm89x7-7.3.8-r1.apk` (39M,
  sha256 `4e47e4d7d2d5fdfe67ec0555adef690acfd9be9a4e0816ab488bee3161e692a9`),
  `vmlinuz` 8.9M, `msm8937-motorola-montana.dtb`
  42K, `BUILD_INFO.txt`, `patch-check.log`, `SHA256SUMS`. CI verified APK has
  vmlinuz + montana DTB + `lib/modules/`.
- **Patch results vs 7.3.8** (sequential check, `patch_mode=report`):
  - APPLIES (15): `0003`–`0010`, `0012`–`0016`, `0025`, `0026`
  - FAIL (10): `0001`,`0002` (R63350 panel; MAINTAINERS/panel-Makefile drift),
    `0011` (fork-only `MI2S_QUINARY`), `0017`,`0018`,`0021`–`0024` (montana DTS
    written against fork DTS), `0020` (PSCI idle; fork `msm8937.dtsi` deps)
  - ALREADY-UPSTREAM (1): `0019` cpuidle-psci → **delete from queue** per
    lifecycle (not yet done).
- **Mainline remake (`0b3ed35`): SUCCESS — run 48754195516** (~40m, cold
  cache) on torvalds master `b3b75d4f18c4fe2f2be3cb718095483d46330808`
  (**7.4.0-rc6**, pkgver `7.4.0`). Artifact
  `montana-kernel-mainline-b3b75d4f18c4-48754195516-UNVERIFIED`
  (51,171,769 B): `linux-postmarketos-qcom-msm89x7-7.4.0-r1.apk` (40M, sha256
  `5a8a51f65a5a6addb31336de49ef710642612a9e96dce64ac7bd856742f73c97`),
  `vmlinuz`, montana DTB (same sha as stable build), `BUILD_INFO.txt`,
  `patch-check.log`, `SHA256SUMS`.
  **Patch results vs master: 17 APPLIES** (`0001`/`0002` R63350 now apply —
  they failed on stable 7.3.8), `0012`–`0016`, `0025`, `0026`, `0003`–`0010`;
  FAIL (8): `0011`, `0017`, `0018`, `0020`–`0024`; ALREADY-UPSTREAM: `0019`.
  Caches populated (ccache_x86_64 628M, chroot_native 976M, cache_distfiles
  263M, cache_apk_x86_64 288M — note cache save tars `chroot_native/proc`
  mount contents with harmless warnings; save step still succeeds).
  Repeat runs should be faster via cache + `--lax`; compare step timings
  before optimizing further. (Local `gh run watch` died on a transient
  api.github.com connection error during this run — the run itself was fine;
  always confirm with `gh run view`.)
- **Expected device-test impact of skipped patches (master build):** R63350
  panel driver now included (`0001/0002` apply on master) but LAB/IBB supply
  patch `0024` still skipped → display may fail for missing panel supplies;
  modem partial (`0005`–`0008` applied, montana modem-enable `0017` skipped);
  audio partial (`0012`–`0014` applied, `0011`/`0018` skipped);
  sensors/NFC/LED/PSCI-idle likely FAIL (`0020`–`0023` skipped).

## 5. Kernel-only workflow — how it works

Trigger: push to `main` touching `patches/latest-kernel/**`,
`scripts/check-patches.sh`, `scripts/prepare-apkbuild.py`, or the workflow
itself; or manual dispatch (`kernel_ref`, `patch_mode=strict|report` default
`report`, `patches_check_only`). On push: `latest` master HEAD + `report`.

Pipeline (mirrors `build-latest-kernel.yml`, kernel-APK only instead of image):
1. Resolve ref: `latest` → `git ls-remote …/torvalds/linux.git HEAD` (full sha);
   `latest-tag` → newest torvalds tag (may be `-rc`); else literal ref.
   URL = `github.com/torvalds/linux/archive/<ref>.tar.gz`. Tarball cached by ref.
2. Extract; read tarball top-level dir from the tarball (`tar -tzf | head -1`)
   and kernel version from `Makefile` (`VERSION/PATCHLEVEL/SUBLEVEL/EXTRAVERSION`).
   Outputs: raw version (e.g. `7.4.0-rc1`), apk-safe numeric **pkgver**
   (`7.4.0` — pkgver may not contain `-`), `builddir_top` (e.g. `linux-<sha>`).
3. Shallow-clone `nura/pmaports` + `nura/pmbootstrap` (gitlab.nura.eco).
4. **Restore pmbootstrap caches** from GitHub cache: `cache_apk_aarch64`,
   `cache_apk_x86_64`, `cache_ccache_*`, `cache_distfiles`, `chroot_native`,
   `chroot_buildroot_aarch64` under `~/.local/var/pmbootstrap/`.
   Key: `pmbootstrap-qcom-msm89x7-aarch64-pmaports-<sha>-pmb-<sha>`,
   restore-keys prefix fallback. (Skipped for check-only runs.)
5. Patch pre-flight: `git init+commit` the extracted tree (**load-bearing** —
   `git apply` outside a repo silently *skips* patches if a parent repo
   exists; verified locally), then `scripts/check-patches.sh <src> <patchdir>
   <report>` applies patches **sequentially** in sorted order (same order
   abuild uses), writing `<report>.applicable`. Statuses `APPLIES` /
   `ALREADY-UPSTREAM` (delete that patch) / `FAIL` (skipped in report mode;
   strict mode fails the job here). Report goes to step summary.
6. Refresh config: pmaports `config-*.aarch64` → `<src>/.config` →
   `make ARCH=arm64 LLVM=1 olddefconfig` → back to pmaports.
7. `scripts/prepare-apkbuild.py <APKBUILD> <tarball> <pkgver> <url>
   <patch_src> <applicable> [builddir_top]` — positional, fails loudly if
   pmaports APKBUILD anchors change. 7th arg sets `builddir="$srcdir/<top>"`
   directly (needed for GitHub archives whose top dir is `linux-<sha>`, not
   `linux-<version>`); without it, old `linux-$_tag` behavior (build-latest).
8. Configure pmbootstrap for device **`qcom-msm89x7`** (the pmaports device;
   NOT `motorola-montana`), `ui=console`.
9. `pmbootstrap build --arch=aarch64 --force --lax linux-postmarketos-qcom-msm89x7`
   (`--lax` = don't zap build chroot; safe because chroots come from the
   SHA-keyed cache or are created fresh).
10. Collect: find APK under `~/.local/var/pmbootstrap/packages`, verify with
    `tar --ignore-zeros -tzf` that it has `boot/vmlinuz`, montana DTB,
    `lib/modules/<ver>/` (job fails otherwise), extract `vmlinuz*` +
    `*montana*.dtb`, write `BUILD_INFO.txt` (ref/version/pkgver/top/mode/
    apk/commit/patches), `patch-check.log`, `SHA256SUMS`
    (`ls | grep -v SHA256SUMS | xargs sha256sum` — quoted `"$(ls)"` is a bug).
11. Upload artifact `montana-kernel-mainline-<ref_short 12>-<run_id>-UNVERIFIED`
    (14-day retention). Check-only runs upload just `patch-check.log`.

## 6. Patch queue lifecycle (summary; detail in patches/latest-kernel/README.md)

- Run workflow → read patch report (§7). `ALREADY-UPSTREAM` → delete patch,
  re-run. `FAIL` → rebase or add prerequisite earlier in series.
- Known gaps: `0011` needs fork `MI2S_QUINARY` (`0012`–`0014` are the
  upstreamable split of it); `0017`,`0018`,`0021`–`0024` need rebasing onto
  `0010`'s upstream montana DTS (no `&lpass_codec`, no `memshare` ref, no fork
  panel drivers for `0024`); `0020` needs fork `msm8937.dtsi` properties;
  `0001`/`0002` drifted on newer mainline (rebase against master — do this
  via GitHub patch-check/patch-only runs, not a local kernel download).
- Until rebased, `strict` runs fail at pre-flight **by design**.

## 7. GitHub operations without downloading big things

```sh
gh run list --limit 5   # find current run for build-kernel-only.yml
gh run view <run_id> --json status,conclusion,jobs   # step states
# Patch report / key lines from a finished job log (streamed, not saved):
gh api --allow-escape-sequences repos/devopnem/moto-g5s-pmos/actions/jobs/<job_id>/logs \
  | python3 -c "
import sys,re
ansi=re.compile(r'\x1b\[[0-9;]*m'); seen=set()
for line in sys.stdin:
    line=ansi.sub('',line.rstrip(chr(10)))
    m=re.match(r'^\d{4}-\d\d-\d\dT\S+Z ?(.*)$',line)
    if m: line=m.group(1)
    if re.search(r'\b(APPLIES|ALREADY-UPSTREAM|FAIL)\s+(00\d\d-)',line) and line.strip() not in seen:
        seen.add(line.strip()); print(line.strip())"
gh api repos/devopnem/moto-g5s-pmos/actions/runs/<run_id>/artifacts \
  --jq '.artifacts[]|{name,size_in_bytes,expired}'   # logs only readable after job ends
# Download artifact (only when user confirms, ~50 MB):
gh run download <run_id> -n <artifact_name> -D /home/void/Downloads/Projects/nura/kernel-tests/artifacts/
```

## 8. Device test plan (Phases 1–4) — run in order, stop on any STOP

Log dir: `/home/void/Downloads/Projects/nura/kernel-tests/logs/<timestamp>_<target_ver>/`
(`<target_ver>` = kernel release, e.g. `7.4.0-rc1`).

### Phase 1 — Host artifact inspection + mandatory backup
1. Artifact dir: read `BUILD_INFO.txt`, `patch-check.log`; `sha256sum -c SHA256SUMS`;
   `tar --ignore-zeros -tzf <apk>` → record `KERNELRELEASE` from
   `lib/modules/<ver>/`, confirm `boot/vmlinuz*` and
   `msm8937-motorola-montana.dtb`. **Abort if any missing.**
2. SSH to phone; create timestamped log dir (above).
3. Baseline into `baseline.txt`: `uname -a`; `apk info -v 'linux-*'`;
   `cat /proc/cmdline`; `lsblk -o NAME,SIZE,PARTLABEL,MOUNTPOINT`; `ls -la /boot`.
4. Backup: find boot partition (`/dev/disk/by-partlabel/boot` or the
   `mmcblk0p*` with PARTLABEL `boot`), dump host-side:
   `ssh user@172.16.42.1 "sudo dd if=<BOOT_DEV> bs=4M status=none" > boot-known-good.img`
   Verify non-empty (~16–64 MB) + save `sha256sum`. Check `/var/cache/apk`
   on phone for current kernel `.apk`; note if cached locally.

### Phase 2 — Install + controlled reboot
1. `scp <apk> user@172.16.42.1:~/kernel-test/` (mkdir first).
2. Dry-run: `sudo apk add --simulate --allow-untrusted ~/kernel-test/<kernel>.apk`
   — confirm no unexpected removals (esp. `device-motorola-montana`,
   `postmarketos-mkinitfs`, Phosh packages). STOP if unexpected.
3. Install, log all output: `sudo apk add --allow-untrusted ~/kernel-test/<kernel>.apk`
   → host `…/<ts>_<ver>/apk-install.log`.
4. **Before reboot:** `mkinitfs` exit 0 and `/boot/boot.img` updated (timestamps/
   sizes in `/boot`, `/lib/modules/`). If mkinitfs failed / missing
   modules/firmware/DTB: STOP, do not reboot, report exact error + rollback prep.
5. `sudo reboot`; poll SSH ≤120 s. **If no SSH in 120 s: STOP** and print:
   1. Boot lk2nd/fastboot (Vol Down + Power).
   2. `fastboot flash boot <logdir>/boot-known-good.img && fastboot reboot`
   3. Once on old kernel, check `/sys/fs/pstore/` for crash logs.

### Phase 3 — Post-boot verification (confirm `uname -r` == target first)
Save everything under the log dir.
1. **Boot/regressions (0019–0020, 0015–0016):** `dmesg-full.log` (full `sudo dmesg`),
   `dmesg-err-warn.log` (`--level=err,warn`), `cat
   /sys/kernel/debug/devices_deferred` if debugfs mounted. Flag Oops/BUG/WARNING/
   Call Trace, missing firmware, `-EPROBE_DEFER` stalls, DAPM overwrite warnings.
2. **Display/LAB-IBB/GPU (0001–0002, 0024–0025):** `/sys/class/drm/card*-DSI-*/{status,modes}`;
   `dmesg | grep -iE 'r63350|dsi|mdss|lab|ibb|adreno|msm'`; LAB/IBB regulators +
   GPU probed without lookup failures; `rc-status` + phosh process alive.
3. **Remoteproc/modem/ADSP/APR (0005–0008, 0016–0017):**
   `/sys/class/remoteproc/remoteproc*/{name,state}`;
   `dmesg | grep -iE 'remoteproc|mpss|lpass|adsp|apr|q6|smsm|qmi'`;
   `mmcli -L` if present, else ofono / `ls /dev/wwan*`, `qrtr-lookup`.
4. **Audio/CS35L35 (0003–0004, 0011–0015, 0018):** `aplay -l`, `arecord -l`,
   `cat /proc/asound/cards`; `dmesg | grep -iE 'cs35l35|apq8016|mi2s|qdsp6|q6afe|q6asm|q6adm|dapm|asoc'`;
   CS35L35 probed on I2C, sound card registered, no `mi2s_clk_count`/sysclk errors.
5. **Wi-Fi (0026):** `ip link`, `iw dev`,
   `dmesg | grep -iE 'wcn36xx|wcnss|iris|312|smd'`; interface exists, scans;
   `WLAN_HAL_LOST_LINK_PARAMETERS_IND` (SMD_EVENT 312) warnings absent/handled.
6. **Power/PSCI idle (0019–0020):** `/sys/devices/system/cpu/cpu0/cpuidle/state*/{name,usage,time}`
   sampled twice 5 s apart (counters must increment); `cat /sys/power/mem_sleep`;
   `dmesg | grep -iE 'psci|cpuidle|qcom-spm|rpm'`. **No unattended long suspend**
   without user approval — report s2idle readiness only.
7. **Peripherals (0021–0023):** LTR-559 — `/sys/bus/iio/devices/iio:device*/name` +
   sample raw light/prox readings; PN547 — `dmesg | grep -iE 'pn54|nxp|nfc'`,
   `/sys/class/nfc/`; flash LED — `/sys/class/leds/`,
   `dmesg | grep -iE 'flash|led'`.

### Phase 4 — Report
Write `<logdir>/REPORT.md` **and** print it in chat:
1. Pass/Fail table per subsystem (`PASS/DEGRADED/FAIL/NOT_TESTED`) with exact
   dmesg/sysfs evidence lines.
2. Patch action list: confirmed-working patches; failures classified as
   **new mainline bug** (upstream via b4) / **patch regression** (fix in
   `patches/latest-kernel/`) / **config/userspace** (missing `CONFIG_*`,
   UCM/firmware path).
3. Top 1–3 next fixes by impact (boot/display/modem/audio/power first) with file
   paths, dmesg snippets, and the rollback command (fastboot `boot-known-good.img`
   and/or reinstall cached old kernel APK).

## 9. Pitfalls already learned (don't rediscover)

- `.apk` = concatenated control+data tarballs → always `tar --ignore-zeros`.
- `git apply` outside a git repo can silently skip patches (parent-repo
  discovery) → checker runs in a `git init`-ed tree; checker **mutates** the
  tree (sequential), run once on a pristine tree.
- Kernel `pkgver` cannot contain `-` (rc suffix) → numeric pkgver + real
  tarball top-dir for `builddir`.
- pmbootstrap device for this phone's kernel package is `qcom-msm89x7`, not
  `motorola-montana`; kernel pkg `linux-postmarketos-qcom-msm89x7`.
- `prepare-apkbuild.py`/`check-patches.sh` argument lists must match the
  workflow callers exactly (this broke the first kernel-only draft).
- Offline test pattern: synthetic fixture in repo scratch dir → run script →
  assert → `rm -rf` scratch → `git status` clean. Never `/tmp`.

## 10. Immediate next actions for a fresh session

1. `gh run list` → confirm the latest-mainline run (post-remake) status;
   read its patch report via §7. If a step failed, fix from the GitHub log
   (workflow/script/patch), push only on user instruction, re-check.
2. Note cache effect: cold run ~50 min is expected; warm runs should be
   faster — compare step timings before optimizing further.
3. When run is green and user confirms download: §7 download → Phase 1 (§8).
4. Phase 1 backup is mandatory before Phase 2 install. No exceptions.
