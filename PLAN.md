# Project Plan & Memory: Qubes OS Minimal Gentoo Template

This document tracks session accomplishments, key decisions, known issues, and next steps for the Qubes OS Minimal Gentoo Template VM setup.

---

## 1. Accomplishments (This Session)
*   **Minimal Profile & Configs:** Established Portage configs (`make.conf`, `package.use`, `package.accept_keywords`, `repos.conf`) tailored for a minimal TemplateVM. Crucially, disabled default USE flags globally (`USE="-*"`) to prevent graphical desktop environments or unnecessary subsystems from bloat compiling.
*   **Overlay Definition:** Pointed Portage to track the official `qubes-gentoo` overlay via the release-specific git branch `release4.3` (compatible with Qubes OS 4.3).
*   **Automated Bootstrapping:** Developed `bootstrap_gentoo_minimal.sh` to construct a 10G sparse loop image, query/download the latest Gentoo systemd stage3, copy Portage configs, run an inner chroot setup script to emerge core Qubes services, configure systemd, create the `user` account, and clean build files.
*   **CLI Robustness & Help:** Updated the bootstrapping script with option parsing and `--help` text.
*   **Testing Suite:** Wrote `test_bootstrap.py` to validate Bash syntax, syntax of `make.conf`, structure of `package.use`, keywords in `package.accept_keywords`, formatting of `repos.conf`, and `--help` argument execution.
*   **Ignored Files:** Created `.gitignore` to prevent caching the 500MB stage3 archive or the 10GB raw system image.
*   **History Logs:** Archived dialog and context logs in `prompts_and_history.md`.

---

## 2. Key Decisions & Rationale
*   **Global `USE="-*"`**: Prevents dependency bloat. Gentoo templates on Qubes OS can easily swell to tens of gigabytes if default USE flags pull in X11/wayland/gnome components across standard system libraries.
*   **Systemd Profile**: Selected standard systemd over OpenRC to avoid initialization conflicts with Qubes OS 4.3 which relies heavily on systemd target definitions and presets.
*   **Merged-Usr Stage3**: Used modern Gentoo systemd layouts since Gentoo deprecates non-merged-usr layouts on modern systemd profiles.
*   **Testing Keywords**: Selected `~amd64` testing keywords for Qubes packages so that compatibility updates for the Qubes 4.3 interfaces are resolved correctly.

---

## 3. Known Issues & Limitations
*   **Long Compilation Duration:** The bootstrap script runs a sync and compilation inside a chroot. Since it builds core packages (and system library dependencies) from source, the process is CPU and memory intensive and can take hours.
*   **Memory Overhead:** If the builder VM has insufficient RAM, the compiler (`gcc` or `clang`) might fail with out-of-memory errors. The builder VM must be scaled to at least 4-8 GB RAM.

---

## 4. Next Steps & TODOs
1.  [ ] **Run Bootstrapper:** Invoke `sudo ./bootstrap_gentoo_minimal.sh` on the Fedora 43 build VM.
2.  [ ] **Check Errors with Gentoo AI Fixer:** If compilation fails on specific ebuild dependencies, use the companion tool `edt-ai-gentoo` to automatically query Gemini for target USE modifications.
3.  [ ] **Import Image to Dom0:** Follow the compression and transfer commands in `README.md` to import the final `gentoo-minimal-root.img` into dom0.
4.  [ ] **Test VM functionality:** Spin up a AppVM using the new `gentoo-minimal` template and check connectivity, clipboard exchange, and file copy protocols.
