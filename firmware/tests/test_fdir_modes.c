#include "mode_fdir.h"
#include "hal.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    mode_fdir_t mf;
    assert(mode_fdir_init(&mf, false) == CS_ERR_CRC); /* Blank FRAM initialized safely */

    fdir_inputs_t in = {
        .vbat_mv = 7400U, .tbat_dc = 150, .rbf_removed = false, .deploy_sw_closed = false,
    };

    /* Verify stowed hardware interlock blocks timers and stays STOWED_OFF */
    for (int s = 0; s < 30; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.state.mode == MODE_STOWED_OFF && mf.state.deploy_timer_sec == 0U && !mf.rf_allowed);

    /* Flight-ready release: advance 900 s, reboot, verify FRAM resumes at 900 s! */
    in.rbf_removed = true;
    in.deploy_sw_closed = true;
    for (int s = 0; s < 900; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.state.deploy_timer_sec == 900U && !mf.deploy_allowed && !mf.rf_allowed);
    assert(mode_fdir_persist(&mf) == CS_OK);
    assert(mode_fdir_init(&mf, false) == CS_OK);
    assert(mf.state.deploy_timer_sec == 900U && mf.state.boot_count >= 3U);

    /* Reach 1800 s deploy unlock -> burn-wire commands fire */
    bool ant_seen = false, sol_seen = false;
    for (int s = 0; s < 910; ++s) {
        mode_fdir_step_1s(&mf, &in);
        if (mf.burn_ant_cmd) { ant_seen = true; }
        if (mf.burn_sol_cmd) { sol_seen = true; }
    }
    assert(ant_seen && sol_seen && mf.deploy_allowed);
    assert(mf.state.mode == MODE_DETUMBLE && !mf.rf_allowed);

    /* Reach 2700 s RF unlock + finish detumble */
    in.detumble_done = true;
    for (int s = 0; s < 910; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.rf_allowed && mf.state.mode == MODE_NOMINAL_IDLE);

    /* 1. Brownout SAFE trigger (< 6.80 V for 10 s!) & auto-recovery (>= 7.20 V) */
    in.vbat_mv = 6700U;
    for (int s = 0; s < 5; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.state.mode == MODE_NOMINAL_IDLE); /* Must NOT trip before 10 s */
    for (int s = 0; s < 6; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.state.mode == MODE_SAFE && mf.state.safe_reason == SAFE_LOW_VBAT);
    in.vbat_mv = 7300U;
    for (int s = 0; s < 6; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.state.mode == MODE_NOMINAL_IDLE);

    /* 2. Overtemp (+46 C) and under-temp (-11 C) SAFE triggers */
    in.tbat_dc = 460;
    mode_fdir_step_1s(&mf, &in);
    assert(mf.state.mode == MODE_SAFE && mf.state.safe_reason == SAFE_BAT_TEMP);
    in.tbat_dc = 200;
    for (int s = 0; s < 6; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.state.mode == MODE_NOMINAL_IDLE);

    in.tbat_dc = -110;
    mode_fdir_step_1s(&mf, &in);
    assert(mf.state.mode == MODE_SAFE && mf.state.safe_reason == SAFE_BAT_TEMP);
    in.tbat_dc = 200;
    for (int s = 0; s < 6; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.state.mode == MODE_NOMINAL_IDLE);

    /* 3. Repeated LCL trip locks out payload & requires ground command to exit SAFE! */
    in.lcl_fault_pay = true;
    mode_fdir_step_1s(&mf, &in);
    mode_fdir_step_1s(&mf, &in);
    assert(mf.state.mode == MODE_SAFE && mf.state.safe_reason == SAFE_LCL_TRIP_REPEAT && mf.state.pay_locked_out);
    in.lcl_fault_pay = false;
    for (int s = 0; s < 10; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.state.mode == MODE_SAFE); /* MUST stay latched without ground_exit_safe! */
    in.ground_exit_safe = true;
    for (int s = 0; s < 6; ++s) { mode_fdir_step_1s(&mf, &in); }
    assert(mf.state.mode == MODE_NOMINAL_IDLE);
    in.ground_exit_safe = false;

    /* 4. Excessive WDT resets (>= 3) triggers SAFE */
    assert(mode_fdir_init(&mf, true) == CS_OK);
    assert(mode_fdir_init(&mf, true) == CS_OK);
    assert(mode_fdir_init(&mf, true) == CS_OK);
    assert(mf.state.mode == MODE_SAFE && mf.state.safe_reason == SAFE_WDT_EXCESSIVE);

    puts("test_fdir_modes: PASS");
    return 0;
}
