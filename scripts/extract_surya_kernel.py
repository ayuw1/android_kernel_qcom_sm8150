#!/usr/bin/env python3
"""Extract only the kernel .config (and version string) from an official Xiaomi
MIUI ROM zip without downloading the whole ROM (HTTP Range requests).

Usage:
    python3 scripts/extract_surya_kernel.py ROM_URL OUT_DIR
"""
import gzip
import hashlib
import os
import re
import struct
import sys
import zlib

BOOT_MAGIC = b"ANDROID!"
IKCFG_ST = b"IKCFG_ST"
IKCFG_ED = b"IKCFG_ED"


def parse_boot_image(data):
    if data[:8] != BOOT_MAGIC:
        raise ValueError("not an Android boot image (bad magic)")
    (
        kernel_size, kernel_addr, ramdisk_size, ramdisk_addr,
        second_size, second_addr, tags_addr, page_size,
        header_version, os_version, name, cmdline, id_,
        extra_cmdline,
    ) = struct.unpack_from("<IIIIIIIIII16s512s32s1024s", data, 8)
    dtb_size = dtb_addr = 0
    header_size = page_size
    if header_version >= 1:
        recovery_dtbo_size, recovery_dtbo_offset, recovery_dtbo_addr = struct.unpack_from(
            "<III", data, 1632
        )
    if header_version >= 2:
        dtb_size, dtb_addr = struct.unpack_from("<II", data, 1644)
    if header_version >= 4:
        header_size = struct.unpack_from("<I", data, 1652)[0]
    kernel = data[page_size:page_size + kernel_size]
    return {
        "header_version": header_version,
        "page_size": page_size,
        "kernel_size": kernel_size,
        "ramdisk_size": ramdisk_size,
        "second_size": second_size,
        "cmdline": cmdline.split(b"\0", 1)[0].decode("utf-8", "replace"),
        "name": name.split(b"\0", 1)[0].decode("utf-8", "replace"),
        "dtb_size": dtb_size,
        "kernel": kernel,
    }


DTB_MAGIC = b"\xd0\x0d\xfe\xed"


def find_dtb(blob):
    """Return the first valid flat device tree blob inside blob, or None."""
    pos = 0
    while True:
        i = blob.find(DTB_MAGIC, pos)
        if i < 0:
            return None
        if len(blob) - i >= 40:
            size = struct.unpack_from(">I", blob, i + 4)[0]
            if 40 <= size <= len(blob) - i:
                return blob[i:i + size]
        pos = i + 4


def extract_kernel_and_config(kernel):
    trailing = b""
    if kernel[:2] == b"\x1f\x8b":
        dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
        kernel = dec.decompress(kernel) + dec.flush()
        trailing = dec.unused_data
    m = re.search(rb"Linux version [^\n\x00]+", kernel)
    version = m.group(0).decode("utf-8", "replace") if m else "unknown"
    s = kernel.find(IKCFG_ST)
    if s < 0:
        raise ValueError("kernel does not contain embedded IKCFG_ST config")
    s += len(IKCFG_ST)
    e = kernel.find(IKCFG_ED, s)
    if e < 0:
        raise ValueError("kernel does not contain IKCFG_ED marker")
    dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
    config = dec.decompress(kernel[s:e])
    return version, config, trailing


DEFAULT_MIRRORS = [
    "https://bn.d.miui.com/V14.0.2.0.SJGMIXM/miui_SURYAGlobal_V14.0.2.0.SJGMIXM_9aaad01ef3_12.0.zip",
    "https://cdnorg.d.miui.com/V14.0.2.0.SJGMIXM/miui_SURYAGlobal_V14.0.2.0.SJGMIXM_9aaad01ef3_12.0.zip",
    "https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/V14.0.2.0.SJGMIXM/miui_SURYAGlobal_V14.0.2.0.SJGMIXM_9aaad01ef3_12.0.zip",
    "https://hugeota.d.miui.com/V14.0.2.0.SJGMIXM/miui_SURYAGlobal_V14.0.2.0.SJGMIXM_9aaad01ef3_12.0.zip",
    "https://bigota.d.miui.com/V14.0.2.0.SJGMIXM/miui_SURYAGlobal_V14.0.2.0.SJGMIXM_9aaad01ef3_12.0.zip",
]
FIRMWARE_ZIP = (
    "https://github.com/XiaomiFirmwareUpdaterReleases/firmware_xiaomi_surya/"
    "releases/download/stable-28.07.2023/"
    "fw_surya_miui_SURYAGlobal_V14.0.2.0.SJGMIXM_9aaad01ef3_12.0.zip"
)
FIRMWARE_MD5 = "15c5d347971b1c94c14335221ce6606b"


def find_boot_entry(zf):
    names = zf.namelist()
    candidates = [n for n in names if os.path.basename(n).lower() == "boot.img"]
    return candidates[0] if candidates else None, names


def main():
    import requests
    from remotezip import RemoteZip

    out_dir = sys.argv[1]
    urls = sys.argv[2:] or DEFAULT_MIRRORS
    os.makedirs(out_dir, exist_ok=True)
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        "Referer": "https://xmfirmwareupdater.com/",
    })

    boot = dtbo = entry = source = None
    for url in urls:
        try:
            print(f"Trying range fetch: {url}", flush=True)
            with RemoteZip(url, session=session) as rz:
                entry, names = find_boot_entry(rz)
                if not entry:
                    print("  no boot.img in zip; entries: " + ", ".join(names[:20]))
                    continue
                info = rz.getinfo(entry)
                print(f"  boot.img entry: {entry} (compressed {info.compress_size} "
                      f"bytes, uncompressed {info.file_size} bytes)", flush=True)
                boot = rz.read(entry)
                source = url
                dtbo_names = [n for n in names if os.path.basename(n).lower() == "dtbo.img"]
                if dtbo_names:
                    dtbo = rz.read(dtbo_names[0])
                    print(f"  dtbo.img entry: {dtbo_names[0]} ({len(dtbo)} bytes)", flush=True)
                break
        except Exception as exc:
            print(f"  failed: {exc}", flush=True)

    if boot is None:
        # Last resort: download the small (78 MB) official firmware package.
        print(f"Falling back to firmware zip: {FIRMWARE_ZIP}", flush=True)
        r = session.get(FIRMWARE_ZIP, stream=True, timeout=120)
        r.raise_for_status()
        tmp = os.path.join(out_dir, "_firmware.zip")
        h = hashlib.md5()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
                h.update(chunk)
        if h.hexdigest() != FIRMWARE_MD5:
            raise ValueError(f"firmware zip MD5 mismatch: {h.hexdigest()}")
        import zipfile
        with zipfile.ZipFile(tmp) as zf:
            entry, names = find_boot_entry(zf)
            if not entry:
                raise SystemExit("no boot.img in firmware zip; entries: " + ", ".join(names))
            boot = zf.read(entry)
            source = FIRMWARE_ZIP
            dtbo_names = [n for n in names if os.path.basename(n).lower() == "dtbo.img"]
            if dtbo_names:
                dtbo = zf.read(dtbo_names[0])
        os.remove(tmp)

    hdr = parse_boot_image(boot)
    version, config, trailing = extract_kernel_and_config(hdr["kernel"])
    # Flat DTB can live in the boot image dtb section (v2+) or appended to Image.gz-dtb
    dtb = find_dtb(trailing) or find_dtb(boot[hdr["page_size"] + hdr["kernel_size"]:])
    md5 = hashlib.md5(boot).hexdigest()
    with open(os.path.join(out_dir, "surya_stock_defconfig"), "wb") as f:
        f.write(config)
    if dtb:
        with open(os.path.join(out_dir, "dtb.img"), "wb") as f:
            f.write(dtb)
        print(f"extracted dtb.img ({len(dtb)} bytes)")
    else:
        print("WARNING: no flat DTB found in boot.img")
    if dtbo:
        with open(os.path.join(out_dir, "dtbo.img"), "wb") as f:
            f.write(dtbo)
        print(f"extracted dtbo.img ({len(dtbo)} bytes)")
    else:
        print("WARNING: no dtbo.img found in ROM/firmware zip")
    with open(os.path.join(out_dir, "kernel-info.txt"), "w") as f:
        f.write(f"source_url: {source}\n")
        f.write(f"boot_img_entry: {entry}\n")
        f.write(f"boot_img_size: {len(boot)}\n")
        f.write(f"boot_img_md5: {md5}\n")
        f.write(f"boot_header_version: {hdr['header_version']}\n")
        f.write(f"boot_cmdline: {hdr['cmdline']}\n")
        f.write(f"dtb_size: {len(dtb) if dtb else 0}\n")
        f.write(f"dtbo_size: {len(dtbo) if dtbo else 0}\n")
        f.write(f"{version}\n")
    print(version)
    print(f"extracted {len(config)} bytes of kernel config")


if __name__ == "__main__":
    main()
