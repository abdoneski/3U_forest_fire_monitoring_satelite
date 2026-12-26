#include "adcs_ctrl.h"
#include <string.h>

#define BDOT_GAIN          0.025f
#define MTQ_MAX_AM2        0.20f
#define DETUMBLE_RAD_S     0.01745f /* 1.0 deg/s */
#define DETUMBLE_RAD_S_SQ  (DETUMBLE_RAD_S * DETUMBLE_RAD_S)
#define DETUMBLE_HOLD_SEC  60.0f    /* ConOps 01: < 1 deg/s for 60 s */
#define MIN_BLANK_MS       10U

static float clampf(float v, float lo, float hi) {
    return (v < lo) ? lo : ((v > hi) ? hi : v);
}

void adcs_init(adcs_ctrl_t *a) {
    memset(a, 0, sizeof(*a));
}

void adcs_bdot_step(adcs_ctrl_t *a, const float b_ut[3], float dt_s, uint32_t blanking_ms,
                    const float omega_rad_s[3]) {
    if (a == NULL || b_ut == NULL || omega_rad_s == NULL || dt_s <= 0.0f) { return; }

    /* Require MTQ-off blanking window >= 10 ms before accepting magnetometer sample. */
    a->mtq_blanking_active = (blanking_ms >= MIN_BLANK_MS);
    if (!a->mtq_blanking_active) {
        a->mtq_cmd_am2[0] = 0.0f;
        a->mtq_cmd_am2[1] = 0.0f;
        a->mtq_cmd_am2[2] = 0.0f;
        return;
    }

    if (!a->has_prev_b) {
        memcpy(a->b_prev_ut, b_ut, sizeof(a->b_prev_ut));
        a->has_prev_b = true;
        return;
    }

    for (int i = 0; i < 3; ++i) {
        float bdot = (b_ut[i] - a->b_prev_ut[i]) / dt_s;
        a->mtq_cmd_am2[i] = clampf(-BDOT_GAIN * bdot, -MTQ_MAX_AM2, MTQ_MAX_AM2);
        a->b_prev_ut[i] = b_ut[i];
    }

    /* Compare squared norm to avoid libm sqrtf dependency under -nostdlib */
    float w2 = omega_rad_s[0] * omega_rad_s[0] +
               omega_rad_s[1] * omega_rad_s[1] +
               omega_rad_s[2] * omega_rad_s[2];
    if (w2 < DETUMBLE_RAD_S_SQ) {
        if (a->detumble_hold_s < DETUMBLE_HOLD_SEC) {
            a->detumble_hold_s += dt_s;
        }
        if (a->detumble_hold_s >= DETUMBLE_HOLD_SEC) {
            a->detumbled = true;
        }
    } else {
        a->detumble_hold_s = 0.0f;
    }
}

void adcs_nadir_pd_step(adcs_ctrl_t *a, float err_rad, float rate_rad_s, const float b_ut[3],
                        float *rw_torque_nm) {
    if (a == NULL || b_ut == NULL || rw_torque_nm == NULL) { return; }
    const float kp = 0.0020f;
    const float kd = 0.0080f;
    *rw_torque_nm = clampf(-kp * err_rad - kd * rate_rad_s, -0.001f, 0.001f);

    float b2 = b_ut[0] * b_ut[0] + b_ut[1] * b_ut[1] + b_ut[2] * b_ut[2];
    if (b2 > 1.0f) {
        const float k_dump = 0.5f;
        a->mtq_cmd_am2[0] = clampf(k_dump * (a->rw_momentum_nms[1] * b_ut[2] - a->rw_momentum_nms[2] * b_ut[1]) / b2, -MTQ_MAX_AM2, MTQ_MAX_AM2);
        a->mtq_cmd_am2[1] = clampf(k_dump * (a->rw_momentum_nms[2] * b_ut[0] - a->rw_momentum_nms[0] * b_ut[2]) / b2, -MTQ_MAX_AM2, MTQ_MAX_AM2);
        a->mtq_cmd_am2[2] = clampf(k_dump * (a->rw_momentum_nms[0] * b_ut[1] - a->rw_momentum_nms[1] * b_ut[0]) / b2, -MTQ_MAX_AM2, MTQ_MAX_AM2);
    }
}
