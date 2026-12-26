#ifndef CSP_LITE_H
#define CSP_LITE_H

#include "cubesat_types.h"
#include "hal.h"

/* CubeSat Space Protocol (libcsp v1 compatible 32-bit header):
 *   bits 31..30: Priority (2 bits)
 *   bits 29..25: Source address (5 bits)
 *   bits 24..20: Destination address (5 bits)
 *   bits 19..14: Destination port (6 bits)
 *   bits 13..8 : Source port (6 bits)
 *   bits  7..0 : Flags (8 bits; bit 0 = CRC32C)
 */
#define CSP_FLAG_CRC32C 0x01U
#define CSP_MAX_PAYLOAD 256U

/* PUS-lite service types */
#define PUS_SVC_ACK        1U
#define PUS_SVC_HK         3U
#define PUS_SVC_EVENT      5U
#define PUS_SVC_CMD        8U
#define PUS_SVC_PING       17U

typedef struct {
    uint8_t  priority;
    uint8_t  src;
    uint8_t  dst;
    uint8_t  dport;
    uint8_t  sport;
    uint8_t  flags;
    uint16_t len;
    uint8_t  data[CSP_MAX_PAYLOAD];
} csp_packet_t;

typedef struct {
    bool     active;
    uint8_t  src;
    uint8_t  dst;
    uint16_t id;
    uint32_t last_rx_ms;
    size_t   pos;
    uint8_t  buf[4U + CSP_MAX_PAYLOAD + 4U];
} csp_cfp_rx_ctx_t;

uint32_t    csp_pack_id(const csp_packet_t *pkt);
void        csp_unpack_id(uint32_t id, csp_packet_t *pkt);

/* Serialize packet to byte buffer: [4B BE ID][payload][4B BE CRC32C if flagged] */
cs_status_t csp_encode(const csp_packet_t *pkt, uint8_t *out, size_t out_cap, size_t *out_len);
cs_status_t csp_decode(const uint8_t *buf, size_t len, csp_packet_t *pkt);

/* CAN Fragmentation Protocol (CFP v1) helpers (8-byte CAN frames) */
#define CSP_CFP_BEGIN 0U
#define CSP_CFP_MORE  1U

void        csp_cfp_rx_init(csp_cfp_rx_ctx_t *ctx);
cs_status_t csp_cfp_send(uint8_t can_bus, const csp_packet_t *pkt);
cs_status_t csp_cfp_recv_ctx(csp_cfp_rx_ctx_t *ctx, const hal_can_frame_t *fr,
                             uint32_t now_ms, bool *complete, csp_packet_t *out_pkt);

/* PUS-lite builder */
cs_status_t csp_build_pus(csp_packet_t *pkt, uint8_t src, uint8_t dst,
                          uint8_t service, uint8_t subtype,
                          const uint8_t *body, uint16_t body_len);

#endif /* CSP_LITE_H */
