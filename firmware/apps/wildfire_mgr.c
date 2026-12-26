#include "wildfire_mgr.h"
#include "hw_pinmap_autogen.h"
#include <string.h>

/* Integer contextual wildfire thresholds (no floating point needed on payload MCU) */
#define WF_MWIR_ABS_K        330U
#define WF_DELTA_MW_LW_K     25U
#define WF_CONTEXT_DELTA_K   15U
#define WF_GLINT_MIN_ANG_DEG 15U
#define WF_GLINT_VIS_PM      350U

void wildfire_init(wildfire_mgr_t *w) {
    memset(w, 0, sizeof(*w));
}

void wildfire_set_power(wildfire_mgr_t *w, bool enable) {
    if (w == NULL) { return; }
    w->pay_powered = enable;
    (void)hal_gpio_write(OBC_PIN_GPIO_OUT_PAY_EN, enable);
}

bool wildfire_process_pixel(wildfire_mgr_t *w, const tir_pixel_t *px,
                            uint32_t met_sec, comms_mgr_t *comms) {
    if (w == NULL || px == NULL || !w->pay_powered) { return false; }
    w->frames_analyzed++;

    /* Reject solar specular sun-glint over water/bright clouds */
    if (px->sun_glint_ang < WF_GLINT_MIN_ANG_DEG && px->vis_refl_pm >= WF_GLINT_VIS_PM) {
        w->glint_rejected++;
        return false;
    }

    int32_t d_mw_lw = (int32_t)px->t_mwir_k - (int32_t)px->t_lwir_k;
    int32_t d_ctx   = (int32_t)px->t_mwir_k - (int32_t)px->bg_mwir_k;

    if (px->t_mwir_k > WF_MWIR_ABS_K && d_mw_lw > (int32_t)WF_DELTA_MW_LW_K && d_ctx > (int32_t)WF_CONTEXT_DELTA_K) {
        w->hotspots_detected++;
        if (comms != NULL) {
            uint8_t alert[12] = {
                (uint8_t)(met_sec >> 24U), (uint8_t)(met_sec >> 16U),
                (uint8_t)(met_sec >> 8U),  (uint8_t)(met_sec & 0xFFU),
                (uint8_t)((uint16_t)px->lat_cdeg >> 8U), (uint8_t)((uint16_t)px->lat_cdeg & 0xFFU),
                (uint8_t)((uint16_t)px->lon_cdeg >> 8U), (uint8_t)((uint16_t)px->lon_cdeg & 0xFFU),
                (uint8_t)(px->t_mwir_k >> 8U), (uint8_t)(px->t_mwir_k & 0xFFU),
                (uint8_t)(px->t_lwir_k >> 8U), (uint8_t)(px->t_lwir_k & 0xFFU),
            };
            csp_packet_t pkt;
            if (csp_build_pus(&pkt, CSP_ADDR_PAYLOAD, CSP_ADDR_GND_TNC, PUS_SVC_EVENT, 1U, alert, sizeof(alert)) == CS_OK) {
                pkt.priority = 0U; /* Highest CSP priority */
                (void)comms_queue_uhf_alert(comms, &pkt);
            }
            /* Stage compressed ROI tile for next S-band ground-station pass */
            uint8_t roi_tile[64];
            memset(roi_tile, 0xA5, sizeof(roi_tile));
            memcpy(roi_tile, alert, sizeof(alert));
            (void)comms_queue_sband_tile(comms, roi_tile, sizeof(roi_tile));
        }
        return true;
    }

    return false;
}
