# Port status

This is the initial bootstrap state. Replace this template with the external agent's verified results.

| Area | State | Evidence / next action |
|---|---|---|
| Input package | Prepared and statically validated | See `BOOTSTRAP-VALIDATION.md`; rerun `scripts/check-inputs.sh` before work. |
| Mainline toolchain baseline | Untested | Fetch Linux 6.1 and run `DEFCONFIG=defconfig ./scripts/build-kernel.sh`. |
| ido SoC/panel inventory | Not started | Read supplied DTS/MDSS sources and complete `INVENTORY.md`. |
| ido mainline DTS/defconfig | Not started | Supply the missing MSM8939 hierarchy and implement ido through `linux-overlay/` and `patches/linux/`; 6.1 has native A405 support but no `msm8939.dtsi`. |
| 5.4+ adaptation | Not started | Record version-dependent APIs/backports and validate separately; 6.1 patch success is not 5.4+ evidence. |
| Freedreno host baseline | Untested | Run Mesa host build/tests before editing. |
| Android gralloc/hwcomposer integration | Not started | Compare pinned DRM components with supplied Qualcomm contracts. |
| Full Android image build | Not available here | Assign to full-tree integrator. |
| Physical display/GPU acceptance | Not available here | Assign to device-owning integrator. |
| Proprietary file removal | Not approved | Require coherent integration and physical acceptance first. |
