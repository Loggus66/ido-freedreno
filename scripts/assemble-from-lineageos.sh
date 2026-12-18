#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 /absolute/path/to/lineageos/18_1 /absolute/path/to/ido-freedreno-bootstrap" >&2
  exit 2
fi

src=${1%/}
dest=${2%/}

for path in external/mesa3d external/libdrm hardware/qcom/display/msm8909 kernel/xiaomi/msm8916 device/xiaomi/ido vendor/xiaomi/ido; do
  if [[ ! -d "$src/$path" ]]; then
    echo "missing source input: $src/$path" >&2
    exit 1
  fi
done
if [[ -e "$dest/inputs" ]]; then
  echo "refusing to overwrite existing $dest/inputs; use a fresh bootstrap directory" >&2
  exit 1
fi

copy_tracked() {
  local repo=$1
  shift
  local list
  list=$(mktemp "$dest/.assemble.XXXXXX")
  git -C "$src/$repo" ls-files -z -- "$@" >"$list"
  if [[ -s $list ]]; then
    mkdir -p "$dest/inputs/$repo"
    (cd "$src/$repo" && tar --null --files-from=- -cf - <"$list") | tar -C "$dest/inputs/$repo" -xf -
  fi
  rm -f "$list"
}

copy_tracked external/mesa3d .
copy_tracked external/libdrm .
copy_tracked hardware/qcom/display Android.mk Android.bp msm8909
copy_tracked hardware/libhardware include/hardware
copy_tracked hardware/interfaces graphics
copy_tracked frameworks/native include headers/media_plugin libs/binder/include libs/nativebase libs/nativewindow libs/ui libs/gui opengl/include opengl/libs/EGL opengl/libs/GLES1_CM opengl/libs/GLES2 services/surfaceflinger/layerproto/include
copy_tracked system/core libsync libgrallocusage libcutils/include libutils/include libsystem/include include/sync include/system include/cutils include/utils

copy_tracked device/xiaomi/ido BoardConfig.mk device.mk vendor_prop.mk proprietary-files.txt overlay
copy_tracked device/cyanogen/msm8916-common BoardConfigCommon.mk msm8916.mk system_prop.mk system_prop_msm8916.mk system_prop_msm8939.mk msm8939.prop manifest.xml rootdir sepolicy

copy_tracked kernel/xiaomi/msm8916 \
  Makefile \
  arch/arm/boot/dts/qcom \
  arch/arm/boot/dts/skeleton.dtsi \
  arch/arm/boot/dts/skeleton64.dtsi \
  arch/arm64/configs/ido_defconfig \
  drivers/gpu/msm \
  drivers/video/msm/mdss \
  drivers/soc/qcom \
  drivers/clk/qcom \
  drivers/pinctrl \
  drivers/iommu \
  drivers/regulator \
  drivers/leds \
  include/uapi/linux \
  include/soc \
  include/dt-bindings \
  include/linux/ion.h \
  include/linux/msm_ion.h \
  include/linux/msm_mdp.h \
  include/linux/msm_kgsl.h \
  include/linux/msm-bus.h \
  include/linux/msm_bus.h

copy_tracked vendor/xiaomi/ido ido-vendor.mk Android.bp

built_kernel="$src/out/target/product/ido/obj/KERNEL_OBJ/arch/arm64/boot/Image.gz-dtb"
if [[ -f $built_kernel ]]; then
  mkdir -p "$dest/inputs/images"
  cp -a "$built_kernel" "$dest/inputs/images/ido-Image.gz-dtb"
else
  echo "note: no built Image.gz-dtb was present; the source-only package will omit it"
fi

gpu_paths=(
  proprietary/vendor/lib/egl
  proprietary/vendor/lib64/egl
  proprietary/etc/firmware/a420_pfp.fw
  proprietary/etc/firmware/a420_pm4.fw
  proprietary/vendor/firmware/a420_pfp.fw
  proprietary/vendor/firmware/a420_pm4.fw
)
for name in \
  libadreno_utils.so libc2d30-a4xx.so libC2D2.so libCB.so libgsl.so \
  libllvm-glnext.so libllvm-qcom.so libOpenCL.so libRSDriver_adreno.so \
  librs_adreno.so librs_adreno_sha1.so libsc-a3xx.so libscale.so; do
  gpu_paths+=("proprietary/vendor/lib/$name" "proprietary/vendor/lib64/$name")
done
copy_tracked vendor/xiaomi/ido "${gpu_paths[@]}"

mkdir -p "$dest/inputs/lineageos"
for repo in external hardware frameworks system device kernel; do
  if [[ -d "$dest/inputs/$repo" ]]; then
    mv "$dest/inputs/$repo" "$dest/inputs/lineageos/$repo"
  fi
done

for required in \
  inputs/lineageos/external/mesa3d/src/gallium/drivers/freedreno/a4xx/fd4_screen.c \
  inputs/lineageos/kernel/xiaomi/msm8916/arch/arm/boot/dts/qcom/msm8939-qrd-ido.dts \
  inputs/lineageos/device/cyanogen/msm8916-common/BoardConfigCommon.mk \
  inputs/vendor/xiaomi/ido/proprietary/vendor/lib/egl/libGLESv2_adreno.so \
  inputs/vendor/xiaomi/ido/proprietary/vendor/lib64/egl/libGLESv2_adreno.so; do
  if [[ ! -f "$dest/$required" ]]; then
    echo "assembly did not produce required input: $required" >&2
    exit 1
  fi
done

shopt -s globstar nullglob
firmware_files=("$dest"/inputs/vendor/xiaomi/ido/proprietary/**/a420_*.fw)
if [[ ${#firmware_files[@]} -ne 2 ]]; then
  echo "expected two A420 firmware files, found ${#firmware_files[@]}" >&2
  exit 1
fi

echo "assembled reference inputs in $dest/inputs"
