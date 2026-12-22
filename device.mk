#
# Device configuration — Motorola Moto G20 (java / Unisoc T700 / UMS512)
#

LOCAL_PATH := device/motorola/java

# Dynamic Partitions & A/B
PRODUCT_USE_DYNAMIC_PARTITIONS := true
AB_OTA_UPDATER := true

AB_OTA_PARTITIONS += \
    boot \
    dtbo \
    product \
    system \
    system_ext \
    vbmeta \
    vbmeta_product \
    vbmeta_system \
    vbmeta_system_ext \
    vbmeta_vendor \
    vendor

AB_OTA_POSTINSTALL_CONFIG += \
    RUN_POSTINSTALL_system=true \
    POSTINSTALL_PATH_system=system/bin/otapreopt_script \
    FILESYSTEM_TYPE_system=ext4 \
    POSTINSTALL_OPTIONAL_system=true

# A/B update engine & boot control
PRODUCT_PACKAGES += \
    otapreopt_script \
    cppreopts.sh \
    update_engine \
    update_engine_sideload \
    update_verifier \
    checkpoint_gc \
    bootctrl.default \
    android.hardware.boot@1.0-impl \
    android.hardware.boot@1.0-service

# Fastbootd & Health
PRODUCT_PACKAGES += \
    fastbootd \
    android.hardware.fastboot@1.0-impl-mock \
    android.hardware.health@2.1-impl \
    android.hardware.health@2.1-service

# F2FS tools
PRODUCT_PACKAGES += \
    sg_write_buffer \
    f2fs_io \
    check_f2fs
