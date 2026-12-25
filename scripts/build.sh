#!/bin/bash
# Runs as root inside ubuntu:22.04; the OpenWrt build itself runs as "builder".
set -euo pipefail

if [ "$(id -u)" = 0 ]; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y build-essential clang flex bison g++ gawk gettext git \
    libncurses5-dev libssl-dev python3 python3-distutils rsync swig unzip \
    zlib1g-dev file wget curl zstd imagemagick ca-certificates
  useradd -m builder
  mkdir -p /repo/out
  chown builder /repo/out
  exec su builder -c "bash /repo/scripts/build.sh"
fi

TAG=v23.05.3
cd "$HOME"
git clone --branch "$TAG" https://github.com/openwrt/openwrt.git openwrt
cd openwrt

grep -q '^LINUX_VERSION-5.15 = .150$' include/kernel-5.15 ||
  { echo "Kernel is not 5.15.150"; exit 1; }

# Device definition from the pending pull request, used only for LED/button GPIOs
PRDTS=/tmp/pr.dts
git fetch --depth 1 origin refs/pull/25040/head &&
  git show FETCH_HEAD:target/linux/ath79/dts/qca9563_comfast_cf-wa350.dts > "$PRDTS" ||
  : > "$PRDTS"

python3 /repo/scripts/add-device.py . "$PRDTS"

./scripts/feeds update -a
./scripts/feeds install -a
bash /repo/scripts/brand-argon.sh .

cp -r /repo/files files
chmod +x files/etc/uci-defaults/* files/etc/init.d/*
cp /repo/config.seed .config
make defconfig

for s in TARGET_ath79_generic_DEVICE_comfast_cf-wa350 PACKAGE_luci-theme-argon PACKAGE_luci-base; do
  grep -qx "CONFIG_$s=y" .config || { echo "CONFIG_$s was not selected"; exit 1; }
done
if grep -qx "CONFIG_PACKAGE_luci-theme-bootstrap=y" .config; then
  echo "Unwanted theme selected: bootstrap"; exit 1
fi

make -j"$(nproc)" download
make -j"$(nproc)" || make -j1 V=s

OUT=bin/targets/ath79/generic
grep -q '^kernel - 5\.15\.150' "$OUT"/*.manifest ||
  { echo "Built kernel is not 5.15.150"; exit 1; }
cp "$OUT"/*comfast_cf-wa350* /repo/out/
cp "$OUT"/*.manifest /repo/out/
cp .config /repo/out/build.config
(cd /repo/out && sha256sum * > SHA256SUMS)
