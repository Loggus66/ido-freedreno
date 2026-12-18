// SPDX-License-Identifier: GPL-2.0-only
// Host inputs for the unmodified Linux 6.1 PWM arithmetic. No device I/O.
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef uint64_t u64;
#define NSEC_PER_SEC 1000000000L
#define ARRAY_SIZE(x) (sizeof(x) / sizeof((x)[0]))
#define DIV_ROUND_UP_ULL(n, d) (((n) + (d) - 1) / (d))
#define div64_u64(n, d) ((n) / (d))
#define do_div(n, d) ((n) /= (d))
#define ilog2(n) (63 - __builtin_clzll(n))
#define min(a, b) ((a) < (b) ? (a) : (b))

struct pwm_state { u64 period; };
struct pwm_device { struct pwm_state state; };
struct pwm_bl_data {
    struct pwm_device *pwm;
    unsigned int lth_brightness, *levels, scale;
};
struct lpg_channel {
    uint16_t pwm_value;
    u64 period;
    unsigned int clk_sel, pre_div_sel, pre_div_exp;
};

#include "pwm-functions.inc"

int main(int argc, char **argv)
{
    struct pwm_device pwm = {0};
    struct lpg_channel chan = {0};
    unsigned int levels[11];
    struct pwm_bl_data bl = { .pwm = &pwm, .levels = levels };

    assert(argc == 13);
    pwm.state.period = strtoul(argv[1], NULL, 10);
    for (unsigned int i = 0; i < ARRAY_SIZE(levels); i++) {
        levels[i] = strtoul(argv[i + 2], NULL, 10);
        if (levels[i] > bl.scale)
            bl.scale = levels[i];
    }
    assert(bl.scale == 255);
    assert(lpg_calc_freq(&chan, pwm.state.period) == 0);
    printf("%llu %u %u %u", (unsigned long long)chan.period,
           chan.clk_sel, chan.pre_div_sel, chan.pre_div_exp);
    for (unsigned int i = 0; i < ARRAY_SIZE(levels); i++) {
        lpg_calc_duty(&chan, compute_duty_cycle(&bl, i));
        printf(" %u", (unsigned int)chan.pwm_value);
    }
    puts("");
}
