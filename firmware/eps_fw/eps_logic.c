#include "eps_logic.h"
#include <string.h>

/* Piecewise-linear lookup for 3V3_REF -> 27.4k_1% -> NTC_BAT -> 10k NTC (B=3950) -> GND.
 * Table ordered by descending voltage (coldest to warmest). */
typedef struct {
    uint16_t mv;
    int16_t  dc;
} ntc_pt_t;

static const ntc_pt_t k_ntc_lut[] = {
    {2619U, -200},
    {2244U, -100},
    {1818U,    0},
    {1732U,   20},
    {1647U,   40},
    {1562U,   60},
    {1399U,  100},
    {1103U,  180},
    { 882U,  250},
    { 535U,  400},
    { 452U,  450},
};

/* Pure-C unsigned integer division (avoids __aeabi_idiv on Cortex-M0+ with -nostdlib). */
static uint32_t udiv_u32(uint32_t num, uint32_t den) {
    if (den == 0U) { return 0U; }
    uint32_t q = 0U;
    uint32_t r = 0U;
    for (int i = 31; i >= 0; --i) {
        r = (r << 1U) | ((num >> (uint32_t)i) & 1U);
        if (r >= den) {
            r -= den;
            q |= (1U << (uint32_t)i);
        }
    }
    return q;
}

int16_t eps_ntc_mv_to_dc(uint16_t mv) {
    const size_t n = sizeof(k_ntc_lut) / sizeof(k_ntc_lut[0]);
    if (mv >= k_ntc_lut[0].mv) { return k_ntc_lut[0].dc; }
    if (mv <= k_ntc_lut[n - 1U].mv) { return k_ntc_lut[n - 1U].dc; }
    for (size_t i = 0U; i < n - 1U; ++i) {
        if (mv <= k_ntc_lut[i].mv && mv >= k_ntc_lut[i + 1U].mv) {
            uint32_t span_mv = (uint32_t)(k_ntc_lut[i].mv - k_ntc_lut[i + 1U].mv);
            uint32_t span_dc = (uint32_t)(k_ntc_lut[i + 1U].dc - k_ntc_lut[i].dc);
            uint32_t off_mv  = (uint32_t)(k_ntc_lut[i].mv - mv);
            return (int16_t)(k_ntc_lut[i].dc + (int32_t)udiv_u32(off_mv * span_dc, span_mv));
        }
    }
    return 250;
}

void eps_logic_init(eps_ctx_t *e) {
    memset(e, 0, sizeof(*e));
    e->pay_veto = true; /* Fail-safe OFF until OBC+EPS agree & VBAT/LCL healthy */
    e->lcl[RAIL_3V3_OBC].enabled = true;
    (void)fram_store_load(&e->nv, NULL);
    e->burn_timer_s = e->nv.deploy_timer_sec;
}

void eps_logic_step_1s(eps_ctx_t *e, uint16_t vbat_mv, uint16_t ntc_mv,
                       bool rbf_removed, bool deploy_sw_closed,
                       bool wdt_kick_level, const bool fault_pin[RAIL_COUNT]) {
    if (e == NULL || fault_pin == NULL) { return; }

    e->vbat_mv = vbat_mv;
    e->ntc_mv = ntc_mv;
    e->tbat_dc = eps_ntc_mv_to_dc(ntc_mv);
    e->rbf_removed = rbf_removed;
    e->deploy_sw_closed = deploy_sw_closed;
    e->obc_reset_pulse = false;

    /* Cold-charge lockout (< 0.0 C) + heater Schmitt hysteresis (+2.0 C ON / +6.0 C OFF) */
    e->charge_allowed = (e->tbat_dc >= TBAT_CHG_MIN_DC);
    if (e->tbat_dc <= TBAT_HTR_ON_DC) {
        e->heater_on = true;
    } else if (e->tbat_dc >= TBAT_HTR_OFF_DC) {
        e->heater_on = false;
    }

    /* Independent burn-wire arming timer: only counts while flight-ready, persisted in FRAM */
    if (rbf_removed && deploy_sw_closed) {
        if (e->burn_timer_s < DEPLOY_INHIBIT_SEC) {
            e->burn_timer_s++;
            e->nv.deploy_timer_sec = e->burn_timer_s;
            if ((e->burn_timer_s % 60U) == 0U || e->burn_timer_s == DEPLOY_INHIBIT_SEC) {
                (void)fram_store_save(&e->nv);
            }
        }
        e->burn_arm_allowed = (e->burn_timer_s >= DEPLOY_INHIBIT_SEC);
    } else {
        e->burn_arm_allowed = false;
    }

    /* 7-rail LCL state machine: single auto-retry after cooldown, latch on 2nd fault */
    for (uint32_t r = 0U; r < (uint32_t)RAIL_COUNT; ++r) {
        eps_lcl_state_t *l = &e->lcl[r];
        if (fault_pin[r]) {
            l->enabled = false;
            l->fault_count++;
            if (l->fault_count >= 2U) {
                l->latched = true;
                l->retry_cooldown_s = 0U;
            } else {
                l->retry_cooldown_s = 10U;
            }
        } else if (!l->latched && !l->enabled && l->retry_cooldown_s > 0U) {
            l->retry_cooldown_s--;
            if (l->retry_cooldown_s == 0U) {
                if (e->vbat_mv >= VBAT_SAFE_MV) {
                    l->enabled = true;
                } else {
                    /* Defer retry until battery recovers instead of getting permanently stuck OFF */
                    l->retry_cooldown_s = 1U;
                }
            }
        }
    }

    /* Dual-key payload veto: default-HIGH (vetoed OFF) if low VBAT or payload LCL faulted/latched */
    e->pay_veto = !rbf_removed || !deploy_sw_closed ||
                  (e->vbat_mv < VBAT_SAFE_MV) ||
                  e->lcl[RAIL_5V_PAY].latched ||
                  e->lcl[RAIL_VBAT_PAY].latched ||
                  (e->lcl[RAIL_5V_PAY].retry_cooldown_s > 0U) ||
                  (e->lcl[RAIL_VBAT_PAY].retry_cooldown_s > 0U);

    /* Independent 1.6 s OBC WDT supervisor: reset timer on any OBC_WDT_KICK edge */
    if (wdt_kick_level != e->wdt_kick_prev) {
        e->wdt_kick_prev = wdt_kick_level;
        e->obc_wdt_age_ms = 0U;
    } else {
        e->obc_wdt_age_ms += 1000U;
        if (e->obc_wdt_age_ms >= 1600U) {
            e->obc_resets++;
            e->obc_wdt_age_ms = 0U;
            e->obc_reset_pulse = true;
        }
    }
}
