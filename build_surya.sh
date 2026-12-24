#!/bin/bash
# SPDX-License-Identifier: GPL-2.0
#
# Build helper for Xiaomi POCO X3 NFC / POCO X3 (surya, SM7150 / sdmmagpie)
# running MIUI 14 (Android 12, 4.14 kernel).
#
# Usage:
#   CROSS_COMPILE=aarch64-linux-gnu- ./build_surya.sh
#   CLANG=/path/to/clang CLANG_TRIPLE=aarch64-linux-gnu- \
#       CROSS_COMPILE=aarch64-linux-gnu- ./build_surya.sh
#
# The resulting kernel (Image.gz) is written to out/arch/arm64/boot/Image.gz.
# Use it with AnyKernel3 while keeping the stock ramdisk, dtb and dtbo from
# your MIUI 14 boot / vendor partitions.

set -e

ARCH=arm64
DEFCONFIG=vendor/surya_defconfig
OUT_DIR=${OUT_DIR:-out}
JOBS=${JOBS:-$(nproc)}

MAKE_ARGS=(
    "ARCH=${ARCH}"
    "O=${OUT_DIR}"
)

if [ -n "${CLANG}" ]; then
    MAKE_ARGS+=("CC=${CLANG}")
    if [ -n "${CLANG_TRIPLE}" ]; then
        MAKE_ARGS+=("CLANG_TRIPLE=${CLANG_TRIPLE}")
    fi
fi

if [ -n "${CROSS_COMPILE}" ]; then
    MAKE_ARGS+=("CROSS_COMPILE=${CROSS_COMPILE}")
else
    echo "ERROR: set CROSS_COMPILE (e.g. aarch64-linux-gnu-) or CLANG + CLANG_TRIPLE" >&2
    exit 1
fi

if [ -n "${KBUILD_BUILD_USER}" ]; then
    MAKE_ARGS+=("KBUILD_BUILD_USER=${KBUILD_BUILD_USER}")
fi
if [ -n "${KBUILD_BUILD_HOST}" ]; then
    MAKE_ARGS+=("KBUILD_BUILD_HOST=${KBUILD_BUILD_HOST}")
fi

echo "==> Building surya (MIUI 14) with ${DEFCONFIG}"
make "${MAKE_ARGS[@]}" "${DEFCONFIG}"
make "${MAKE_ARGS[@]}" -j"${JOBS}" Image.gz modules

echo "==> Kernel ready: ${OUT_DIR}/arch/arm64/boot/Image.gz"

# Surya AnyKernel3 packages replace dtb.img and dtbo.img from the firmware,
# so copy the stock ones from a MIUI 14 firmware dump when available.
if [ -n "${FIRMWARE_DUMP}" ]; then
    for img in dtb.img dtbo.img; do
        if [ -f "${FIRMWARE_DUMP}/${img}" ]; then
            cp "${FIRMWARE_DUMP}/${img}" "${OUT_DIR}/${img}"
            echo "==> Copied ${img} from firmware dump: ${OUT_DIR}/${img}"
        fi
    done
fi
