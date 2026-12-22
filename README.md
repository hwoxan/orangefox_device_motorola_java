# OrangeFox Recovery — Motorola Moto G20 (`java` / Unisoc UMS512)

Device tree própria do **OrangeFox Recovery** (`fox_12.1`, v1) para o **Motorola Moto G20 (`java`, SoC Unisoc T700 / UMS512 / board `p352`)**, construída com foco em estabilidade e guardrails anti-brick validados em hardware.

## Guardrails de Hardware (U-Boot Unisoc SHARKL5PRO)
- **Boot Header v2** (`pagesize=2048`, `kernel_offset=0x00008000`, `ramdisk_offset=0x05400000`, `tags_offset=0x00000100`, `dtb_offset=0x01f00000`)
- **Pinagem anti-rollback:** `--os_version 11.0.0 --os_patch_level 2023-03`
- **DTB em formato `DT_TABLE`** (`d7b7ab1e`) + **Kernel 4.14.193-ab66-3**
- **AVB Hash Footer obrigatório (64 MiB exatos)** via `avbtool add_hash_footer` (`testkey_rsa4096`)
- **Touchscreen + USB ConfigFS no ramdisk:** `oreo_ili9882n.ko`, `focaltech_touch.ko`, `NVT_Touch.ko` + firmware `ILITEK_FW_TXD_7806S`

Todos os 6 checks são validados automaticamente em `scripts/finalize_and_verify_bootimg.py` durante o build no GitHub Actions antes da publicação do artefato.

## Instalação Segura (Slot Inativo primeiro!)
> **Nunca apague o `boot.img` funcional da sua ROM antes de validar o novo recovery.**

1. Verifique qual slot está ativo (`a` ou `b`):
   ```bash
   fastboot getvar current-slot
   ```
2. Grave primeiro no **slot inativo** (ex.: se o ativo for `a`, grave em `boot_b`):
   ```bash
   fastboot flash boot_b OrangeFox-java-boot.img
   fastboot set_active b
   fastboot reboot recovery
   ```
3. Se o OrangeFox abrir com touch/USB OK, você pode manter ou gravar em ambos os slots. Se falhar, basta voltar ao bootloader e reativar o slot anterior (`fastboot set_active a`) ou regravar o `boot.img` da LineageOS.
