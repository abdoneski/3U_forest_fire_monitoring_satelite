#include "csp_lite.h"
#include "crc32.h"
#include <string.h>

#define CSP_CFP_TIMEOUT_MS 500U

static void put_be32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24U);
    p[1] = (uint8_t)(v >> 16U);
    p[2] = (uint8_t)(v >> 8U);
    p[3] = (uint8_t)(v);
}

static uint32_t get_be32(const uint8_t *p) {
    return ((uint32_t)p[0] << 24U) |
           ((uint32_t)p[1] << 16U) |
           ((uint32_t)p[2] << 8U)  |
           ((uint32_t)p[3]);
}

uint32_t csp_pack_id(const csp_packet_t *pkt) {
    return (((uint32_t)(pkt->priority & 0x03U)) << 30U) |
           (((uint32_t)(pkt->src      & 0x1FU)) << 25U) |
           (((uint32_t)(pkt->dst      & 0x1FU)) << 20U) |
           (((uint32_t)(pkt->dport    & 0x3FU)) << 14U) |
           (((uint32_t)(pkt->sport    & 0x3FU)) << 8U)  |
           ((uint32_t)(pkt->flags     & 0xFFU));
}

void csp_unpack_id(uint32_t id, csp_packet_t *pkt) {
    pkt->priority = (uint8_t)((id >> 30U) & 0x03U);
    pkt->src      = (uint8_t)((id >> 25U) & 0x1FU);
    pkt->dst      = (uint8_t)((id >> 20U) & 0x1FU);
    pkt->dport    = (uint8_t)((id >> 14U) & 0x3FU);
    pkt->sport    = (uint8_t)((id >> 8U)  & 0x3FU);
    pkt->flags    = (uint8_t)(id & 0xFFU);
}

cs_status_t csp_encode(const csp_packet_t *pkt, uint8_t *out, size_t out_cap, size_t *out_len) {
    if (pkt == NULL || out == NULL || out_len == NULL || pkt->len > CSP_MAX_PAYLOAD) {
        return CS_ERR_INVALID;
    }
    bool use_crc = (pkt->flags & CSP_FLAG_CRC32C) != 0U;
    size_t needed = 4U + (size_t)pkt->len + (use_crc ? 4U : 0U);
    if (out_cap < needed) { return CS_ERR_INVALID; }

    put_be32(out, csp_pack_id(pkt));
    if (pkt->len > 0U) {
        memcpy(&out[4], pkt->data, pkt->len);
    }
    if (use_crc) {
        uint32_t crc = crc32c_castagnoli(out, 4U + (size_t)pkt->len);
        put_be32(&out[4U + pkt->len], crc);
    }
    *out_len = needed;
    return CS_OK;
}

cs_status_t csp_decode(const uint8_t *buf, size_t len, csp_packet_t *pkt) {
    if (buf == NULL || pkt == NULL || len < 4U) { return CS_ERR_INVALID; }
    csp_unpack_id(get_be32(buf), pkt);
    bool use_crc = (pkt->flags & CSP_FLAG_CRC32C) != 0U;
    size_t overhead = use_crc ? 8U : 4U;
    if (len < overhead) { return CS_ERR_INVALID; }
    size_t plen = len - overhead;
    if (plen > CSP_MAX_PAYLOAD) { return CS_ERR_INVALID; }
    if (use_crc) {
        uint32_t exp = crc32c_castagnoli(buf, 4U + plen);
        uint32_t got = get_be32(&buf[4U + plen]);
        if (exp != got) { return CS_ERR_CRC; }
    }
    pkt->len = (uint16_t)plen;
    if (plen > 0U) {
        memcpy(pkt->data, &buf[4], plen);
    }
    return CS_OK;
}

static uint32_t cfp_make_can_id(uint8_t src, uint8_t dst, uint8_t type, uint16_t remain, uint16_t id) {
    return (((uint32_t)(src & 0x1FU)) << 24U) |
           (((uint32_t)(dst & 0x1FU)) << 19U) |
           (((uint32_t)(type & 0x01U)) << 18U) |
           (((uint32_t)(remain & 0xFFU)) << 10U) |
           ((uint32_t)(id & 0x3FFU));
}

void csp_cfp_rx_init(csp_cfp_rx_ctx_t *ctx) {
    if (ctx != NULL) {
        memset(ctx, 0, sizeof(*ctx));
    }
}

static uint16_t s_cfp_id = 1U;

cs_status_t csp_cfp_send(uint8_t can_bus, const csp_packet_t *pkt) {
    uint8_t wire[4U + CSP_MAX_PAYLOAD + 4U];
    size_t wlen = 0U;
    cs_status_t st = csp_encode(pkt, wire, sizeof(wire), &wlen);
    if (st != CS_OK) { return st; }

    uint16_t cid = (uint16_t)(s_cfp_id++ & 0x3FFU);
    size_t offset = 0U;
    uint8_t type = CSP_CFP_BEGIN;
    while (offset < wlen) {
        size_t chunk = wlen - offset;
        if (chunk > 8U) { chunk = 8U; }
        uint16_t remain = (uint16_t)((wlen - offset - chunk + 7U) / 8U);
        hal_can_frame_t fr;
        fr.id = cfp_make_can_id(pkt->src, pkt->dst, type, remain, cid);
        fr.dlc = (uint8_t)chunk;
        memset(fr.data, 0, 8U);
        memcpy(fr.data, &wire[offset], chunk);
        st = hal_can_send(can_bus, &fr);
        if (st != CS_OK) { return st; }
        offset += chunk;
        type = CSP_CFP_MORE;
    }
    return CS_OK;
}

cs_status_t csp_cfp_recv_ctx(csp_cfp_rx_ctx_t *ctx, const hal_can_frame_t *fr,
                             uint32_t now_ms, bool *complete, csp_packet_t *out_pkt) {
    if (ctx == NULL || fr == NULL || complete == NULL || out_pkt == NULL || fr->dlc > 8U) {
        return CS_ERR_INVALID;
    }
    *complete = false;

    uint8_t  src    = (uint8_t)((fr->id >> 24U) & 0x1FU);
    uint8_t  dst    = (uint8_t)((fr->id >> 19U) & 0x1FU);
    uint8_t  type   = (uint8_t)((fr->id >> 18U) & 0x01U);
    uint16_t remain = (uint16_t)((fr->id >> 10U) & 0xFFU);
    uint16_t cid    = (uint16_t)(fr->id & 0x3FFU);

    if (ctx->active && (uint32_t)(now_ms - ctx->last_rx_ms) > CSP_CFP_TIMEOUT_MS) {
        ctx->active = false;
        ctx->pos = 0U;
    }

    if (type == CSP_CFP_BEGIN) {
        ctx->active = true;
        ctx->src = src;
        ctx->dst = dst;
        ctx->id = cid;
        ctx->pos = 0U;
        ctx->last_rx_ms = now_ms;
    } else {
        /* Reject orphan or interleaved MORE fragments from different stream */
        if (!ctx->active || ctx->src != src || ctx->dst != dst || ctx->id != cid) {
            return CS_ERR_INVALID;
        }
        ctx->last_rx_ms = now_ms;
    }

    if (ctx->pos + fr->dlc > sizeof(ctx->buf)) {
        ctx->active = false;
        ctx->pos = 0U;
        return CS_ERR_INVALID;
    }
    memcpy(&ctx->buf[ctx->pos], fr->data, fr->dlc);
    ctx->pos += fr->dlc;

    if (remain == 0U) {
        cs_status_t st = csp_decode(ctx->buf, ctx->pos, out_pkt);
        ctx->active = false;
        ctx->pos = 0U;
        if (st == CS_OK) { *complete = true; }
        return st;
    }
    return CS_OK;
}

cs_status_t csp_build_pus(csp_packet_t *pkt, uint8_t src, uint8_t dst,
                          uint8_t service, uint8_t subtype,
                          const uint8_t *body, uint16_t body_len) {
    if (pkt == NULL || (size_t)body_len + 2U > CSP_MAX_PAYLOAD) {
        return CS_ERR_INVALID;
    }
    pkt->priority = 1U;
    pkt->src = src;
    pkt->dst = dst;
    pkt->dport = service;
    pkt->sport = 20U;
    pkt->flags = CSP_FLAG_CRC32C;
    pkt->data[0] = service;
    pkt->data[1] = subtype;
    if (body != NULL && body_len > 0U) {
        memcpy(&pkt->data[2], body, body_len);
    }
    pkt->len = (uint16_t)(body_len + 2U);
    return CS_OK;
}
