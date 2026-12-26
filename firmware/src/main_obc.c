#include "cubesat_types.h"
#include "hw_pinmap_autogen.h"
#include "hal.h"
#include "sched.h"
#include "mode_fdir.h"
#include "csp_lite.h"
#include "adcs_ctrl.h"
#include "comms_mgr.h"
#include "wildfire_mgr.h"

/* Primary OBC Flight Software Entry Point (STM32L496RGT6, Cortex-M4F, zero heap).
 * NOTE: hal_stm32.c provides the bounded-loop bring-up HAL backend; swap in
 * board-specific STM32L496 LL/HAL peripheral drivers during Flatsat integration.
 */
static sched_t          g_sched;
static mode_fdir_t      g_fdir;
static adcs_ctrl_t      g_adcs;
static comms_mgr_t      g_comms;
static wildfire_mgr_t   g_wf;
static csp_cfp_rx_ctx_t g_cfp_rx;

static void task_wdt_and_bus(uint32_t now_ms, void *ctx) {
    (void)ctx;
    hal_can_frame_t fr;
    for (uint32_t n = 0U; n < 8U; ++n) {
        if (hal_can_recv(0U, &fr) != CS_OK) { break; }
        bool complete = false;
        csp_packet_t pkt;
        if (csp_cfp_recv_ctx(&g_cfp_rx, &fr, now_ms, &complete, &pkt) == CS_OK && complete) {
            if (pkt.dport == PUS_SVC_PING && pkt.len <= (CSP_MAX_PAYLOAD - 2U)) {
                csp_packet_t reply;
                if (csp_build_pus(&reply, CSP_ADDR_OBC, pkt.src, PUS_SVC_ACK, 1U, pkt.data, pkt.len) == CS_OK) {
                    (void)csp_cfp_send(0U, &reply);
                }
            }
        }
    }
    /* NOTE: hal_wdt_kick_eps() is intentionally NOT called here —
     * only sched_tick() kicks watchdogs once EVERY critical task checks in! */
}

static void task_fdir_1hz(uint32_t now_ms, void *ctx) {
    (void)now_ms;
    (void)ctx;
    /* Fail-safe launch inhibit defaults: active-LOW (LOW = flight-ready, HIGH = inhibited). */
    bool rbf_removed = !hal_gpio_read(OBC_PIN_GPIO_IN_RBF);
    bool deploy_closed = false;

    fdir_inputs_t in = {
        .vbat_mv = hal_adc_read_mv(0U),
        .tbat_dc = 150,
        .rbf_removed = rbf_removed,
        .deploy_sw_closed = deploy_closed,
        .detumble_done = g_adcs.detumbled,
        .lcl_fault_pay = false,
        .i2c_stuck_escalated = false,
        .ground_safe_cmd = false,
        .ground_exit_safe = false,
        .image_cmd = false,
        .pass_active = false,
    };
    mode_fdir_step_1s(&g_fdir, &in);
    wildfire_set_power(&g_wf, g_fdir.rails_cmd[RAIL_5V_PAY]);
    (void)comms_step_1s(&g_comms, rbf_removed, g_fdir.rf_allowed, false, g_fdir.state.met_sec, in.vbat_mv);
}

int main(void) {
    sched_init(&g_sched);
    adcs_init(&g_adcs);
    comms_init(&g_comms);
    wildfire_init(&g_wf);
    csp_cfp_rx_init(&g_cfp_rx);
    (void)mode_fdir_init(&g_fdir, false);
    (void)sched_register(&g_sched, "wdt_bus", task_wdt_and_bus, NULL, 100U, true);
    (void)sched_register(&g_sched, "fdir_1hz", task_fdir_1hz, NULL, 1000U, true);

    for (;;) {
        uint32_t now = hal_time_ms();
        sched_tick(&g_sched, now);
        hal_time_advance_ms(10U);
    }
}
