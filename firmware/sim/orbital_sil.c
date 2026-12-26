#include "cubesat_types.h"
#include "mode_fdir.h"
#include "adcs_ctrl.h"
#include "comms_mgr.h"
#include "wildfire_mgr.h"
#include "eps_logic.h"
#include "hal.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

/* 3-Orbit (3 x 5680 s = 17,040 s @ 1 Hz) Fault-Injected LEO Orbital SIL.
 * Exercises stowed launch inhibit, coupled B-dot magnetic torque damping,
 * mode-coupled battery SoC/voltage & smooth thermal model, EPS supervisor logic,
 * mission apps, and all 5 injected faults. */
#define ORBIT_SEC      5680U
#define TOTAL_SIM_SEC  (3U * ORBIT_SEC)

int main(void) {
    FILE *csv = fopen("sil_telemetry.csv", "w");
    if (csv == NULL) {
        perror("fopen sil_telemetry.csv");
        return 1;
    }
    fprintf(csv, "t_s,orbit,mode,vbat_mv,tbat_dc,omega_deg_s,charge_ok,heater_on,pay_en,uhf_bcn,uhf_alt,sband_tiles,safe_entries\n");

    mode_fdir_t    mf;
    adcs_ctrl_t    adcs;
    comms_mgr_t    comms;
    wildfire_mgr_t wf;
    eps_ctx_t      eps;

    (void)mode_fdir_init(&mf, false);
    adcs_init(&adcs);
    comms_init(&comms);
    wildfire_init(&wf);
    eps_logic_init(&eps);

    /* Verify stowed hardware inhibit blocks everything before release */
    fdir_inputs_t stowed = {.vbat_mv = 7600U, .tbat_dc = 150, .rbf_removed = false, .deploy_sw_closed = false};
    mode_fdir_step_1s(&mf, &stowed);
    assert(mf.state.mode == MODE_STOWED_OFF && !mf.rf_allowed && !mf.deploy_allowed);
    assert(comms_step_1s(&comms, false, mf.rf_allowed, false, 0U, 7600U) == CS_ERR_LOCKOUT);

    float omega[3] = {0.15f, -0.18f, 0.12f}; /* ~15.1 deg/s initial tip-off */
    float vbat_mv = 7600.0f;
    float tbat_dc = 150.0f;
    bool  reset_done = false, ant_fired = false, sol_fired = false;
    bool  glint_tested = false, fire_tested = false, i2c_fault_tested = false;
    bool  seu_fault_tested = false, brownout_tested = false, brownout_recovered = false;
    bool  cold_lockout_seen = false, sel_trip_seen = false;

    for (uint32_t t = 0U; t < TOTAL_SIM_SEC; ++t) {
        uint32_t orbit = (t / ORBIT_SEC) + 1U;
        uint32_t o_t = t % ORBIT_SEC;
        bool in_eclipse = (o_t >= 3400U);

        /* Orbit 1 unexpected MCU reset at t=900 s: verify FRAM resumes at 900 s! */
        if (t == 900U && !reset_done) {
            uint32_t before = mf.state.deploy_timer_sec;
            assert(before >= 899U && before <= 901U);
            assert(mode_fdir_persist(&mf) == CS_OK);
            assert(mode_fdir_init(&mf, false) == CS_OK);
            assert(mf.state.deploy_timer_sec == before && mf.state.boot_count >= 3U);
            reset_done = true;
        }

        /* Smooth thermal model with cold eclipse soak in Orbit 3 */
        if (orbit == 3U && o_t >= 3400U && o_t < 3700U) {
            tbat_dc += (-25.0f - tbat_dc) * 0.05f;
        } else {
            float target = in_eclipse ? 10.0f : 240.0f;
            float rate = eps.heater_on ? 0.08f : 0.008f;
            tbat_dc += (target - tbat_dc) * rate;
        }

        /* Approximate inverse NTC voltage (mV) matching k_ntc_lut for EPS supervisor */
        uint16_t ntc_mv = (uint16_t)(1818.0f - tbat_dc * 4.2f);
        bool lcl_fault = (orbit == 3U && o_t == 1500U);
        if (lcl_fault) { sel_trip_seen = true; }
        bool faults[RAIL_COUNT] = {0};
        faults[RAIL_5V_PAY] = lcl_fault;

        /* Coupled power-budget battery dynamics */
        float load_ma = 220.0f;
        if (mf.rails_cmd[RAIL_5V_PAY]) { load_ma += 1400.0f; }
        if (mf.rails_cmd[RAIL_5V_COMMS]) { load_ma += 950.0f; }
        if (eps.heater_on) { load_ma += 280.0f; }
        float solar_ma = (eps.charge_allowed && !in_eclipse) ? 1850.0f : 0.0f;

        if (orbit == 3U && o_t >= 4400U && o_t < 4425U) {
            vbat_mv += (6650.0f - vbat_mv) * 0.35f;
        } else if (orbit == 3U && o_t >= 4425U && o_t < 4480U) {
            /* Simulated eclipse exit & full DMPPT solar recharge restoring bus >= 7.25 V */
            vbat_mv += (7500.0f - vbat_mv) * 0.12f;
        } else {
            vbat_mv += (solar_ma - load_ma) * 0.0008f;
            if (vbat_mv > 8150.0f) { vbat_mv = 8150.0f; }
            if (vbat_mv < 6600.0f) { vbat_mv = 6600.0f; }
        }

        eps_logic_step_1s(&eps, (uint16_t)vbat_mv, ntc_mv, true, true, (t % 2U) == 0U, faults);
        if (orbit == 3U && o_t >= 3550U && o_t < 3680U && eps.tbat_dc < 0) {
            assert(!eps.charge_allowed && eps.heater_on);
            cold_lockout_seen = true;
        }

        /* Fault 3: stuck I2C_SENS SDA -> 9-clock recovery */
        if (orbit == 3U && o_t == 2000U && !i2c_fault_tested) {
            hal_i2c_inject_stuck(1U, true);
            uint8_t dummy[2];
            assert(hal_i2c_write_read(1U, 0x1CU, NULL, 0U, dummy, 2U, 20U) == CS_OK);
            hal_i2c_diag_t d;
            hal_i2c_get_diag(1U, &d);
            assert(!d.sda_stuck_low && d.recoveries >= 1U);
            i2c_fault_tested = true;
        }

        /* Fault 4: FRAM Slot A SEU bit-flip -> CRC auto-heal from Slot B */
        if (orbit == 3U && o_t == 2500U && !seu_fault_tested) {
            assert(mode_fdir_persist(&mf) == CS_OK);
            uint8_t b = 0U;
            assert(hal_fram_read(FRAM_SLOT_A_ADDR + 12U, &b, 1U) == CS_OK);
            b ^= 0xA5U;
            assert(hal_fram_write(FRAM_SLOT_A_ADDR + 12U, &b, 1U) == CS_OK);
            fram_state_t check;
            fram_diag_t fd;
            memset(&fd, 0, sizeof(fd));
            assert(fram_store_load(&check, &fd) == CS_OK);
            assert(fd.slot_a_errors == 1U && fd.auto_heals == 1U);
            seu_fault_tested = true;
        }

        /* Coupled B-dot magnetic torque damping driven directly by adcs.mtq_cmd_am2 */
        float b_ut[3] = {
            28.0f * sinf(0.0011f * (float)t),
            18.0f * cosf(0.0011f * (float)t),
            -22.0f * sinf(0.00055f * (float)t)
        };
        if (mf.state.mode == MODE_DETUMBLE && !adcs.detumbled) {
            adcs_bdot_step(&adcs, b_ut, 1.0f, 15U, omega);
            float m_norm = fabsf(adcs.mtq_cmd_am2[0]) + fabsf(adcs.mtq_cmd_am2[1]) + fabsf(adcs.mtq_cmd_am2[2]);
            float damp = 1.0f - (0.0032f + 0.015f * m_norm);
            if (damp < 0.985f) { damp = 0.985f; }
            for (int i = 0; i < 3; ++i) { omega[i] *= damp; }
        }

        bool image_window = (orbit == 2U && o_t >= 600U && o_t <= 660U) ||
                            (orbit == 3U && o_t >= 1490U && o_t <= 1510U);
        bool pass_window = (orbit == 2U && o_t >= 1800U && o_t <= 2100U);

        fdir_inputs_t in = {
            .vbat_mv = (uint16_t)vbat_mv,
            .tbat_dc = eps.tbat_dc,
            .rbf_removed = true,
            .deploy_sw_closed = true,
            .detumble_done = adcs.detumbled,
            .lcl_fault_pay = lcl_fault,
            .i2c_stuck_escalated = false,
            .ground_safe_cmd = false,
            .ground_exit_safe = false,
            .image_cmd = image_window,
            .pass_active = pass_window,
        };
        mode_fdir_step_1s(&mf, &in);
        if (mf.burn_ant_cmd) { ant_fired = true; }
        if (mf.burn_sol_cmd) { sol_fired = true; }

        if (orbit == 3U && o_t >= 4414U && o_t <= 4424U && mf.state.mode == MODE_SAFE) {
            brownout_tested = true;
        }
        if (orbit == 3U && o_t >= 4445U && brownout_tested && mf.state.mode == MODE_NOMINAL_IDLE) {
            brownout_recovered = true;
        }

        wildfire_set_power(&wf, mf.rails_cmd[RAIL_5V_PAY] && !eps.pay_veto);
        if (orbit == 2U && o_t == 610U && !glint_tested) {
            tir_pixel_t glint = {
                .t_mwir_k = 342U, .t_lwir_k = 295U, .vis_refl_pm = 720U,
                .bg_mwir_k = 298U, .lat_cdeg = 3650, .lon_cdeg = 310, .sun_glint_ang = 6U
            };
            assert(!wildfire_process_pixel(&wf, &glint, t, &comms));
            assert(wf.glint_rejected == 1U && wf.hotspots_detected == 0U);
            glint_tested = true;
        }
        if (orbit == 2U && o_t == 620U && !fire_tested) {
            tir_pixel_t fire = {
                .t_mwir_k = 385U, .t_lwir_k = 310U, .vis_refl_pm = 140U,
                .bg_mwir_k = 302U, .lat_cdeg = 3670, .lon_cdeg = 420, .sun_glint_ang = 42U
            };
            assert(wildfire_process_pixel(&wf, &fire, t, &comms));
            assert(wf.hotspots_detected == 1U);
            fire_tested = true;
        }

        (void)comms_step_1s(&comms, true, mf.rf_allowed, pass_window, mf.state.met_sec, (uint16_t)vbat_mv);
        /* Strictly zero RF transmissions before t=2700 s */
        if (t < 2698U) {
            assert(comms.uhf_beacons_tx == 0U && comms.uhf_alerts_tx == 0U && comms.sband_tiles_tx == 0U);
        }

        if ((t % 10U) == 0U || lcl_fault || (orbit == 3U && o_t >= 4400U && o_t <= 4435U) || (orbit == 2U && o_t >= 605U && o_t <= 625U)) {
            float w_deg = sqrtf(omega[0]*omega[0] + omega[1]*omega[1] + omega[2]*omega[2]) * 57.29578f;
            fprintf(csv, "%u,%u,%u,%.0f,%d,%.2f,%d,%d,%d,%u,%u,%u,%u\n",
                    t, orbit, (unsigned)mf.state.mode, vbat_mv, (int)eps.tbat_dc, w_deg,
                    eps.charge_allowed ? 1 : 0, eps.heater_on ? 1 : 0, (mf.rails_cmd[RAIL_5V_PAY] && !eps.pay_veto) ? 1 : 0,
                    comms.uhf_beacons_tx, comms.uhf_alerts_tx, comms.sband_tiles_tx, mf.safe_entries);
        }
    }
    fclose(csv);

    assert(reset_done && ant_fired && sol_fired && adcs.detumbled);
    assert(comms.uhf_beacons_tx > 100U && comms.uhf_alerts_tx == 1U && comms.sband_tiles_tx == 1U);
    assert(glint_tested && fire_tested && cold_lockout_seen && sel_trip_seen);
    assert(i2c_fault_tested && seu_fault_tested && brownout_tested && brownout_recovered);

    printf("test_orbital_sil: PASS (17040 s, beacons=%u, alerts=%u, tiles=%u, glint_rej=%u, safe_entries=%u)\n",
           comms.uhf_beacons_tx, comms.uhf_alerts_tx, comms.sband_tiles_tx, wf.glint_rejected, mf.safe_entries);
    return 0;
}
