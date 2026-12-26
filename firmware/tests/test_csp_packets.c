#include "csp_lite.h"
#include "hw_pinmap_autogen.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    const uint8_t body[] = {0xDE, 0xAD, 0xBE, 0xEF, 0x12, 0x34, 0x56, 0x78, 0x9A, 0xBC};
    csp_packet_t tx;
    assert(csp_build_pus(&tx, CSP_ADDR_OBC, CSP_ADDR_GND_TNC, PUS_SVC_HK, 25U, body, sizeof(body)) == CS_OK);

    /* Encode/decode roundtrip + CRC32C tamper detection */
    uint8_t wire[300];
    size_t wlen = 0U;
    assert(csp_encode(&tx, wire, sizeof(wire), &wlen) == CS_OK);
    csp_packet_t rx;
    assert(csp_decode(wire, wlen, &rx) == CS_OK);
    assert(rx.src == CSP_ADDR_OBC && rx.dst == CSP_ADDR_GND_TNC && rx.len == tx.len);
    assert(memcmp(rx.data, tx.data, tx.len) == 0);

    wire[5] ^= 0x01U;
    assert(csp_decode(wire, wlen, &rx) == CS_ERR_CRC);

    /* CFP v1 reject invalid DLC > 8 and orphan MORE fragments */
    csp_cfp_rx_ctx_t ctx;
    csp_cfp_rx_init(&ctx);
    bool complete = false;
    hal_can_frame_t bad = {.id = (1U << 18U), .dlc = 9U};
    assert(csp_cfp_recv_ctx(&ctx, &bad, 10U, &complete, &rx) == CS_ERR_INVALID);
    hal_can_frame_t orphan = {.id = (1U << 18U), .dlc = 4U};
    assert(csp_cfp_recv_ctx(&ctx, &orphan, 10U, &complete, &rx) == CS_ERR_INVALID);

    /* CAN Fragmentation Protocol (CFP v1) multi-frame reassembly */
    assert(csp_cfp_send(0U, &tx) == CS_OK);
    hal_can_frame_t fr;
    int frames = 0;
    while (hal_can_recv(0U, &fr) == CS_OK) {
        frames++;
        assert(csp_cfp_recv_ctx(&ctx, &fr, 100U, &complete, &rx) == CS_OK);
    }
    assert(frames >= 3 && complete);
    assert(memcmp(rx.data, tx.data, tx.len) == 0);

    puts("test_csp_packets: PASS");
    return 0;
}
