#ifndef EPS_LOGIC_H
#define EPS_LOGIC_H

#include "cubesat_types.h"
#include "fram_store.h"

/* Standalone EPS supervisor control logic (shared by STM32G0B1 ELF and host unit tests). */
typedef struct {
    bool     enabled;
    bool     latched;
    uint8_t  fault_count;
    uint32_t retry_cooldown_s;
} eps_lcl_state_t;

typedef struct {
    uint16_t        vbat_mv;
    uint16_t        ntc_mv;
    int16_t         tbat_dc;
    bool            rbf_removed;
    bool            deploy_sw_closed;
    bool            charge_allowed;
    bool            heater_on;
    bool            pay_veto;
    bool            burn_arm_allowed;
    bool            wdt_kick_prev;
    bool            obc_reset_pulse;
    uint32_t        obc_wdt_age_ms;
    uint32_t        obc_resets;
    uint32_t        burn_timer_s;
    eps_lcl_state_t lcl[RAIL_COUNT];
    fram_state_t    nv;
} eps_ctx_t;

/* Convert 3V3_REF + 27.4k / 10k B=3950 NTC divider voltage (mV) to deci-degrees C. */
int16_t eps_ntc_mv_to_dc(uint16_t mv);

void eps_logic_init(eps_ctx_t *e);
void eps_logic_step_1s(eps_ctx_t *e, uint16_t vbat_mv, uint16_t ntc_mv,
                       bool rbf_removed, bool deploy_sw_closed,
                       bool wdt_kick_level, const bool fault_pin[RAIL_COUNT]);

#endif /* EPS_LOGIC_H */
