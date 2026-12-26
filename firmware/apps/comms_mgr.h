#ifndef COMMS_MGR_H
#define COMMS_MGR_H

#include "cubesat_types.h"
#include "csp_lite.h"
#include "sched.h"

typedef struct {
    uint32_t       uhf_beacons_tx;
    uint32_t       uhf_alerts_tx;
    uint32_t       sband_tiles_tx;
    uint32_t       tx_blocked_inhibit;
    static_ringq_t uhf_priority_q;
    static_ringq_t sband_tile_q;
} comms_mgr_t;

void        comms_init(comms_mgr_t *c);
cs_status_t comms_queue_uhf_alert(comms_mgr_t *c, const csp_packet_t *pkt);
cs_status_t comms_queue_sband_tile(comms_mgr_t *c, const uint8_t *tile, uint16_t len);
cs_status_t comms_step_1s(comms_mgr_t *c, bool rbf_removed, bool rf_allowed,
                          bool pass_active, uint32_t met_sec, uint16_t vbat_mv);

#endif /* COMMS_MGR_H */
