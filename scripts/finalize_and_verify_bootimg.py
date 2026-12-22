#!/usr/bin/env python3
"""
Finaliza e valida o boot.img do OrangeFox para Motorola Moto G20 (java / Unisoc UMS512).

Guardrails obrigatorios (hardware-proven em U-Boot SHARKL5PRO):
  1. Magic ANDROID!, header_version == 2, pagesize == 2048
  2. Offsets: kernel=0x00008000, ramdisk=0x05400000, tags=0x00000100, dtb=0x01f00000
  3. os_version == 11.0.0 e os_patch_level == 2023-03 (raw 0x16000173)
  4. DTB presente com magic DT_TABLE (d7b7ab1e)
  5. Tamanho exato 67108864 bytes (64 MiB) com AVB hash footer (AVBf nos ultimos 64 bytes)
  6. Ramdisk contendo init.recovery.ums512_1h10.rc, 3 modulos .ko de touch e ILITEK_FW_TXD_7806S
"""

import argparse
import gzip
import lzma
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

EXPECTED_PARTITION_SIZE = 67108864  # 64 MiB
EXPECTED_HEADER_VERSION = 2
EXPECTED_PAGESIZE = 2048
EXPECTED_KERNEL_ADDR = 0x00008000
EXPECTED_RAMDISK_ADDR = 0x05400000
EXPECTED_TAGS_ADDR = 0x00000100
EXPECTED_DTB_ADDR = 0x01F00000
EXPECTED_OS_VERSION_RAW = 0x16000173  # 11.0.0 + 2023-03
EXPECTED_DTB_MAGIC = b"\xd7\xb7\xab\x1e"
MAX_RAMDISK_COMPRESSED_BYTES = 22 * 1024 * 1024  # 22 MiB (evitar estouro de buffer U-Boot Unisoc)

REQUIRED_RAMDISK_FILES = [
    "first_stage_ramdisk/fstab.ums512_1h10",
    "init.recovery.ums512_1h10.rc",
    "vendor/lib/modules/oreo_ili9882n.ko",
    "vendor/lib/modules/focaltech_touch.ko",
    "vendor/lib/modules/NVT_Touch.ko",
    "vendor/firmware/ILITEK_FW_TXD_7806S",
]


def align(size: int, page: int) -> int:
    return ((size + page - 1) // page) * page


def parse_header(data: bytes) -> dict:
    if len(data) < 1660:
        raise ValueError(f"boot.img muito pequeno: {len(data)} bytes")
    magic = data[0:8]
    (
        ksize,
        kaddr,
        rsize,
        raddr,
        ssize,
        saddr,
        taddr,
        psize,
        hver,
        osver,
    ) = struct.unpack("<10I", data[8:48])
    rec_dtbo_sz, rec_dtbo_off, hdr_sz, dtb_sz, dtb_addr = struct.unpack(
        "<IQIIQ", data[1632:1660]
    )
    os_v = osver >> 11
    os_p = osver & 0x7FF
    return {
        "magic": magic,
        "ksize": ksize,
        "kaddr": kaddr,
        "rsize": rsize,
        "raddr": raddr,
        "ssize": ssize,
        "saddr": saddr,
        "taddr": taddr,
        "psize": psize,
        "hver": hver,
        "osver_raw": osver,
        "os_version": f"{(os_v >> 14) & 0x7F}.{(os_v >> 7) & 0x7F}.{os_v & 0x7F}",
        "os_patch_level": f"{2000 + (os_p >> 4):04d}-{os_p & 0xF:02d}",
        "rec_dtbo_sz": rec_dtbo_sz,
        "rec_dtbo_off": rec_dtbo_off,
        "hdr_sz": hdr_sz,
        "dtb_sz": dtb_sz,
        "dtb_addr": dtb_addr,
    }


def extract_sections(data: bytes, hdr: dict):
    psize = hdr["psize"]
    off = psize
    kernel = data[off : off + hdr["ksize"]]
    off += align(hdr["ksize"], psize)
    ramdisk = data[off : off + hdr["rsize"]]
    off += align(hdr["rsize"], psize)
    off += align(hdr["ssize"], psize)
    off += align(hdr["rec_dtbo_sz"], psize)
    dtb = data[off : off + hdr["dtb_sz"]]
    raw_end = off + align(hdr["dtb_sz"], psize)
    return kernel, ramdisk, dtb, raw_end


def decompress_ramdisk(ramdisk: bytes) -> bytes:
    if ramdisk.startswith(b"\x1f\x8b"):
        return gzip.decompress(ramdisk)
    if ramdisk.startswith(b"\xfd7zXZ\x00"):
        return lzma.decompress(ramdisk)
    if ramdisk.startswith(b"\x04\x22\x4d\x18") or ramdisk.startswith(b"\x02\x21\x4c\x18"):
        proc = subprocess.run(["lz4", "-dc"], input=ramdisk, capture_output=True, check=True)
        return proc.stdout
    return ramdisk


def list_cpio_entries(cpio_bytes: bytes) -> set:
    proc = subprocess.run(
        ["cpio", "-t"],
        input=cpio_bytes,
        capture_output=True,
        check=True,
    )
    entries = set()
    for line in proc.stdout.decode(errors="ignore").splitlines():
        clean = line.strip().lstrip("./")
        if clean:
            entries.add(clean)
    return entries


def finalize_bootimg(boot_path: str, avbtool: str, key_path: str) -> None:
    with open(boot_path, "rb") as f:
        data = bytearray(f.read())

    hdr = parse_header(data)
    _, _, _, raw_end = extract_sections(data, hdr)

    # Remove footer antigo / padding excedente antes de reescrever header e aplicar AVB footer
    if len(data) > raw_end:
        print(f"[finalize] Truncando imagem de {len(data)} para {raw_end} bytes antes do avbtool...")
        data = data[:raw_end]

    # Garante os_version=11.0.0 e os_patch_level=2023-03
    if hdr["osver_raw"] != EXPECTED_OS_VERSION_RAW:
        print(
            f"[finalize] Ajustando os_version/patch de {hdr['os_version']}/{hdr['os_patch_level']} "
            f"(0x{hdr['osver_raw']:08x}) para 11.0.0/2023-03 (0x{EXPECTED_OS_VERSION_RAW:08x})"
        )
        struct.pack_into("<I", data, 44, EXPECTED_OS_VERSION_RAW)

    # Garante dtb_addr=0x01f00000
    if hdr["dtb_addr"] != EXPECTED_DTB_ADDR:
        print(
            f"[finalize] Ajustando dtb_addr de 0x{hdr['dtb_addr']:08x} para 0x{EXPECTED_DTB_ADDR:08x}"
        )
        struct.pack_into("<Q", data, 1652, EXPECTED_DTB_ADDR)

    with open(boot_path, "wb") as f:
        f.write(data)

    avb_cmd = ["python3", avbtool] if avbtool.endswith(".py") else [avbtool]
    cmd = avb_cmd + [
        "add_hash_footer",
        "--image",
        boot_path,
        "--partition_size",
        str(EXPECTED_PARTITION_SIZE),
        "--partition_name",
        "boot",
        "--key",
        key_path,
        "--algorithm",
        "SHA256_RSA4096",
        "--rollback_index",
        "0",
    ]
    print("[finalize] Executando:", " ".join(cmd))
    subprocess.run(cmd, check=True)


def verify_bootimg(boot_path: str, avbtool: str = None) -> None:
    with open(boot_path, "rb") as f:
        data = f.read()

    hdr = parse_header(data)
    _, ramdisk, dtb, _ = extract_sections(data, hdr)

    errors = []

    if hdr["magic"] != b"ANDROID!":
        errors.append(f"Magic invalido: {hdr['magic']!r}")
    if hdr["hver"] != EXPECTED_HEADER_VERSION:
        errors.append(f"header_version={hdr['hver']} (esperado {EXPECTED_HEADER_VERSION})")
    if hdr["psize"] != EXPECTED_PAGESIZE:
        errors.append(f"pagesize={hdr['psize']} (esperado {EXPECTED_PAGESIZE})")
    if hdr["kaddr"] != EXPECTED_KERNEL_ADDR:
        errors.append(f"kernel_addr=0x{hdr['kaddr']:08x} (esperado 0x{EXPECTED_KERNEL_ADDR:08x})")
    if hdr["raddr"] != EXPECTED_RAMDISK_ADDR:
        errors.append(f"ramdisk_addr=0x{hdr['raddr']:08x} (esperado 0x{EXPECTED_RAMDISK_ADDR:08x})")
    if hdr["taddr"] != EXPECTED_TAGS_ADDR:
        errors.append(f"tags_addr=0x{hdr['taddr']:08x} (esperado 0x{EXPECTED_TAGS_ADDR:08x})")
    if hdr["dtb_addr"] != EXPECTED_DTB_ADDR:
        errors.append(f"dtb_addr=0x{hdr['dtb_addr']:08x} (esperado 0x{EXPECTED_DTB_ADDR:08x})")
    if hdr["osver_raw"] != EXPECTED_OS_VERSION_RAW:
        errors.append(
            f"os_version/patch={hdr['os_version']}/{hdr['os_patch_level']} "
            f"(esperado 11.0.0/2023-03 = 0x{EXPECTED_OS_VERSION_RAW:08x})"
        )
    if hdr["dtb_sz"] == 0 or not dtb.startswith(EXPECTED_DTB_MAGIC):
        errors.append(
            f"DTB invalido: size={hdr['dtb_sz']} magic={dtb[:4].hex()} (esperado DT_TABLE d7b7ab1e)"
        )
    if hdr["rsize"] > MAX_RAMDISK_COMPRESSED_BYTES:
        errors.append(
            f"Ramdisk comprimido muito grande: {hdr['rsize']} bytes (limite {MAX_RAMDISK_COMPRESSED_BYTES})"
        )
    if len(data) != EXPECTED_PARTITION_SIZE:
        errors.append(f"Tamanho total={len(data)} bytes (esperado {EXPECTED_PARTITION_SIZE})")
    if data[-64:-60] != b"AVBf":
        errors.append(f"AVB footer ausente nos ultimos 64 bytes (encontrado {data[-64:-60]!r})")

    try:
        cpio_bytes = decompress_ramdisk(ramdisk)
        entries = list_cpio_entries(cpio_bytes)
        for req in REQUIRED_RAMDISK_FILES:
            if req not in entries:
                errors.append(f"Arquivo obrigatorio ausente no ramdisk: {req}")
    except Exception as exc:
        errors.append(f"Falha ao inspecionar ramdisk: {exc}")

    if avbtool:
        avb_cmd = ["python3", avbtool] if avbtool.endswith(".py") else [avbtool]
        res = subprocess.run(avb_cmd + ["info_image", "--image", boot_path], capture_output=True, text=True)
        if res.returncode != 0:
            errors.append(f"avbtool info_image falhou: {res.stderr.strip()}")
        else:
            print("[verify] avbtool info_image OK:")
            print(res.stdout.strip())

    print(
        f"[verify] magic={hdr['magic']} hver={hdr['hver']} pagesize={hdr['psize']} "
        f"kaddr=0x{hdr['kaddr']:08x} raddr=0x{hdr['raddr']:08x} taddr=0x{hdr['taddr']:08x} "
        f"dtb_addr=0x{hdr['dtb_addr']:08x} dtb_sz={hdr['dtb_sz']} "
        f"os={hdr['os_version']}/{hdr['os_patch_level']} total={len(data)}"
    )

    if errors:
        print("\n[ERRO] FALHA NOS GUARDRAILS ANTI-BRICK DO MOTO G20:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)

    print("[verify] TODOS OS 6 GUARDRAILS DO MOTO G20 (UNISOC UMS512) APROVADOS.")


def update_zip_bootimg(zip_path: str, boot_path: str) -> None:
    tmp_zip = zip_path + ".tmp"
    replaced = False
    with zipfile.ZipFile(zip_path, "r") as zin, zipfile.ZipFile(
        tmp_zip, "w", compression=zipfile.ZIP_DEFLATED
    ) as zout:
        for item in zin.infolist():
            if item.filename in ("boot.img", "recovery.img"):
                with open(boot_path, "rb") as bf:
                    zout.writestr("boot.img", bf.read())
                replaced = True
            else:
                zout.writestr(item, zin.read(item.filename))
    if replaced:
        shutil.move(tmp_zip, zip_path)
        print(f"[zip] Atualizado boot.img validado dentro de {zip_path}")
    else:
        os.remove(tmp_zip)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--boot", required=True, help="Caminho para boot.img")
    parser.add_argument("--avbtool", default=None, help="Caminho para avbtool")
    parser.add_argument("--key", default=None, help="Caminho para testkey_rsa4096.pem")
    parser.add_argument("--zip", default=None, help="Opcional: OrangeFox-*.zip para atualizar boot.img")
    parser.add_argument("--verify-only", action="store_true", help="Apenas validar sem alterar")
    args = parser.parse_args()

    if not args.verify_only:
        if not args.avbtool or not args.key:
            parser.error("--avbtool e --key sao obrigatorios fora de --verify-only")
        finalize_bootimg(args.boot, args.avbtool, args.key)

    verify_bootimg(args.boot, args.avbtool)

    if args.zip and not args.verify_only and os.path.isfile(args.zip):
        update_zip_bootimg(args.zip, args.boot)


if __name__ == "__main__":
    main()
