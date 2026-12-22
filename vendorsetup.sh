#
# OrangeFox Build Variables — Motorola Moto G20 (java)
#

FDEVICE="java"

fox_get_target_device() {
    local chkdev=$(echo "$BASH_SOURCE" | grep -w "$FDEVICE")
    if [ -n "$chkdev" ]; then
        FOX_BUILD_DEVICE="$FDEVICE"
    else
        chkdev=$(set | grep BASH_ARGV | grep -w "$FDEVICE")
        [ -n "$chkdev" ] && FOX_BUILD_DEVICE="$FDEVICE"
    fi
}

if [ -z "$1" ] && [ -z "$FOX_BUILD_DEVICE" ]; then
    fox_get_target_device
fi

if [ "$1" = "$FDEVICE" ] || [ "$FOX_BUILD_DEVICE" = "$FDEVICE" ]; then
    export ALLOW_MISSING_DEPENDENCIES=true
    export LC_ALL="C"

    # A/B Recovery-as-Boot
    export FOX_AB_DEVICE=1
    export OF_AB_DEVICE_WITH_RECOVERY_PARTITION=0
    export FOX_USE_TWRP_RECOVERY_IMAGE_BUILDER=1

    # Display 720x1600 (20:9 waterdrop notch)
    export OF_SCREEN_H=1600
    export OF_STATUS_H=80
    export OF_STATUS_INDENT_LEFT=48
    export OF_STATUS_INDENT_RIGHT=48
    export OF_HIDE_NOTCH=1
    export OF_CLOCK_POS=1
    export OF_ALLOW_DISABLE_NAVBAR=0

    # Hardware / Features
    export OF_USE_GREEN_LED=0
    export OF_FLASHLIGHT_ENABLE=0
    export OF_VANILLA_BUILD=1
    export OF_NO_TREBLE_COMPATIBILITY_CHECK=1
    export OF_NO_MIUI_PATCH_WARNING=1
    export OF_DISABLE_MIUI_SPECIFIC_FEATURES=1
    export OF_DONT_PATCH_ENCRYPTED_DEVICE=1
    export OF_SKIP_DECRYPTED_ADOPTED_STORAGE=1
    export OF_USE_MAGISKBOOT=1
    export OF_USE_MAGISKBOOT_FOR_ALL_PATCHES=1

    # Utilitarios uteis no recovery
    export FOX_USE_BASH_SHELL=1
    export FOX_ASH_IS_BASH=1
    export FOX_USE_TAR_BINARY=1
    export FOX_USE_SED_BINARY=1
    export FOX_USE_XZ_UTILS=1
    export FOX_USE_NANO_EDITOR=1
    export FOX_DELETE_AROMAFM=1
    export FOX_ENABLE_APP_MANAGER=1

    # Identificacao da build
    export OF_MAINTAINER="hwoxan"
    export OF_TARGET_DEVICES="java,moto_g20"
    export FOX_VARIANT="v1"
fi
