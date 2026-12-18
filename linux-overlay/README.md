# Mainline overlay

Mirror paths under Linux 6.1, for example:

- `arch/arm64/boot/dts/qcom/msm8939.dtsi` — required because the pinned 6.1 source does not provide it
- `arch/arm64/boot/dts/qcom/msm8939-xiaomi-ido.dts`
- `arch/arm64/configs/ido_freedreno_defconfig`

`scripts/fetch-sources.sh` copies this directory into `work/linux/` after verifying and extracting the pinned kernel. This README and `.gitkeep` are excluded.

Only new files belong here. Changes to existing mainline files belong in `patches/linux/` with application order and verification recorded. The overlay is a deliverable location; it does not yet contain an ido port.
