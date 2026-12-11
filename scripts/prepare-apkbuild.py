#!/usr/bin/env python3
"""Rewrite pmaports' linux-postmarketos-qcom-msm89x7 APKBUILD in the CI
checkout to build a torvalds/linux release tarball instead of the
msm89x7-mainline v7.1.3-r1 tarball, applying only the patches listed in
<applicable_file> (one filename per line, from check-patches.sh).

Usage:
  prepare-apkbuild.py <apkbuild> <kernel_tarball> <kernel_version>
                      <tarball_url> <patch_src_dir> <applicable_file>
                      [builddir_top]

<kernel_version> is used as pkgver (must be apk-safe: no '-'; pass the
numeric X.Y.Z part for rc/mainline builds). [builddir_top] is the tarball's
actual top-level directory (e.g. "linux-<full-sha>" for a GitHub torvalds
archive of master, "linux-7.4.0-rc1" for a tag archive), read from the
tarball itself; without it, builddir falls back to "$srcdir/linux-<version>"
(the kernel.org release-tarball layout build-latest-kernel.yml uses).

Fails loudly (exit 1) if any expected anchor in the pmaports APKBUILD has
changed, so a pmaports format change breaks CI here instead of silently
producing a wrong kernel. Update the regexes below when that happens.
"""
import hashlib
import re
import sys
from pathlib import Path


def sha512(path: Path) -> str:
    h = hashlib.sha512()
    h.update(path.read_bytes())
    return h.hexdigest()


def sub_once(text: str, pattern: str, repl: str, what: str) -> str:
    new, n = re.subn(pattern, repl, text, count=1, flags=re.MULTILINE | re.DOTALL)
    if n != 1:
        sys.exit(f"ERROR: expected exactly 1 match for {what} in APKBUILD, got {n}. "
                 "pmaports APKBUILD format probably changed; update scripts/prepare-apkbuild.py.")
    return new


def main() -> None:
    apkbuild_path, tarball, version, url, patch_src, applicable_file = (
        Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4],
        Path(sys.argv[5]), Path(sys.argv[6]),
    )
    builddir_top = sys.argv[7] if len(sys.argv) > 7 and sys.argv[7] else None
    apkbuild_dir = apkbuild_path.parent
    text = apkbuild_path.read_text()
    patches = [l.strip() for l in applicable_file.read_text().splitlines() if l.strip()]
    if not patches:
        sys.exit("ERROR: no applicable patches (empty applicable list)")

    # pkgver / _tag / builddir: the stable APKBUILD uses _tag="$pkgver-r1"
    # for the fork's release tarball; mainline tarballs have no -rN suffix.
    text = sub_once(text, r'^pkgver=[^\n]*$', f'pkgver={version}', "pkgver")
    text = sub_once(text, r'^_tag=[^\n]*$', f'_tag="{version}"', "_tag")
    if builddir_top:
        text = sub_once(text, r'^builddir=[^\n]*$',
                        f'builddir="$srcdir/{builddir_top}"', "builddir")
    else:
        text = sub_once(text, r'^builddir=[^\n]*$', 'builddir="$srcdir/linux-$_tag"', "builddir")

    # source=: keep tarball + config lines, replace the fork patch list
    # with the applicable patches only (copied in below).
    suffix = next((s for s in (".tar.xz", ".tar.gz", ".tar.bz2", ".tar.zst") if url.endswith(s)), ".tar.gz")
    tarball_name = f"linux-postmarketos-qcom-msm89x7-v{version}{suffix}"
    source_block = (
        f'source="\n'
        f'\t{tarball_name}::{url}\n'
        f'\t$_config\n'
    )
    for p in patches:
        source_block += f'\t{p}\n'
    source_block += '"'
    text = sub_once(text, r'source=".*?"', lambda m: source_block, "source block")

    # sha512sums=: regenerate for tarball, (refreshed) config and patches.
    import shutil
    for p in patches:
        shutil.copy2(patch_src / p, apkbuild_dir / p)
    config_name = next(apkbuild_dir.glob("config-*.aarch64")).name
    sums = 'sha512sums="\n'
    sums += f'{sha512(tarball)}  {tarball_name}\n'
    sums += f'{sha512(apkbuild_dir / config_name)}  {config_name}\n'
    for p in patches:
        sums += f'{sha512(apkbuild_dir / p)}  {p}\n'
    sums += '"'
    text = sub_once(text, r'sha512sums=".*?"', lambda m: sums, "sha512sums block")

    apkbuild_path.write_text(text)
    print(f"Rewrote {apkbuild_path}: pkgver={version}, {len(patches)} patch(es):")
    for p in patches:
        print(f"  {p}")


if __name__ == "__main__":
    main()
