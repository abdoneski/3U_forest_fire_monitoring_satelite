#include "mode_fdir.h"
#include <string.h>

#define BAT_OVERTEMP_DC     450   /* +45.0 C safe cutoff */
#define BAT_UNDERTEMP_DC   (-100) /* -10.0 C safe cutoff (01_conops_and_modes.md) */
#define LOW_VBAT_PERSIST_S  10U   /* > 10 s brownout persist (01_conops_and_modes.md) */
#define RECOVER_PERSIST_S   5U
#define WDT_RESET_MAX       3U

static void apply_rail_policy(mode_fdir_t *mf) {
    memset(mf->rails_cmd, 0, sizeof(mf->rails_cmd));
    mf->rails_cmd[RAIL_3V3_OBC] = true;

    switch ((spacecraft_mode_t)mf->state.mode) {
        case MODE_STOWED_OFF:
        case MODE_POST_DEPLOY_WAIT:
            break;
        case MODE_DETUMBLE:
            mf->rails_cmd[RAIL_3V3_ADCS] = true;
            mf->rails_cmd[RAIL_5V_ADCS] = true;
            mf->rails_cmd[RAIL_3V3_COMMS] = mf->rf_allowed;
            break;
        case MODE_NOMINAL_IDLE:
            mf->rails_cmd[RAIL_3V3_ADCS] = true;
            mf->rails_cmd[RAIL_5V_ADCS] = true;
            mf->rails_cmd[RAIL_3V3_COMMS] = mf->rf_allowed;
            break;
        case MODE_WILDFIRE_IMAGING:
            mf->rails_cmd[RAIL_3V3_ADCS] = true;
            mf->rails_cmd[RAIL_5V_ADCS] = true;
            mf->rails_cmd[RAIL_3V3_COMMS] = mf->rf_allowed;
            if (!mf->state.pay_locked_out) {
                mf->rails_cmd[RAIL_5V_PAY] = true;
                mf->rails_cmd[RAIL_VBAT_PAY] = true;
            }
            break;
        case MODE_S_BAND_DOWNLINK:
            mf->rails_cmd[RAIL_3V3_ADCS] = true;
            mf->rails_cmd[RAIL_5V_ADCS] = true;
            mf->rails_cmd[RAIL_3V3_COMMS] = mf->rf_allowed;
            mf->rails_cmd[RAIL_5V_COMMS] = mf->rf_allowed;
            break;
        case MODE_SAFE:
        default:
            mf->rails_cmd[RAIL_3V3_COMMS] = mf->rf_allowed;
            break;
    }
}

static void enter_safe(mode_fdir_t *mf, safe_reason_t reason) {
    if (mf->state.mode != (uint16_t)MODE_SAFE) {
        mf->safe_entries++;
    }
    mf->state.mode = (uint16_t)MODE_SAFE;
    mf->state.safe_reason = (uint8_t)reason;
    mf->burn_ant_cmd = false;
    mf->burn_sol_cmd = false;
    mf->recover_hold_s = 0U;
    (void)fram_store_save(&mf->state);
}

static bool safe_requires_ground_cmd(uint8_t reason) {
    return (reason == (uint8_t)SAFE_LCL_TRIP_REPEAT) ||
           (reason == (uint8_t)SAFE_WDT_EXCESSIVE) ||
           (reason == (uint8_t)SAFE_GROUND_CMD);
}

cs_status_t mode_fdir_init(mode_fdir_t *mf, bool caused_by_wdt) {
    if (mf == NULL) { return CS_ERR_INVALID; }
    memset(mf, 0, sizeof(*mf));
    cs_status_t st = fram_store_load(&mf->state, &mf->fram_diag);
    mf->pay_lcl_trips = mf->state.pay_lcl_trips;
    mf->state.boot_count++;
    if (caused_by_wdt) {
        if (mf->state.wdt_reset_count < 255U) {
            mf->state.wdt_reset_count++;
        }
        if (mf->state.wdt_reset_count >= WDT_RESET_MAX) {
            enter_safe(mf, SAFE_WDT_EXCESSIVE);
        }
    }
    if (mf->state.deploy_timer_sec >= DEPLOY_INHIBIT_SEC) {
        mf->deploy_allowed = true;
    }
    if (mf->state.rf_silence_sec >= RF_INHIBIT_SEC) {
        mf->rf_allowed = true;
    }
    (void)fram_store_save(&mf->state);
    apply_rail_policy(mf);
    return st;
}

cs_status_t mode_fdir_persist(mode_fdir_t *mf) {
    if (mf == NULL) { return CS_ERR_INVALID; }
    return fram_store_save(&mf->state);
}

void mode_fdir_step_1s(mode_fdir_t *mf, const fdir_inputs_t *in) {
    if (mf == NULL || in == NULL) { return; }

    mf->state.met_sec++;
    mf->burn_ant_cmd = false;
    mf->burn_sol_cmd = false;

    /* Reset consecutive WDT fault count after one full healthy orbit (5680 s). */
    if ((mf->state.met_sec % 5680U) == 0U && mf->state.mode != (uint16_t)MODE_SAFE) {
        mf->state.wdt_reset_count = 0U;
    }

    /* Stowed hardware interlock check */
    bool flight_ready = in->rbf_removed && in->deploy_sw_closed;
    if (!flight_ready) {
        mf->deploy_allowed = false;
        mf->rf_allowed = false;
        mf->state.mode = (uint16_t)MODE_STOWED_OFF;
        apply_rail_policy(mf);
        return;
    }

    /* Persisted CDS Rev. 14.1 post-deploy & RF silence timers */
    if (mf->state.deploy_timer_sec < DEPLOY_INHIBIT_SEC) {
        mf->state.deploy_timer_sec++;
    }
    if (mf->state.rf_silence_sec < RF_INHIBIT_SEC) {
        mf->state.rf_silence_sec++;
    }
    mf->deploy_allowed = (mf->state.deploy_timer_sec >= DEPLOY_INHIBIT_SEC);
    mf->rf_allowed = (mf->state.rf_silence_sec >= RF_INHIBIT_SEC);

    /* Mandatory SAFE-mode FDIR triggers (01_conops_and_modes.md) */
    if (in->vbat_mv < VBAT_SAFE_MV) {
        mf->low_vbat_hold_s++;
        if (mf->low_vbat_hold_s >= LOW_VBAT_PERSIST_S) {
            enter_safe(mf, SAFE_LOW_VBAT);
        }
    } else {
        mf->low_vbat_hold_s = 0U;
    }

    if (in->tbat_dc >= BAT_OVERTEMP_DC || in->tbat_dc <= BAT_UNDERTEMP_DC) {
        enter_safe(mf, SAFE_BAT_TEMP);
    }
    if (in->lcl_fault_pay) {
        mf->pay_lcl_trips++;
        mf->state.pay_lcl_trips = mf->pay_lcl_trips;
        if (mf->pay_lcl_trips >= 2U) {
            mf->state.pay_locked_out = 1U;
            enter_safe(mf, SAFE_LCL_TRIP_REPEAT);
        } else {
            if (mf->state.mode == (uint16_t)MODE_WILDFIRE_IMAGING) {
                mf->state.mode = (uint16_t)MODE_NOMINAL_IDLE;
            }
            (void)fram_store_save(&mf->state);
        }
    }
    if (in->i2c_stuck_escalated) {
        enter_safe(mf, SAFE_BUS_STUCK);
    }
    if (in->ground_safe_cmd) {
        enter_safe(mf, SAFE_GROUND_CMD);
    }

    switch ((spacecraft_mode_t)mf->state.mode) {
        case MODE_STOWED_OFF:
            mf->state.mode = (uint16_t)MODE_POST_DEPLOY_WAIT;
            break;

        case MODE_POST_DEPLOY_WAIT:
            if (mf->deploy_allowed) {
                if (!mf->state.ant_deployed) {
                    mf->burn_ant_cmd = true;
                    mf->state.ant_deployed = 1U;
                    (void)fram_store_save(&mf->state); /* Persist immediately to avoid re-fire */
                } else if (!mf->state.sol_deployed) {
                    mf->burn_sol_cmd = true;
                    mf->state.sol_deployed = 1U;
                    (void)fram_store_save(&mf->state);
                } else {
                    mf->state.mode = (uint16_t)MODE_DETUMBLE;
                    (void)fram_store_save(&mf->state);
                }
            }
            break;

        case MODE_DETUMBLE:
            if (in->detumble_done) {
                mf->state.mode = (uint16_t)MODE_NOMINAL_IDLE;
                (void)fram_store_save(&mf->state);
            }
            break;

        case MODE_NOMINAL_IDLE:
            if (in->pass_active && mf->rf_allowed) {
                mf->state.mode = (uint16_t)MODE_S_BAND_DOWNLINK;
            } else if (in->image_cmd && !in->lcl_fault_pay && !mf->state.pay_locked_out &&
                       in->vbat_mv >= VBAT_SAFE_MV) {
                mf->state.mode = (uint16_t)MODE_WILDFIRE_IMAGING;
            }
            break;

        case MODE_WILDFIRE_IMAGING:
            if (in->pass_active && mf->rf_allowed) {
                mf->state.mode = (uint16_t)MODE_S_BAND_DOWNLINK;
            } else if (!in->image_cmd || mf->state.pay_locked_out) {
                mf->state.mode = (uint16_t)MODE_NOMINAL_IDLE;
            }
            break;

        case MODE_S_BAND_DOWNLINK:
            if (!in->pass_active) {
                mf->state.mode = (uint16_t)MODE_NOMINAL_IDLE;
            }
            break;

        case MODE_SAFE:
            if (in->vbat_mv >= VBAT_RECOVER_MV &&
                in->tbat_dc < BAT_OVERTEMP_DC && in->tbat_dc > BAT_UNDERTEMP_DC &&
                !in->i2c_stuck_escalated) {
                bool gnd_ok = !safe_requires_ground_cmd(mf->state.safe_reason) || in->ground_exit_safe;
                if (gnd_ok) {
                    mf->recover_hold_s++;
                    if (mf->recover_hold_s >= RECOVER_PERSIST_S) {
                        if (in->ground_exit_safe) {
                            mf->state.wdt_reset_count = 0U;
                        }
                        if (!mf->state.ant_deployed || !mf->state.sol_deployed) {
                            mf->state.mode = (uint16_t)MODE_POST_DEPLOY_WAIT;
                        } else if (!in->detumble_done) {
                            mf->state.mode = (uint16_t)MODE_DETUMBLE;
                        } else {
                            mf->state.mode = (uint16_t)MODE_NOMINAL_IDLE;
                        }
                        mf->state.safe_reason = (uint8_t)SAFE_NONE;
                        mf->recover_hold_s = 0U;
                        (void)fram_store_save(&mf->state);
                    }
                } else {
                    mf->recover_hold_s = 0U;
                }
            } else {
                mf->recover_hold_s = 0U;
            }
            break;

        default:
            enter_safe(mf, SAFE_GROUND_CMD);
            break;
    }

    if ((mf->state.met_sec % 60U) == 0U) {
        (void)fram_store_save(&mf->state);
    }

    apply_rail_policy(mf);
}
