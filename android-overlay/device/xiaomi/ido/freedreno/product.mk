# Opt-in only. Keep the existing 2.0 allocator/mapper and 2.1 composer HALs.
ifneq ($(TARGET_PRODUCT),lineage_ido)
$(error IDO_FREEDRENO is for lineage_ido only)
endif

PRODUCT_SOONG_NAMESPACES += external/mesa3d
PRODUCT_PACKAGES += \
    libGLES_mesa:32 libGLES_mesa:64 \
    gallium_dri:32 gallium_dri:64 \
    gralloc.ido:32 gralloc.ido:64 \
    hwcomposer.ido \
    android.hardware.light@2.0-service.ido

PRODUCT_PROPERTY_OVERRIDES += \
    ro.hardware.egl=mesa \
    ro.hardware.gralloc=ido \
    ro.hardware.hwcomposer=ido

PRODUCT_COPY_FILES += \
    device/xiaomi/ido/freedreno/init.qcom.display.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/hw/init.qcom.display.rc \
    device/xiaomi/ido/freedreno/fstab.first-stage:$(TARGET_COPY_OUT_RAMDISK)/fstab.qcom \
    vendor/xiaomi/ido/proprietary/vendor/firmware/a420_pfp.fw:$(TARGET_COPY_OUT_VENDOR)/firmware/qcom/a420_pfp.fw \
    vendor/xiaomi/ido/proprietary/vendor/firmware/a420_pm4.fw:$(TARGET_COPY_OUT_VENDOR)/firmware/qcom/a420_pm4.fw
