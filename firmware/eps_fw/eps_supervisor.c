#include "eps_logic.h"
#include "hw_pinmap_autogen.h"
#include "hal.h"
#include "csp_lite.h"
#include <string.h>

/* EPS Supervisor MCU Entry Point (STM32G0B1CBT6, Cortex-M0+, zero heap).
 * NOTE: Hardware register layer in hal_stm32.c is a bring-up HAL backend;
 * replace with board-specific STM32G0B1 HAL/LL init on physical Flatsat bring-up.
 */
static eps_ctx_t       g_eps;
static csp_cfp_rx_ctx_t g_cfp_rx;

static void eps_poll_csp(eps_ctx_t *e, uint32_t now_ms) {
    hal_can_frame_t fr;
    /* Drain up to 8 queued CAN frames per tick to avoid RX FIFO overrun */
    for (uint32_t n = 0U; n < 8U; ++n) {
        if (hal_can_recv(0U, &fr) != CS_OK) { break; }
        bool complete = false;
        csp_packet_t pkt;
        if (csp_cfp_recv_ctx(&g_cfp_rx, &fr, now_ms, &complete, &pkt) != CS_OK || !complete) {
            continue;
        }
        if (pkt.dst != CSP_ADDR_EPS) { continue; }
        if (pkt.dport == PUS_SVC_HK || pkt.dport == PUS_SVC_PING) {
            uint8_t hk[9];
            hk[0] = (uint8_t)(e->vbat_mv >> 8U);
            hk[1] = (uint8_t)(e->vbat_mv & 0xFFU);
            hk[2] = (uint8_t)((uint16_t)e->tbat_dc >> 8U);
            hk[3] = (uint8_t)((uint16_t)e->tbat_dc & 0xFFU);
            hk[4] = (uint8_t)(e->charge_allowed ? 1U : 0U);
            hk[5] = (uint8_t)(e->heater_on ? 1U : 0U);
            hk[6] = (uint8_t)(e->pay_veto ? 1U : 0U);
            hk[7] = (uint8_t)(e->burn_arm_allowed ? 1U : 0U);
            hk[8] = (uint8_t)(e->obc_resets & 0xFFU);
            csp_packet_t rep;
            if (csp_build_pus(&rep, CSP_ADDR_EPS, pkt.src, pkt.dport, 1U, hk, sizeof(hk)) == CS_OK) {
                (void)csp_cfp_send(0U, &rep);
            }
        }
    }
}

int main(void) {
    eps_logic_init(&g_eps);
    csp_cfp_rx_init(&g_cfp_rx);

    /* Fail-safe default inputs until board bring-up populates STM32G0B1 ADC/GPIO HAL */
    bool faults[RAIL_COUNT];
    memset(faults, 0, sizeof(faults));

    for (;;) {
        uint32_t now_ms = hal_time_ms();
        eps_poll_csp(&g_eps, now_ms);
        bool rbf_rem = !hal_gpio_read(32U);       /* EPS U15.32 RBF_SENSE_N (active-LOW = removed) */
        bool sw_ok = !hal_gpio_read(33U) && !hal_gpio_read(34U) && !hal_gpio_read(37U); /* active-LOW */
        bool wdt_lvl = hal_gpio_read(48U);        /* EPS U15.48 OBC_WDT_KICK */
        eps_logic_step_1s(&g_eps, hal_adc_read_mv(0U), hal_adc_read_mv(1U),
                          rbf_rem, sw_ok, wdt_lvl, faults);

        /* Drive physical actuator / veto / arming outputs */
        (void)hal_gpio_write(42U, g_eps.pay_veto);       /* PAY_EN_VETO (HIGH = vetoed OFF) */
        (void)hal_gpio_write(21U, g_eps.heater_on);      /* BAT_HEATER_EN */
        (void)hal_gpio_write(43U, g_eps.burn_arm_allowed); /* BURN_ANT_ARM */
        (void)hal_gpio_write(44U, g_eps.burn_arm_allowed); /* BURN_SOL_ARM */
        if (g_eps.obc_reset_pulse) {
            (void)hal_gpio_write(40U, true);             /* OBC_RST_DRV open-drain pulse on timeout ONLY */
            (void)hal_gpio_write(40U, false);
        }
        hal_wdt_kick_local();
        hal_time_advance_ms(1000U);
    }
}
