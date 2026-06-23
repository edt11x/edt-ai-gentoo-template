# Qubes OS Minimal Gentoo TemplateVM Builder

This repository contains the necessary configuration files and an automated bootstrapping script to create a highly optimized, lightweight **Minimal Gentoo TemplateVM** for **Qubes OS R4.3** (with compatibility options for R4.2).

Gentoo community templates have historically been resource-heavy because they build the toolchain into the VM. By enforcing a **minimal profile** and custom USE flags, this setup removes desktop environments, unused libraries, and massive compilation dependencies while preserving core Qubes OS integration.

## Repository Contents

*   [`make.conf`](file:///home/user/files/home/edt-ai-gentoo-template/make.conf): Portage compiler configuration optimized for size, performance, systemd, and basic virtualization.
*   [`package.use`](file:///home/user/files/home/edt-ai-gentoo-template/package.use): USE flag overrides to strip packages down to their core dependencies.
*   [`package.accept_keywords`](file:///home/user/files/home/edt-ai-gentoo-template/package.accept_keywords): Allows installation of testing (~amd64) Qubes OS integration packages to ensure compatibility with R4.3.
*   [`repos.conf`](file:///home/user/files/home/edt-ai-gentoo-template/repos.conf): Sets up Portage to fetch the official Gentoo tree and the official [`qubes-gentoo`](https://github.com/QubesOS/qubes-gentoo) overlay.
*   [`bootstrap_gentoo_minimal.sh`](file:///home/user/files/home/edt-ai-gentoo-template/bootstrap_gentoo_minimal.sh): Bash script that automates the creation, mount, installation, and cleanup of the template root image.

---

## Architectural Rationale

### 1. Stripped-Down Global USE Flags (`USE="-*"`)
By disabling all Portage default USE flags globally (`USE="-*"`) and selectively white-listing only critical features (like `systemd`, `ssl`, `network`, `python`), we prevent packages from pulling in massive desktop-environment suites (like Gnome/KDE libraries), audio daemons (Pulseaudio/Pipewire), or graphical libraries unless specifically requested.

### 2. Modern systemd Base with Merged-Usr
We use the modern Gentoo `systemd/merged-usr` stage3 tarball. Qubes OS R4.3 relies heavily on systemd features for inter-VM communication and initialization. Using a native systemd stage3 prevents transition glitches and simplifies agent service configuration.

### 3. Overlay Git Branches
To support Qubes OS 4.3, we clone the `release4.3` branch of the `qubes-gentoo` repository. If a specific package has not yet been fully updated, the script automatically falls back to `release4.2` while retaining the target keywords.

---

## How to Build the TemplateVM Image

### Prerequisites
*   A Fedora or Debian AppVM with networking enabled (to sync the Gentoo mirrors and overlays).
*   At least **15 GB** of free space in the build VM.
*   Root privileges (`sudo`).

### Build Steps

1.  **Grant Executable Permissions:**
    ```bash
    chmod +x bootstrap_gentoo_minimal.sh
    ```

2.  **Run the Bootstrapper:**
    ```bash
    sudo ./bootstrap_gentoo_minimal.sh
    ```
    This script will:
    *   Create a sparse file `gentoo-minimal-root.img` formatted with ext4.
    *   Query Gentoo mirrors and download the latest stable systemd stage3 tarball.
    *   Extract the stage3 tarball into the mounted image filesystem.
    *   Copy the optimized Portage config files from this repository into the image.
    *   Clone the official `qubes-gentoo` overlay repository matching the Qubes 4.3 branch.
    *   Chroot into the image, synchronize Portage, compile the Qubes core/GUI agent packages, configure systemd services, and create the default Qubes VM `user` account.
    *   Perform a thorough cleanup of distfiles, logs, and build temp directories.

3.  **Compress and Prepare the Image:**
    Once the builder successfully exits, compress the raw image:
    ```bash
    tar -czvf gentoo-minimal-root.tar.gz gentoo-minimal-root.img
    ```

---

## How to Import into Qubes OS Dom0

To load the built minimal template into your Qubes OS environment:

1.  **Transfer the archive to dom0** (run from dom0):
    ```bash
    qvm-run --pass-io <build-vm> 'cat /path/to/gentoo-minimal-root.tar.gz' > ~/gentoo-minimal-root.tar.gz
    ```

2.  **Extract the root image in dom0:**
    ```bash
    tar -xzvf ~/gentoo-minimal-root.tar.gz
    ```

3.  **Define and populate the new TemplateVM:**
    Create a new TemplateVM based on the image (using dummy kernel or custom kernel settings depending on your preference):
    ```bash
    qvm-create --template --label purple gentoo-minimal
    # Import the custom root image file into the template's system volume
    qvm-volume import gentoo-minimal:root ~/gentoo-minimal-root.img
    ```

4.  **Configure Preferences:**
    Ensure the template is properly flagged to use the standard PV kernel/virtmode settings matching Qubes 4.3 defaults.

---

## Post-Install Tips (Inside the Template VM)
If you need to install additional packages inside the VM later, make sure to temporarily increase the VM's memory limit (minimum **4GB to 8GB** RAM) in the Qube Settings before running compilation tasks. You can scale it back down to a minimal footprint once the `emerge` is complete.
