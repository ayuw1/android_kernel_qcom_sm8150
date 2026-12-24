# Dukungan Kernel Surya (POCO X3 NFC / POCO X3) untuk MIUI 14

Repo ini berbasis kernel CAF 4.14 (`4.14.357-openela`, SM8150/SDMMAGPIE/SDMSTEPPE)
dan sekarang menyertakan dukungan perangkat **surya** (POCO X3 NFC / POCO X3,
Snapdragon 732G / **SM7150**, CAF `ARCH_SDMMAGPIE`) untuk **MIUI 14 (Android 12)**.

Driver di-port dari referensi resmi Xiaomi
`MiCode/Xiaomi_Kernel_OpenSource` branch `surya-q-oss`, disesuaikan dengan API
kernel 4.14.357 di repo ini. `vendor/surya_defconfig` diselaraskan dengan
**config kernel stock MIUI 14 asli yang diekstrak langsung dari `boot.img`
ROM resmi surya** melalui workflow di bawah (tag `IKCFG_ST` di dalam image
kernel):

- ROM: `miui_SURYAGlobal_V14.0.2.0.SJGMIXM_9aaad01ef3_12.0.zip`
  (MD5 `9aaad01ef31ebf6817b2668ce5128fc8`, Android 12, MIUI 14 Global),
  diambil via HTTP Range dari mirror resmi
  `bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com`
  (`bigota.d.miui.com` menolak runner Actions dengan 403).
- `boot.img`: header v2, MD5 `ad86f426375018c5a1a894ac066506b6`.
- Kernel stock: `Linux version 4.14.190-perf-gc58615f0c505
  (builder@non-pangu-pod-mkdgs)` (Clang 10.0.7 Android NDK, 12 Juni 2023).
- Config hasil ekstraksi (161340 byte) tersimpan di branch
  `surya-miui14-kernel-extract` sebagai `kernel-extract/surya_stock_defconfig`.

Dari dump tersebut: `ARCH_SDMMAGPIE=y` + `ARCH_SM6150=y`, WALT + CORE_CTL,
`HZ_100`, `PELT_UTIL_HALFLIFE_32`, PSI aktif (tanpa `cgroup_disable=pressure`),
IR remote decoders, QPNP misc, `EXFAT_FS=m`, `MODULE_SIG_SHA512`, inline
encryption (`BLK_INLINE_ENCRYPTION`, `QTI_CRYPTO_COMMON`,
`SCSI_UFS_CRYPTO_QTI`, `MMC_CQ_HCI_CRYPTO_QTI`, `CRYPTO_DEV_QCOM_ICE`),
serta in-kernel Low Memory Killer **mati** seperti stock (userspace LMK).

Perbedaan yang disengaja terhadap dump stock:
- `CONFIG_MODULE_SIG_FORCE` tidak dinyalakan agar module unsigned / root
  tetap dapat dimuat.
- Nama simbol driver port: `AW8624_HAPTIC`, `DRV2624_HAPTIC`, dan
  `TOUCHSCREEN_NT36xxx_HOSTDL_SPI` (stock memakai varian `*_J20C` yang tidak
  ada di Kconfig 4.14.357 ini).
- `QCA_CLD_WLAN=y` dan `BUILD_ARM64_DT_OVERLAY=y` dari dukungan LineageOS
  untuk WCN3990 / dtbo.
- `FORTIFY_SOURCE` bergantung pada `!CC_IS_CLANG` dan `MSM_TZ_LOG` bergantung
  pada `DEBUG_FS` di tree ini, jadi tidak dipaksakan saat build memakai Clang.
- Beberapa opsi vendor-only stock MIUI 14 (`MIUI_ZRAM_MEMORY_TRACKING`,
  `MI_MEMORY_SYSFS`, `UFSHPB`, `EXFAT_DISCARD`, `LAST_LOG_MINIDUMP`,
  `TARGET_PROJECT_J20C`, dll.) tidak ada di Kconfig 4.14.357 ini dan tidak
  ditambahkan secara artifisial.
- Nilai integer stock yang ikut diselaraskan: `LOG_BUF_SHIFT=21`,
  `FRAME_WARN=4096`.

## Yang ditambahkan

- `arch/arm64/configs/vendor/surya_defconfig` — defconfig surya untuk MIUI 14:
  `ARCH_SDMMAGPIE`, inline encryption (`BLK_INLINE_ENCRYPTION`,
  `FS_ENCRYPTION_INLINE_CRYPT`, `MMC_CQ_HCI_CRYPTO_QTI`, `SCSI_UFS_CRYPTO_QTI`),
  exFAT, DT overlay, serta seluruh driver Xiaomi di bawah ini.
- **Touchscreen**: Novatek `NT36xxx` SPI host-download + `lct_tp_*` +
  `TOUCHSCREEN_XIAOMI_TOUCHFEATURE` (dibutuhkan HAL TouchFeature MIUI).
- **Fingerprint**: FPC1020 TEE (`fpc1020_tee`) dan Goodix GF3208.
- **Haptik / regulator**: Awinic AW8624, TI DRV2624, WL2866D.
- **Charging / baterai**: BQ2597X charge pump, DS28E16 battery verify
  (`ONEWIRE_GPIO`), `REVERSE_CHARGE`, serta patch Xiaomi pada `smb5`/`qg`/
  `step-chg-jeita`/PD policy engine (fast charge 33W, 6-pin battery, QC3.5/PPS).
- **Boot info**: `CONFIG_BOOT_INFO` (`/sys/kernel/bootinfo/powerup_reason`,
  `/proc/cpumaxfreq`) dari `pureason` di device tree bootloader.
- **Device tree fragments** (untuk dirangkai bersama DT surya milik vendor / AnyKernel3):
  `batterydata-M703-*.dtsi`, `dsi-panel-nt36672c-*.dtsi`, `haptic.dtsi`,
  `touchscreen.dtsi`.
- Patch kamera, LED flash, dan SPI (spidev / spi-geni-qcom) yang dibutuhkan
  vendor HAL Xiaomi.

## Cara build

Butuh toolchain arm64 (AOSP Clang + `CLANG_TRIPLE`, Proton Clang, atau
`aarch64-linux-gnu-gcc`), `make`, `bc`, `flex`, `bison`, `libssl-dev`.

```bash
# GCC
CROSS_COMPILE=aarch64-linux-gnu- ./build_surya.sh

# Clang
CLANG=/path/to/clang CLANG_TRIPLE=aarch64-linux-gnu- \
  CROSS_COMPILE=aarch64-linux-gnu- ./build_surya.sh
```

Jika punya dump firmware MIUI 14 (berisi `dtb.img` dan `dtbo.img` stock),
sertakan path-nya agar ikut disalin ke `out/`:

```bash
FIRMWARE_DUMP=/path/to/miui14-firmware-dump CROSS_COMPILE=aarch64-linux-gnu- ./build_surya.sh
```

Atau manual:

```bash
make ARCH=arm64 O=out vendor/surya_defconfig
make ARCH=arm64 O=out -j$(nproc) Image.gz modules
```

Hasil: `out/arch/arm64/boot/Image.gz` (dan `out/dtb.img`, `out/dtbo.img` bila
`FIRMWARE_DUMP` diberikan).

## Flash di MIUI 14

Ramdisk berasal dari `boot.img` MIUI 14, sedangkan AnyKernel3 untuk surya
umumnya **mengganti** `dtb.img` dan `dtbo.img` dari folder `kernels/`. Karena
repo ini tidak membangun board DTS surya, pakai `dtb.img` dan `dtbo.img` stock
dari dump firmware MIUI 14:

1. Backup partisi `boot` (stock MIUI 14).
2. Letakkan `Image.gz`, `dtb.img`, dan `dtbo.img` ke folder `kernels/` pada
   AnyKernel3 surya (ramdisk tetap dari boot.img).
3. Flash zip dari recovery, lalu reboot.

Jika boot loop / mati touchscreen / fingerprint: pastikan firmware/vendor
masih dari MIUI 14 yang sama dengan ROM, dan pastikan defconfig
`vendor/surya_defconfig` terpakai (cek `CONFIG_ARCH_SDMMAGPIE=y`).

## Catatan

- `surya` adalah POCO X3 NFC / POCO X3 (SM7150), **bukan** Redmi K20 Pro /
  Mi 9T Pro (`raphael`, SM8150). Keduanya didukung kernel ini lewat
  `vendor/surya_defconfig` dan `vendor/sm8150_defconfig` masing-masing.
- Fitur display khusus MIUI yang sangat terikat ke DRM lama
  (`xiaomi_frame_stat`, `dsi_panel_mi.h`) sengaja belum di-port agar tidak
  menimpa kode DRM 4.14.357 yang lebih baru.

## Referensi

- `MiCode/Xiaomi_Kernel_OpenSource` @ `surya-q-oss` (driver Xiaomi surya)
- ROM recovery MIUI 14 resmi surya
  `miui_SURYAGlobal_V14.0.2.0.SJGMIXM_9aaad01ef3_12.0.zip` (MD5
  `9aaad01ef31ebf6817b2668ce5128fc8`, dicatat di
  `XiaomiFirmwareUpdater/xmfirmwareupdater.github.io`), diambil sebagian
  (`boot.img` saja) lewat workflow.
- Rilis firmware MIUI 14 resmi
  `fw_surya_miui_SURYAGlobal_V14.0.2.0.SJGMIXM_9aaad01ef3_12.0.zip`
  (MD5 `15c5d347971b1c94c14335221ce6606b`) dipakai sebagai fallback bila
  mirror ROM tidak menyediakan `boot.img`.

## Workflow ekstraksi kernel MIUI 14

`.github/workflows/surya-miui14-kernel.yml` + `scripts/extract_surya_kernel.py`
menjalankan ekstraksi **hanya bagian kernel** dari ROM MIUI 14 resmi: memakai
HTTP Range (`remotezip`) untuk mengambil `boot.img` saja tanpa mengunduh ROM
2,9 GB, lalu mengekstrak `.config` (`IKCFG_ST`) dan string versi kernel,
kemudian commit ke branch `surya-miui14-kernel-extract`. Workflow ini sudah
berjalan sukses (run `51569756367`) dan menghasilkan
`kernel-extract/surya_stock_defconfig` + `kernel-info.txt`.

Untuk mengulang atau mengganti versi ROM:

```bash
gh workflow run surya-miui14-kernel.yml --ref arena/2e9f59ba-android-kernel-qcom-sm8150
```
