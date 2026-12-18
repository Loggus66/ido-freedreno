// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <stdint.h>

namespace ido {
// sysfs is /sys in the HAL and a private directory in the host tests.
// Return zero for one accepted sysfs write, otherwise a negative errno.
int setBacklight(const char* sysfs, uint32_t argb);
}
