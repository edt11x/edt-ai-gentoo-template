# Gentoo TemplateVM for Qubes OS R4.3 (gentoo-xfce)

Builds an installable Qubes R4.3 template RPM, `qubes-template-gentoo-xfce-4.3.0-<timestamp>.noarch.rpm`.
It uses the official [qubes-builderv2](https://github.com/QubesOS/qubes-builderv2) with its Gentoo plugin
([qubes-builder-gentoo](https://github.com/QubesOS/qubes-builder-gentoo)) and the
[Qubes Gentoo overlay](https://github.com/fepitre/qubes-gentoo) (branch `release4.2`).

Neither the plugin nor the overlay is maintained for current Gentoo or Qubes 4.3 (they were last updated in Nov 2023 and Dec 2024). This repo
patches them at build time instead of forking. See `NOTES.md` for the full list of fixes. Qubes publishes no Gentoo
template for R4.3, in either the official or the community repos.

## What you get
- The Gentoo `default/linux/amd64/23.0/desktop/systemd` profile with the Qubes 4.2 agents (qrexec, qubesdb, GUI agent with Xfce
  integration, core agent with networking, split-gpg, img/pdf converters). The 4.2 agents run on R4.3.
- `xfce4-terminal`, Thunar, `firefox-bin`, vim, git, gentoolkit and `cpuid2cpuflags`.
- Portage set up for use inside the template:
  - The Gentoo tree syncs with **webrsync** through the Qubes updates proxy (`http(s)_proxy=127.0.0.1:8082` in `make.conf`).
  - The official signed Gentoo **binary package host** is enabled (`FEATURES=getbinpkg`, `/etc/portage/binrepos.conf`), so most
    packages install as binaries. Packages whose USE flags differ from the binhost's are compiled locally.
  - The `qubes` overlay has `auto-sync = no`. To update it, run `sudo qubes-overlay-update --sync`, which re-applies the compatibility fixes.
  - `/etc/portage/bashrc` relaxes -Werror and C23 errors for the `app-emulation/qubes-*` packages only.
  - `CPU_FLAGS_X86` is set for the build machine's CPU. CFLAGS stay at a generic `-O2 -pipe`. MAKEOPTS is unset, so Portage uses the VM's vCPU count.
- Root volume: **20 GiB** (sparse). You can grow it, see below.

## Build (in a Fedora qube, ~1-2 h with 2 vCPUs)
```
git clone https://github.com/edt11x/edt-ai-gentoo-template.git
cd edt-ai-gentoo-template
./scripts/build.sh            # work dir: ~/gentoo-build (override with WORK=...)
```
The build needs sudo, Docker, and about 35 GB free in /home. `build.sh` installs the builder dependencies with dnf. In an AppVM these are lost on
reboot, and `build.sh` reinstalls them. It also points Docker's data-root at `~/gentoo-build/docker-data`, because an AppVM's root fs is small and
not persistent. It patches qubes-builderv2 (`scripts/patch-qubes-builderv2.py`, sparse copy-out of the root image) and
builder-gentoo (`scripts/patch-builder-gentoo.py`), then runs `./qb -t gentoo-xfce template prep build`. The RPM ends up in
`~/gentoo-build/qubes-builderv2/artifacts/templates/rpm/`.

## Install (dom0)
Copy the RPM from the build qube (here `personal`) to dom0 and install it. The RPM is not signed with a Qubes key, so add `--nogpgcheck`:
```
qvm-run --pass-io personal 'cat /home/user/QubesIncoming-gentoo/qubes-template-gentoo-xfce-4.3.0-202612312023.noarch.rpm' > ~/qubes-template-gentoo-xfce-4.3.0-202612312023.noarch.rpm
sha256sum ~/qubes-template-gentoo-xfce-4.3.0-202612312023.noarch.rpm          # compare with the .sha256 file next to the RPM
sudo qvm-template install --nogpgcheck ~/qubes-template-gentoo-xfce-4.3.0-202612312023.noarch.rpm
qvm-template list --installed | grep gentoo
```

## Test
```
qvm-start gentoo-xfce
qvm-run gentoo-xfce xfce4-terminal
```
In the template terminal:
```
sudo emerge --sync                       # webrsync via the updates proxy
sudo emerge --ask --oneshot app-misc/neofetch    # or app-misc/hello-style small package, e.g. app-misc/tree
sudo emerge --ask --verbose --update --deep --newuse @world
```
For bigger compiles, give the template more memory and vCPUs first (in dom0, with the template shut down):
`qvm-prefs gentoo-xfce memory 4000; qvm-prefs gentoo-xfce maxmem 8000; qvm-prefs gentoo-xfce vcpus 4`.

Make a test AppVM from the template: `qvm-create --template gentoo-xfce --label green gentoo-test && qvm-run gentoo-test xfce4-terminal`.

## Grow the root volume (dom0)
```
qvm-volume resize gentoo-xfce:root 40GiB
```
Then restart the template. If `df -h /` inside it still shows the old size, run `sudo /usr/lib/qubes/resize-rootfs` (or `sudo resize2fs` on the root device).

## Uninstall (dom0)
```
qvm-shutdown --wait gentoo-xfce
sudo qvm-template remove gentoo-xfce     # remove any AppVMs based on it first
rm ~/qubes-template-gentoo-xfce-4.3.0-202612312023.noarch.rpm
```

## Files
| Path | Purpose |
|---|---|
| `builder.yml` | qubes-builderv2 config (gentoo-xfce, docker executor, 20G root) |
| `scripts/build.sh` | end-to-end build |
| `scripts/patch-builder-gentoo.py` | modernises builder-gentoo for current Gentoo |
| `scripts/patch-qubes-builderv2.py` | sparse copy-out of `*.img` from the docker executor |
| `scripts/qubes-overlay-update` | fixes the Qubes overlay (also installed in the template) |
| `scripts/portage-bashrc` | template `/etc/portage/bashrc` |
| `NOTES.md` | fixes applied and build state |
| `legacy/` | the earlier (never run) loop-image bootstrap approach |
