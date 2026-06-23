#!/bin/bash
# bootstrap_gentoo_minimal.sh - Automated Bootstrapping Script for Qubes OS Gentoo Minimal TemplateVM
# Requires root privileges on the build VM.

set -e

# Default Configuration
IMAGE_NAME="gentoo-minimal-root.img"
IMAGE_SIZE="10G"
MOUNT_DIR="/mnt/gentoo-minimal"
QUBES_RELEASE="release4.3" # Default target branch for Qubes 4.3 compatibility

show_help() {
    echo "Usage: $(basename "$0") [options]"
    echo ""
    echo "Options:"
    echo "  -h, --help         Show this help message and exit"
    echo "  -r, --release VAL  Set Qubes Gentoo overlay branch/release (default: release4.3)"
    echo "  -s, --size VAL     Set root image size (default: 10G)"
    echo "  -n, --name VAL     Set output image name (default: gentoo-minimal-root.img)"
    echo "  -m, --mount VAL    Set temporary mount directory (default: /mnt/gentoo-minimal)"
    echo ""
    echo "Note: Running the build process requires root/sudo privileges."
}

# Handle arguments
while [[ "$#" -gt 0 ]]; do
    case "$1" in
        -h|--help) show_help; exit 0 ;;
        -r|--release) QUBES_RELEASE="$2"; shift 2 ;;
        -s|--size) IMAGE_SIZE="$2"; shift 2 ;;
        -n|--name) IMAGE_NAME="$2"; shift 2 ;;
        -m|--mount) MOUNT_DIR="$2"; shift 2 ;;
        *) echo "Unknown option: $1"; show_help; exit 1 ;;
    esac
done

# Verify root privileges
if [ "$EUID" -ne 0 ]; then
    echo "[-] Error: Please run this script with sudo or as root."
    exit 1
fi


echo "[*] Creating sparse image file: ${IMAGE_NAME} (${IMAGE_SIZE})..."
truncate -s "${IMAGE_SIZE}" "${IMAGE_NAME}"

echo "[*] Formatting image file with ext4..."
mkfs.ext4 -F "${IMAGE_NAME}"

echo "[*] Creating mount point and mounting image..."
mkdir -p "${MOUNT_DIR}"
mount "${IMAGE_NAME}" "${MOUNT_DIR}"

# Ensure cleanup on failure
cleanup() {
    echo "[*] Cleaning up mounts..."
    set +e
    if mountpoint -q "${MOUNT_DIR}/proc"; then umount -l "${MOUNT_DIR}/proc"; fi
    if mountpoint -q "${MOUNT_DIR}/sys"; then umount -l "${MOUNT_DIR}/sys"; fi
    if mountpoint -q "${MOUNT_DIR}/dev"; then umount -l "${MOUNT_DIR}/dev"; fi
    if mountpoint -q "${MOUNT_DIR}/run"; then umount -l "${MOUNT_DIR}/run"; fi
    if mountpoint -q "${MOUNT_DIR}"; then umount -l "${MOUNT_DIR}"; fi
    echo "[+] Cleanup complete."
}
trap cleanup EXIT

echo "[*] Determining the latest Gentoo systemd stage3 tarball..."
STAGE3_TXT_URL="https://distfiles.gentoo.org/releases/amd64/autobuilds/current-stage3-amd64-systemd/latest-stage3-amd64-systemd.txt"
STAGE3_FILE=$(curl -s "${STAGE3_TXT_URL}" | grep -v '^#' | grep -v '^-' | grep -v '^=' | grep 'tar.xz' | cut -d' ' -f1)
STAGE3_URL="https://distfiles.gentoo.org/releases/amd64/autobuilds/current-stage3-amd64-systemd/${STAGE3_FILE}"

echo "[*] Downloading stage3 tarball: ${STAGE3_FILE}..."
if [ ! -f "stage3.tar.xz" ]; then
    curl -L -o stage3.tar.xz "${STAGE3_URL}"
else
    echo "[+] stage3.tar.xz already exists locally, skipping download."
fi

echo "[*] Extracting stage3 tarball to mount directory..."
tar -xpf stage3.tar.xz -C "${MOUNT_DIR}" --numeric-owner

echo "[*] Copying custom Portage configurations..."
mkdir -p "${MOUNT_DIR}/etc/portage/repos.conf"
cp make.conf "${MOUNT_DIR}/etc/portage/make.conf"
cp package.use "${MOUNT_DIR}/etc/portage/package.use"
cp package.accept_keywords "${MOUNT_DIR}/etc/portage/package.accept_keywords"
cp repos.conf "${MOUNT_DIR}/etc/portage/repos.conf/qubes.conf"

echo "[*] Cloning official Qubes Gentoo overlay (${QUBES_RELEASE})..."
mkdir -p "${MOUNT_DIR}/var/db/repos"
if ! git clone --depth 1 -b "${QUBES_RELEASE}" https://github.com/QubesOS/qubes-gentoo.git "${MOUNT_DIR}/var/db/repos/qubes-gentoo"; then
    echo "[!] Warning: Failed to clone branch ${QUBES_RELEASE}. Falling back to release4.2..."
    git clone --depth 1 -b release4.2 https://github.com/QubesOS/qubes-gentoo.git "${MOUNT_DIR}/var/db/repos/qubes-gentoo"
fi

echo "[*] Copying DNS resolv.conf from host..."
cp -L /etc/resolv.conf "${MOUNT_DIR}/etc/resolv.conf"

echo "[*] Mounting virtual filesystems..."
mount --types proc /proc "${MOUNT_DIR}/proc"
mount --rbind /sys "${MOUNT_DIR}/sys" && mount --make-rslave "${MOUNT_DIR}/sys"
mount --rbind /dev "${MOUNT_DIR}/dev" && mount --make-rslave "${MOUNT_DIR}/dev"
mount --bind /run "${MOUNT_DIR}/run" && mount --make-slave "${MOUNT_DIR}/run"

echo "[*] Creating chroot install script..."
cat << 'EOF' > "${MOUNT_DIR}/tmp/chroot_setup.sh"
#!/bin/bash
set -e
source /etc/profile

echo "[*] Initializing Portage news..."
eselect news read all || true

echo "[*] Syncing Gentoo Portage tree..."
emerge --sync --quiet

echo "[*] Installing Qubes OS integration packages (this will take some time)..."
emerge -v app-emulation/qubes-db \
          app-emulation/qubes-core-qrexec \
          app-emulation/qubes-core-agent \
          app-emulation/qubes-gui-agent

echo "[*] Enabling Qubes core systemd services..."
systemctl enable qubes-sysinit.service
systemctl enable qubes-db.service
systemctl enable qubes-mount-dirs.service
systemctl enable qubes-qrexec-agent.service
systemctl enable qubes-gui-agent.service

echo "[*] Configuring default Qubes 'user' account..."
groupadd -g 1000 user 2>/dev/null || true
useradd -u 1000 -g user -m -G wheel,audio,video -s /bin/bash user 2>/dev/null || true

echo "[*] Setting up passwordless sudo for admin commands..."
mkdir -p /etc/sudoers.d
echo "%wheel ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/qubes-wheel
chmod 0440 /etc/sudoers.d/qubes-wheel

echo "[*] Running final Portage cleanup..."
rm -rf /var/cache/distfiles/*
rm -rf /var/tmp/portage/*

echo "[+] Chroot setup completed successfully!"
EOF

chmod +x "${MOUNT_DIR}/tmp/chroot_setup.sh"

echo "[*] Executing chroot install script..."
chroot "${MOUNT_DIR}" /bin/bash /tmp/chroot_setup.sh

# Remove chroot setup script before unmounting
rm -f "${MOUNT_DIR}/tmp/chroot_setup.sh"

echo "[+] Gentoo Minimal template built successfully: ${IMAGE_NAME}"
echo "[*] You can now compress this image and import it into dom0."
