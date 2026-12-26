#ifndef MODE_FDIR_H
#define MODE_FDIR_H

#include "cubesat_types.h"
#include "fram_store.h"

typedef enum {
    SAFE_NONE = 0,
    SAFE_LOW_VBAT = 1,
    SAFE_BAT_TEMP = 2,
    SAFE_LCL_TRIP_REPEAT = 3,
    SAFE_BUS_STUCK = 4,
    SAFE_WDT_EXCESSIVE = 5,
    SAFE_GROUND_CMD = 6
} safe_reason_t;

typedef struct {
    uint16_t vbat_mv;
    int16_t  tbat_dc;            /* deci-degrees C */
    bool     rbf_removed;        /* true when RBF_SENSE_N == LOW */
    bool     deploy_sw_closed;   /* true when all 3 deploy switches closed */
    bool     detumble_done;
    bool     lcl_fault_pay;
    bool     i2c_stuck_escalated;
    bool     ground_safe_cmd;
    bool     ground_exit_safe;
    bool     image_cmd;
    bool     pass_active;
} fdir_inputs_t;

typedef struct {
    fram_state_t state;
    fram_diag_t  fram_diag;
    uint8_t      pay_lcl_trips;
    uint32_t     safe_entries;
    uint32_t     low_vbat_hold_s;
    uint32_t     recover_hold_s;
    bool         rf_allowed;
    bool         deploy_allowed;
    bool         rails_cmd[RAIL_COUNT];
    bool         burn_ant_cmd;
    bool         burn_sol_cmd;
} mode_fdir_t;

cs_status_t mode_fdir_init(mode_fdir_t *mf, bool caused_by_wdt);
void        mode_fdir_step_1s(mode_fdir_t *mf, const fdir_inputs_t *in);
cs_status_t mode_fdir_persist(mode_fdir_t *mf);

#endif /* MODE_FDIR_H */
