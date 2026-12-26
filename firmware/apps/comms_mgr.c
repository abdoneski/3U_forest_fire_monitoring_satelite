#include "comms_mgr.h"
#include "hw_pinmap_autogen.h"
#include <string.h>

void comms_init(comms_mgr_t *c) {
    memset(c, 0, sizeof(*c));
    ringq_init(&c->uhf_priority_q);
    ringq_init(&c->sband_tile_q);
}

cs_status_t comms_queue_uhf_alert(comms_mgr_t *c, const csp_packet_t *pkt) {
    if (c == NULL || pkt == NULL) { return CS_ERR_INVALID; }
    uint8_t wire[RING_Q_ITEM_MAX];
    size_t wlen = 0U;
    cs_status_t st = csp_encode(pkt, wire, sizeof(wire), &wlen);
    if (st != CS_OK || wlen > RING_Q_ITEM_MAX) { return CS_ERR_INVALID; }
    return ringq_push(&c->uhf_priority_q, wire, (uint16_t)wlen);
}

cs_status_t comms_queue_sband_tile(comms_mgr_t *c, const uint8_t *tile, uint16_t len) {
    if (c == NULL || tile == NULL || len == 0U || len > RING_Q_ITEM_MAX) {
        return CS_ERR_INVALID;
    }
    return ringq_push(&c->sband_tile_q, tile, len);
}

cs_status_t comms_step_1s(comms_mgr_t *c, bool rbf_removed, bool rf_allowed,
                          bool pass_active, uint32_t met_sec, uint16_t vbat_mv) {
    if (c == NULL) { return CS_ERR_INVALID; }

    /* Hardware + firmware double RF lockout before t=2700 s or when RBF installed */
    if (!rbf_removed || !rf_allowed) {
        c->tx_blocked_inhibit++;
        return CS_ERR_LOCKOUT;
    }

    uint8_t buf[RING_Q_ITEM_MAX];
    uint16_t len = 0U;

    /* Drain priority wildfire UHF alerts immediately */
    if (ringq_pop(&c->uhf_priority_q, buf, sizeof(buf), &len) == CS_OK) {
        (void)hal_uart_write(0U, buf, len);
        c->uhf_alerts_tx++;
    }
    /* Periodic UHF beacon (60 s cadence; never suppressed by an alert) */
    if ((met_sec % 60U) == 0U) {
        /* Periodic UHF beacon (60 s cadence) */
        uint8_t hk[6] = {
            (uint8_t)(met_sec >> 24U), (uint8_t)(met_sec >> 16U),
            (uint8_t)(met_sec >> 8U),  (uint8_t)(met_sec & 0xFFU),
            (uint8_t)(vbat_mv >> 8U),  (uint8_t)(vbat_mv & 0xFFU),
        };
        csp_packet_t bcn;
        if (csp_build_pus(&bcn, CSP_ADDR_COMMS, CSP_ADDR_GND_TNC, PUS_SVC_HK, 1U, hk, sizeof(hk)) == CS_OK) {
            size_t wlen = 0U;
            if (csp_encode(&bcn, buf, sizeof(buf), &wlen) == CS_OK) {
                (void)hal_uart_write(0U, buf, wlen);
                c->uhf_beacons_tx++;
            }
        }
    }

    /* High-rate S-band tile downlink burst during ground-station pass */
    if (pass_active) {
        while (ringq_pop(&c->sband_tile_q, buf, sizeof(buf), &len) == CS_OK) {
            (void)hal_uart_write(1U, buf, len);
            c->sband_tiles_tx++;
        }
    }

    return CS_OK;
}
