# NOTES – Gentoo template build state (Qubes R4.3)

Working state for resuming the build. The build runs in the `personal` qube.

## Layout
- `builder.yml` – qubes-builderv2 config (gentoo-xfce, docker executor, 20G root)
- `scripts/build.sh` – end-to-end: deps, docker (data-root on /home), patches, `qb template prep build`
- `scripts/patch-qubes-builderv2.py` – sparse copy-out of *.img from docker
- `scripts/patch-builder-gentoo.py` – modernises QubesOS/qubes-builder-gentoo (last upstream change: Nov 2023)
- `scripts/qubes-overlay-update` – fixes the Qubes overlay (installed in the template too)
- `legacy/` – the June 2026 untested bootstrap attempt (kept for reference)
- Work dir: ~/gentoo-build (qubes-builderv2 clone, docker-data, logs build*.log)
- Debug chroot: ~/gentoo-build/debug-root (stage3 + desktop/systemd profile + overlay) for fast emerge tests

## Fixes applied
1. Gentoo release key refreshed (13EBBDBEDE7A12775DFDB1BABB572E0E2D182910); gpg uses a private --homedir (keyboxd ignores --keyring)
2. Portage snapshot download replaced by emerge-webrsync
3. Gentoo official binhost (binrepos.conf, verify-signature = true), FEATURES=getbinpkg; no binpkg-request-signature (breaks locally built -b packages)
4. EMERGE_OPTS add --binpkg-changed-deps=n --binpkg-respect-use=y; merge plan printed to log
5. Profiles 17.1 -> 23.0 (xfce flavor = 23.0/desktop/systemd)
6. Removed obsolete freetype/harfbuzz and groff workarounds
7. Overlay branch release4.2 (no release4.3); auto-sync = no; qubes-overlay-update: masters = gentoo, EAPI 7->8, PYTHON_COMPAT ..14, DISTUTILS_USE_PEP517=no, manifests regenerated
8. firefox -> firefox-bin; thunderbird + qubes-thunderbird dropped; gentoolkit + cpuid2cpuflags added
9. USE: pandoc-bin for app-emulation/qubes-*; sci-libs/openblas cpudetection (binhost match)
10. CPU_FLAGS_X86 from cpuid2cpuflags written into the template at cleanup
11. Docker data-root on /home (AppVM root is 32G and volatile); leaked loop devices detached after each run
12. Sparse copy-out patch for root.img

## Status / next
- Attempt 5 reached 04_install_qubes (~28 min). Debug chroot: all 9 Qubes packages now compile (EAPI 8, -Werror/C23 relaxed via scripts/portage-bashrc, util-macros + lsb-release).
- Attempt 6 succeeded (see Result).
13. scripts/portage-bashrc: -std=gnu17, relaxed -Werror for app-emulation/qubes-*; util-macros + lsb-release in package list
14. Template make.conf: http(s)_proxy=127.0.0.1:8082 (Qubes updates proxy); gentoo repo sync-type = webrsync
15. CPU flags file written straight from cpuid2cpuflags; no duplicate binrepos entry; qubes-overlay-update in /usr/sbin (/usr/local is emptied during qubeize)

## Result (attempt 6, Dec 31 2026)
- Full build 79 min; RPM qubes-template-gentoo-xfce-4.3.0-202612312023.noarch.rpm (2.37 GB), root 20G with 7.7G used
- Fix 15 applied to the built root.img and the RPM re-packed (build stage only, done 17:22 EST); the patch scripts carry the same fixes for future builds
- Staged for dom0: /home/user/QubesIncoming-gentoo/qubes-template-gentoo-xfce-4.3.0-202612312023.noarch.rpm (sha256 8df12f75a6fbc270cf1d71a60354e0aa23461819d8e9ed98da05db7dfe0de8dc)
- Next: Edward installs in dom0 and tests (GUI, qrexec, emerge via the updates proxy)
