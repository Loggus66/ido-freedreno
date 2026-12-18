# A09–A11 · Android display selection and remaining HAL work

At ceac692 and 155f572 the [A06 observations](ANDROID-LEGACY.md) apply
to the old selection. The new rules below are host results. See the
[build record](BUILD-RESULTS.md) and [full-tree checks](DEVICE-TEST-PLAN.md).
The [19 references](../manifests/DISPLAY-SOURCES.tsv) pin the following
work/a09 names, Git revisions and SHA-256 digests. Nothing here identifies
the owner’s final manifest, installed modules or physical panel.

## A09 · Make, init and VINTF

Apply patches/aosp/0001-ido-graphics.patch once on the supplied snapshot
and copy all of android-overlay/device, including the cyanogen directory.
The vendor destination of the single selected import is
/vendor/etc/init/hw/init.qcom.display.rc.

| Selection | Unset or false | IDO_FREEDRENO=true |
|---|---|---|
| Source of import | common rootdir/etc/init.qcom.display-legacy.rc | ido freedreno/init.qcom.display.rc |
| early-init and boot | lcd-backlight trigger, five pairs of fb0 chown and chmod | Only restorecon_recursive /dev/dri, conditional on ro.hardware.egl=mesa |
| ppd | Original disabled service and pps socket declaration | No declaration in selected fragments |
| LiveDisplay | sysfs package and manifest_livedisplay.xml with original calibration HAL | Both omitted |
| Legacy defaults | debug.enable.sglscale=1, debug.mdpcomp.idletime=600, persist.hwc.mdpcomp.enable=true, persist.hwc.ptor.enable=true | All four omitted |
| Additional gralloc usage before external additions | 0x02000000 | 0 |

The trigger and fb0 commands ended their respective actions. Making the
display import first keeps them after the parent and before USB/target
imports in the reviewed parser. parser.cpp processes regular files when
scanning a directory and calls EndFile. import_parser.cpp then follows
the saved imports in order. The hw subdirectory needs the explicit import.
board.mk passes a normalized list of device manifests to assemble_vintf.
The host test compares sorted canonical HAL XML with the original, dropping
only LiveDisplay for Mesa. The test models the order of the affected actions.
Android init and assemble_vintf were not run.

BoardConfigQcom.mk can append OR terms for bits 10, 13 and 21 on msm8916.
An empty assignment defeats its conditional default and can leave an
expression starting with an operator. Zero supplies an operand without
restoring bit 25. Check final flags in both builds. Old persistent values
may survive an OTA. Never clear data to hide that difference. Check
additional property sources, inherited packages and init scripts too.

Both paths retain 41 audited vendor copies, the light and memtrack
packages, perfd, KGSL ueventd entries and existing SELinux policy.
Omitting ppd from this rc leaves its binary and possible external clients
for review. Disabling LiveDisplay removes calibration in the experiment.
Brightness control is a separate HAL.

## A10 · AW2013 and panel brightness

lineage.xml lists hardware/lineage/interfaces. The two device dependency
lists do not replace that path. At cfcb4c8 the light/2.0-aw2013 Android.bp
declares the exact requested module and its rc starts ILight/default as
system. service.cpp opens /sys/class/leds/lcd-backlight/brightness for
output and max_brightness in that directory for input. Either open failure
returns before registerAsService. Button and RGB open failures log and
continue. Light.cpp can report SUCCESS after dispatch even when an output
stream has failed. Registration alone cannot prove a successful write.

The ido driver registers a backlight-class device with maximum 255 for
DCS. The other five DTS files have eleven PWM entries without interpolation.
Linux 6.1 drivers/video/backlight/pwm_bl.c uses the last index as maximum,
so these devices expose 0–10. The last table value 255 is a duty value.
For a grey input x, the reviewed service truncates x × max / 255. Changing
only the path would turn inputs 1–25 into index zero on all five PWM
tables. This is a calculation on sources, with no measured brightness.

Next, isolate an opt-in light implementation. Test identification by the
actual backlight provider, missing or ambiguous devices, safe range reads,
zero, nonzero minimum, monotonicity and write errors. Review DAC, SELinux,
probe timing and resume. Preserve rollback and audit RGB/buttons separately.
Do not guess a sysfs name or change panel timing or duty tables.

## A11 · Memory accounting

The reference lineage.xml selects lineage-18.1-caf-msm8916 for
hardware/qcom-caf/msm8916/display. BoardConfigQcom.mk maps BR_FAMILY to
msm8916 and qcom_target.mk can redirect the display path. In the default
case caf.mk selects libmemtrack. Its memtrack.mk compiles memtrack_msm.c
and kgsl.c as memtrack.msm8916. An override or different checkout can
change that conclusion. Confirm both paths with module-info.json.

With the CAF revision 4e02428, the count query returns two records. GL
and GRAPHICS data queries return -ENOENT for missing /d/kgsl/proc/123/mem.
The synthetic SurfaceFlinger control gives 4096 accounted and 4096
unaccounted bytes for GL. GRAPHICS returns 8192 unaccounted bytes,
excluding its egl_image entry. The supplied msm8909 parser also needs
KGSL but uses a different record format. Neither test runs a target HAL.

Review the real HIDL error path and the available DRM fdinfo and DMA-BUF
accounting on the pinned kernel before choosing a replacement. Preserve
process ownership, shared buffer treatment and explicit unsupported/error
results. No zero-filled fallback or debugfs permission expansion.
