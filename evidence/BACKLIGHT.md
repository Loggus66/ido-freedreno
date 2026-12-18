# A10 and K21 · Linux 6.1 backlight integration

The new Android path is opt-in. The [A09 audit](DISPLAY-SPLIT.md)
describes the original AW2013 dependency. Reproduction commands and test
limits are in [BUILD-RESULTS](BUILD-RESULTS.md). The [17 references](../manifests/LIGHT-SOURCES.tsv)
map names below to exact source URLs and SHA-256 digests.

## A10 · ILight 2.0

At 42259dd, apply the single updated patches/aosp/0001-ido-graphics.patch
to the clean snapshot and copy the entire android-overlay/device tree.
Use the [integration sequence](DEVICE-TEST-PLAN.md). Keep the existing
ILight/default declaration in the shared manifest.

| Build | Selected package | Contract |
|---|---|---|
| Unset or false | android.hardware.light@2.0-service.aw2013 | Preserve original 3.10 LCD, buttons and RGB behavior |
| IDO_FREEDRENO=true | android.hardware.light@2.0-service.ido | Only steady BACKLIGHT in USER or SENSOR mode |

The new service is under device/xiaomi/ido/freedreno/light. It has no LED
trigger writes, RGB or button implementation. The current 6.1 port does
not establish those providers. Requests for other lights or flashing
return LIGHT_NOT_SUPPORTED. Low persistence and unknown brightness modes
return BRIGHTNESS_NOT_SUPPORTED. Failed sysfs operations return UNKNOWN
and log the negative errno. No successful response is synthesized.

The service registers independently of probe order. Each request resolves
the two allowed directories again, pins one directory descriptor, checks
max_brightness and issues a single complete brightness write. Both or
neither present, unexpected maxima, malformed data, symlink attributes
and short writes fail. Unrelated devices are ignored. A failed request
needs another framework call after probe or rebind. Check whether the
framework suppresses a retry of the same value.

### Modeled provider paths

Both paths below are relative to /sys/devices/platform/. The choice
follows the compiled DTB, with no user-supplied panel selection in the HAL.

| Provider | Directory | Required maximum |
|---|---|---|
| Five PWM DTBs | backlight/backlight/backlight | 10 |
| NT35596 SKUK DCS | soc@0/1a00000.display-subsystem/1a98000.dsi/1a98000.dsi.0/backlight/1a98000.dsi.0 | 255 |

Linux 6.1 drivers/of/platform.c names the platform devices. The root
backlight node and soc@0 have no reg. The display subsystem and DSI host
use the translated addresses. drivers/gpu/drm/msm/msm_mdss.c populates
the children. msm/dsi/dsi_host.c and drm_mipi_dsi.c give the channel-zero
device its parent and suffix. panel-xiaomi-ido.c uses the DSI device name
for DCS. pwm_bl.c uses the platform device name. drivers/base/core.c
adds the class directory under the parent for these non-class parents.
drivers/video/backlight/backlight.c registers the supplied name.
Verify the actual paths and absence of additional aliases on the phone.

The adapter uses the integer RGB weights from types.hal and ignores
alpha. DCS receives the resulting luminance directly. PWM truncates the
product of luminance and 10 divided by 255, then raises a nonzero
luminance that would become zero to index 1. Grey 0 stays off, 1–50
share index 1 and 255 selects index 10. The change only affects 1–25.
No claim of 256 distinct light intensities follows from a 256-input test.

### Permissions and integration

Android 11 ueventd_parser.cpp handles sysfs rules with five fields and
has no init-style import. The existing vendor ueventd.rc module appends
two exact rules only for the experiment using LOCAL_PREBUILT_MODULE_FILE.
No second vendor rc is installed. The [boot references](../manifests/BOOT-SOURCES.tsv)
include devices.cpp, which applies rules on add, change and online before
checking device numbers. Both brightness files get 0660 root system.
Maximum values retain normal read-only permissions.

The service runs as system in vendor_ido_light, separate from the
downstream hal_light_default grant on generic sysfs. Four genfs entries
label the two brightness files for writing and maxima for reading.
Platform hal_light rules can still grant access to sysfs_leds. Check
the merged policy, including any inherited grants and neverallows.
The host test evaluates the Make recipe with simplified prebuilt macros,
checks policy text and the HIDL interface, and compiles Backlight.cpp
with the pinned unique_fd.h. It does not compile service.cpp against
generated HIDL headers, run Soong or Kati, compile SELinux policy, or
exercise init, the binder service or a physical backlight.

## K21 · PM8916 PWM rounding

At cea6802 the [host test](../scripts/test-ido-pwm.py) verifies the four
Linux files against SHA-256 pins matched to the 6.1 archive. It compiles
pwm_get_state, compute_duty_cycle, lpg_calc_freq and lpg_calc_duty with
a [small arithmetic harness](../tests/ido-pwm.c). Each PWM table and
requested period comes from the built DTB. The DCS SKU is excluded.

For the enabled path the PWM core caches the requested period. pwm_bl
scales the table entry by that period. LPG picks a shorter available
period, then limits the duty code to 511. The last indices converge.

| DTB group | Requested ns | LPG period ns, rounded up | Indices at 511 | First nonzero code, original → control |
|---|---:|---:|---|---|
| NT35596 EBBG, R63350 | 40000 | 26667 | 8–10 | 2 → 1 |
| HX8394F, NT35521S | 100000 | 80000 | 9–10 | 10 → 8 |
| ILI9881C | 100000 | 80000 | 9–10 | 2 → 2 |

Using the rounded period as a synthetic request restores 11 distinct
codes for all five tables with unchanged clock source, divider and
exponent. Some minimum pulses become shorter. Keep original periods
and tables pending downstream comparison and electrical checks. No
control value was applied to a DTB. The simulation covers arithmetic
only. pwm_backlight_update_status can ignore PWM apply errors, and the
DCS driver skips transfers while unprepared. A completed write cannot
prove the waveform, panel response, safe brightness or resume behavior.
