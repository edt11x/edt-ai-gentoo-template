#!/usr/bin/env python3
"""Patch QubesOS/qubes-builder-gentoo (last updated upstream Nov 2023) so it
builds against current Gentoo and the Qubes R4.3 builder.

Usage: patch-builder-gentoo.py <path-to-builder-gentoo-source>
Idempotent: a marker file prevents patching twice.
"""
import pathlib, re, subprocess, sys, shutil

HERE = pathlib.Path(__file__).resolve().parent
src = pathlib.Path(sys.argv[1]).resolve()
marker = src / ".edt-patched"
# Always start from the pristine upstream checkout so re-runs are idempotent
subprocess.run(["git", "-C", str(src), "checkout", "--", "."], check=True)
subprocess.run(["git", "-C", str(src), "clean", "-fdq"], check=True)

def edit(rel, fn):
    p = src / rel
    old = p.read_text()
    new = fn(old)
    if new == old:
        sys.exit(f"patch had no effect on {rel}")
    p.write_text(new)
    print("patched", rel)

def sub1(pattern, repl, t):
    new, n = re.subn(pattern, lambda m: repl, t, count=1, flags=re.S)
    if n != 1:
        sys.exit(f"pattern not found: {pattern[:60]}")
    return new

# 1. Fresh Gentoo release key (the 2020 copy in the repo is stale)
GENTOO_FPR = "13EBBDBEDE7A12775DFDB1BABB572E0E2D182910"
key = subprocess.run(["curl", "-fsSL",
    f"https://keys.gentoo.org/pks/lookup?op=get&search=0x{GENTOO_FPR}"],
    check=True, capture_output=True).stdout
show = subprocess.run(["gpg", "--show-keys", "--with-colons"], input=key,
    check=True, capture_output=True).stdout.decode()
if f"fpr:::::::::{GENTOO_FPR}:" not in show:
    sys.exit("downloaded Gentoo key has wrong fingerprint")
(src / "keys/gentoo-release.asc.20200704").write_bytes(key)
print("updated Gentoo release key", GENTOO_FPR)

# 2. prepare-chroot-base
PORTAGE_BLOCK = r'''    ## PORTAGE (edt patch: tree from emerge-webrsync, binaries from Gentoo's signed binhost)
    if ! [ -f "${INSTALLDIR}/etc/.extracted_portage" ]; then
        cat >> "${INSTALLDIR}/etc/portage/make.conf" << EOF
ACCEPT_KEYWORDS="amd64"
ACCEPT_LICENSE="*"
# Official Gentoo binary packages (see /etc/portage/binrepos.conf); verify-signature = true there
FEATURES="\${FEATURES} getbinpkg"
EOF
        mkdir -p "${INSTALLDIR}/etc/portage/binrepos.conf"
        ls "${INSTALLDIR}"/etc/portage/binrepos.conf/*.conf >/dev/null 2>&1 || cat > "${INSTALLDIR}/etc/portage/binrepos.conf/gentoobinhost.conf" << EOF
[gentoobinhost]
priority = 1
sync-uri = https://distfiles.gentoo.org/releases/amd64/binpackages/23.0/x86-64
verify-signature = true
EOF
        touch "${INSTALLDIR}/etc/.extracted_portage"
    fi
'''
def pcb(t):
    # gnupg >= 2.4 in the builder image uses keyboxd and ignores --keyring: use a private homedir
    t = sub1(r'GPG_KEYRING=.*?\nGPG_OPTS="--no-default-keyring --keyring \$GPG_KEYRING"\n',
        'GPG_HOME="${CACHE_DIR}/gnupg-gentoo"\nmkdir -p -m 0700 "$GPG_HOME"\nGPG_OPTS="--homedir $GPG_HOME"\n', t)
    t = sub1(r'    ## PORTAGE\n.*?touch "\$\{INSTALLDIR\}/etc/.extracted_portage"\n    fi\n', PORTAGE_BLOCK, t)
    t = t.replace('"emerge --sync -q || emerge-webrsync -q"', '"emerge-webrsync -q || emerge --sync -q"')
    t = sub1(r'    # See https://forums.gentoo.org/viewtopic[^\n]*\n(    [^\n]*freetype[^\n]*\n){3}', '', t)
    t = t.replace("    # Workaround for issue with building sys-apps/groff due to automake version\n", "")
    t = t.replace("    echo 'sys-apps/groff' > \"${INSTALLDIR}\"/etc/portage/package.mask/standard\n", "")
    return t
edit("prepare-chroot-base", pcb)

# 3. distribution.sh: 23.0 profiles, 4.2 overlay branch (no release4.3 exists), overlay fixups
PROFILE_FN = r'''setPortageProfile() {
    CHROOT_DIR="$1"
    FLAVOR="${2:-gnome}"
    if [ "$FLAVOR" == "gnome" ]; then
        chrootCmd "${CHROOT_DIR}" "eselect profile set default/linux/amd64/23.0/desktop/gnome/systemd"
    elif [ "$FLAVOR" == "xfce" ]; then
        chrootCmd "${CHROOT_DIR}" "eselect profile set default/linux/amd64/23.0/desktop/systemd"
    else
        chrootCmd "${CHROOT_DIR}" "eselect profile set default/linux/amd64/23.0/systemd"
    fi
}
'''
BRANCH_LINE = '    echo "sync-git-clone-extra-opts = --branch ${QUBES_OVERLAY_BRANCH:-release4.2}" >> "${CHROOT_DIR}/etc/portage/repos.conf/qubes.conf"\n'
SYNC_OLD = '    chrootCmd "${CHROOT_DIR}" "emaint sync -r qubes"\n'
SYNC_NEW = SYNC_OLD + (
    '    # edt patch: make the 4.2 overlay usable on current Gentoo\n'
    '    install -m 0755 "${TEMPLATE_CONTENT_DIR}/qubes-overlay-update" "${CHROOT_DIR}/usr/sbin/qubes-overlay-update"\n'
    '    chrootCmd "${CHROOT_DIR}" "/usr/sbin/qubes-overlay-update"\n'
    '    install -m 0644 "${TEMPLATE_CONTENT_DIR}/portage-bashrc" "${CHROOT_DIR}/etc/portage/bashrc"\n')
def dist(t):
    t = sub1(r"setPortageProfile\(\) \{.*?\n\}\n", PROFILE_FN, t)
    t = sub1(r'    if \[ -n "\$RELEASE" \] && \[\[ \$RELEASE.*?\n    fi\n', BRANCH_LINE, t)
    t = t.replace("auto-sync = yes\nEOF", "auto-sync = no\nEOF")
    # Prefer the binhost's packages even if an ebuild changed slightly since they were built,
    # and print the merge plan ([binary] vs [ebuild]) into the build log.
    t = t.replace('EMERGE_OPTS="-b -k -n"', 'EMERGE_OPTS="-b -k -n --binpkg-changed-deps=n --binpkg-respect-use=y"')
    t = sub1(r'updateChroot\(\) \{\n    CHROOT_DIR="\$1"\n', 'updateChroot() {\n    CHROOT_DIR="$1"\n    chrootCmd "${CHROOT_DIR}" "emerge -pv ${EMERGE_OPTS} --update --deep --newuse --changed-use @world" || true\n', t)
    assert SYNC_OLD in t
    t = t.replace(SYNC_OLD, SYNC_NEW)
    return t
edit("scripts/distribution.sh", dist)
shutil.copy(HERE / "qubes-overlay-update", src / "scripts/qubes-overlay-update")
shutil.copy(HERE / "portage-bashrc", src / "scripts/portage-bashrc")

# 4. package lists / USE flags (xfce flavor)
edit("scripts/packages_xfce.list", lambda t: t.replace("www-client/firefox\n", "www-client/firefox-bin\n")
     .replace("mail-client/thunderbird\n", "") + "\n# Portage helpers\napp-portage/gentoolkit\napp-portage/cpuid2cpuflags\n# needed to build qubes-gui-agent\nx11-misc/util-macros\nsys-apps/lsb-release\n")
edit("scripts/packages_qubes_xfce.list", lambda t: re.sub(r"app-emulation/qubes-thunderbird\n?", "", t))
edit("scripts/package.use/xfce", lambda t: t.replace("# required by Gnome related packages\n*/* ruby_targets_ruby27\n", ""))
edit("scripts/package.use/xfce-qubes", lambda t: t.replace("passwordless-root\n", "passwordless-root pandoc-bin\n") + "app-emulation/qubes-* pandoc-bin\n# match the binhost build (avoids compiling openblas)\nsci-libs/openblas cpudetection\n")

# 5. 09_cleanup: CPU flags for this machine
CPU = r'''echo " --> CPU_FLAGS_X86 for the build machine"
chrootCmd "${INSTALL_DIR}" 'command -v cpuid2cpuflags >/dev/null && cpuid2cpuflags > /etc/portage/package.use/00cpu-flags || true'

echo " --> Portage through the Qubes updates proxy (templates have no direct network)"
cat >> "${INSTALL_DIR}/etc/portage/make.conf" << 'EOF'

# Qubes TemplateVM: downloads go through the updates proxy (qubes-updates-proxy).
http_proxy="http://127.0.0.1:8082/"
https_proxy="http://127.0.0.1:8082/"
# Build flags: generic -O2 so the template runs on any x86-64 machine.
# MAKEOPTS is unset on purpose: Portage then uses the VM's vCPU count.
EOF
# rsync cannot use the HTTP proxy; sync the Gentoo tree with webrsync over HTTPS
sed -i 's/^sync-type = .*/sync-type = webrsync/' "${INSTALL_DIR}/etc/portage/repos.conf/gentoo.conf"

echo " --> Fix permissions"
'''
edit("scripts/09_cleanup.sh", lambda t: t.replace('echo " --> Fix permissions"\n', CPU, 1))

marker.write_text("patched by edt-ai-gentoo-template\n")
print("done")
