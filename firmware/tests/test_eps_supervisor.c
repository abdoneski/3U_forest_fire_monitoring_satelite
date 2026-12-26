#include "eps_logic.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    /* Verify ratiometric 3V3_REF / 27.4k / 10k B=3950 NTC lookup */
    assert(eps_ntc_mv_to_dc(1818U) == 0);
    assert(eps_ntc_mv_to_dc(1732U) == 20);
    assert(eps_ntc_mv_to_dc(1562U) == 60);
    assert(eps_ntc_mv_to_dc(2244U) == -100);
    assert(eps_ntc_mv_to_dc(452U) == 450);
    assert(eps_ntc_mv_to_dc(1910U) < 0); /* Cold < 0 C */

    eps_ctx_t e;
    eps_logic_init(&e);
    assert(e.pay_veto); /* Default fail-safe veto HIGH at boot */

    bool faults[RAIL_COUNT] = {0};

    /* Stowed: burn timer stays 0, pay_veto stays HIGH */
    eps_logic_step_1s(&e, 7400U, 1399U, false, false, true, faults);
    assert(e.burn_timer_s == 0U && !e.burn_arm_allowed && e.pay_veto);

    /* Cold (-2 C => ~1907 mV): charge locked out, heater ON; +4 C rising stays ON; +6 C turns OFF */
    eps_logic_step_1s(&e, 7400U, 1907U, true, true, false, faults);
    assert(!e.charge_allowed && e.heater_on && !e.pay_veto);
    eps_logic_step_1s(&e, 7400U, 1647U, true, true, true, faults);
    assert(e.charge_allowed && e.heater_on);
    eps_logic_step_1s(&e, 7400U, 1562U, true, true, false, faults);
    assert(!e.heater_on);

    /* OBC WDT kick toggles keep obc_resets == 0; 2 s stall increments obc_resets & pulses ONCE */
    uint32_t rst0 = e.obc_resets;
    eps_logic_step_1s(&e, 7400U, 1399U, true, true, false, faults);
    assert(!e.obc_reset_pulse);
    eps_logic_step_1s(&e, 7400U, 1399U, true, true, false, faults);
    assert(e.obc_resets == rst0 + 1U && e.obc_reset_pulse);
    /* Subsequent healthy kick MUST NOT emit obc_reset_pulse! */
    eps_logic_step_1s(&e, 7400U, 1399U, true, true, true, faults);
    assert(!e.obc_reset_pulse);

    /* LCL single fault -> cooldown deferred during low VBAT -> recovers once VBAT >= 6.8V -> 2nd fault latches! */
    faults[RAIL_5V_PAY] = true;
    eps_logic_step_1s(&e, 7400U, 1399U, true, true, true, faults);
    assert(!e.lcl[RAIL_5V_PAY].enabled && !e.lcl[RAIL_5V_PAY].latched && e.pay_veto);
    faults[RAIL_5V_PAY] = false;
    for (int i = 0; i < 10; ++i) {
        eps_logic_step_1s(&e, 6600U, 1399U, true, true, (i % 2) == 0, faults);
    }
    assert(!e.lcl[RAIL_5V_PAY].enabled && e.lcl[RAIL_5V_PAY].retry_cooldown_s == 1U);
    eps_logic_step_1s(&e, 7300U, 1399U, true, true, true, faults);
    assert(e.lcl[RAIL_5V_PAY].enabled && !e.pay_veto);

    faults[RAIL_5V_PAY] = true;
    eps_logic_step_1s(&e, 7300U, 1399U, true, true, false, faults);
    assert(e.lcl[RAIL_5V_PAY].latched && !e.lcl[RAIL_5V_PAY].enabled && e.pay_veto);

    puts("test_eps_supervisor: PASS");
    return 0;
}
