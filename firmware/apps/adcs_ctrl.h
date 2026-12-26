#ifndef ADCS_CTRL_H
#define ADCS_CTRL_H

#include "cubesat_types.h"

typedef struct {
    float    b_prev_ut[3];
    bool     has_prev_b;
    float    rw_momentum_nms[3];
    float    mtq_cmd_am2[3];
    bool     mtq_blanking_active;
    float    detumble_hold_s;
    bool     detumbled;
} adcs_ctrl_t;

void adcs_init(adcs_ctrl_t *a);

/* B-dot detumble with explicit MTQ-off blanking window (>= 10 ms) before mag sampling. */
void adcs_bdot_step(adcs_ctrl_t *a, const float b_ut[3], float dt_s, uint32_t blanking_ms,
                    const float omega_rad_s[3]);

/* Nadir PD pointing + RW momentum dump via MTQ cross-product. */
void adcs_nadir_pd_step(adcs_ctrl_t *a, float err_rad, float rate_rad_s, const float b_ut[3],
                        float *rw_torque_nm);

#endif /* ADCS_CTRL_H */
