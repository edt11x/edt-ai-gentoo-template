#!/bin/bash
# Build the Qubes R4.3 gentoo-xfce template RPM with qubes-builderv2 + docker.
# Run from a Fedora qube (an AppVM is fine). See README.md.
set -euo pipefail
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${WORK:-$HOME/gentoo-build}"
QB="$WORK/qubes-builderv2"
mkdir -p "$WORK"
[ -d "$QB" ] || git clone https://github.com/QubesOS/qubes-builderv2.git "$QB"
cp "$REPO_DIR/builder.yml" "$QB/builder.yml"
cd "$QB"

# Docker keeps its data in $WORK (on the private volume), not on the
# small, non-persistent root filesystem of an AppVM.
if [ ! -f /etc/docker/daemon.json ]; then
    sudo mkdir -p /etc/docker
    echo "{ \"data-root\": \"$WORK/docker-data\", \"features\": { \"containerd-snapshotter\": false } }" | sudo tee /etc/docker/daemon.json
fi
if ! command -v docker >/dev/null || ! python3 -c 'import docker, click, yaml' 2>/dev/null; then
    sudo dnf install -y $(cat dependencies-fedora.txt)
fi
sudo systemctl restart docker
sudo usermod -aG docker "$USER" || true
if ! sudo docker image inspect qubes-builder-fedora >/dev/null 2>&1; then
    tools/generate-container-image.sh docker
fi

# A failed template build leaves loop devices attached to deleted image files
# inside removed containers (no build may be running when this is called); detach them so the disk space comes back.
cleanup_loops() {
    sudo losetup -nO NAME,BACK-FILE | awk '/\/builder\/build\/(prepared_images|qubeized_images)\//{print $1}' |
        while read -r dev; do sudo losetup -d "$dev" && echo "detached $dev"; done
}
trap cleanup_loops EXIT
cleanup_loops

python3 "$REPO_DIR/scripts/patch-qubes-builderv2.py" "$QB"
SRC="$QB/artifacts/sources/builder-gentoo"
[ -d "$SRC" ] || sg docker -c "./qb -c builder-gentoo package fetch"
python3 "$REPO_DIR/scripts/patch-builder-gentoo.py" "$SRC"
time sg docker -c "./qb -t gentoo-xfce template prep build"
find artifacts/templates -name '*.rpm' -exec ls -l {} +
