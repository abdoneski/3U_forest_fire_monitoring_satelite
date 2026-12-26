#include "hal.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    hal_i2c_inject_stuck(1U, true);
    uint8_t rx[2] = {0};
    assert(hal_i2c_write_read(1U, 0x1CU, NULL, 0U, rx, sizeof(rx), 20U) == CS_OK);

    hal_i2c_diag_t d;
    hal_i2c_get_diag(1U, &d);
    assert(!d.sda_stuck_low);
    assert(d.timeouts == 1U);
    assert(d.recoveries == 1U);
    assert(d.scl_toggles >= 5U && d.scl_toggles <= 9U);

    puts("test_i2c_recovery: PASS");
    return 0;
}
