#include "fram_store.h"
#include "crc32.h"
#include "hal.h"
#include <stddef.h>
#include <string.h>

static uint32_t state_crc(const fram_state_t *st) {
    return crc32_ieee((const uint8_t *)st, offsetof(fram_state_t, crc32));
}

static bool state_valid(const fram_state_t *st) {
    if (st->magic != FRAM_MAGIC || st->version != FRAM_VERSION) {
        return false;
    }
    return state_crc(st) == st->crc32;
}

void fram_state_defaults(fram_state_t *st) {
    memset(st, 0, sizeof(*st));
    st->magic = FRAM_MAGIC;
    st->version = FRAM_VERSION;
    st->mode = (uint16_t)MODE_POST_DEPLOY_WAIT;
    st->seq = 1U;
    st->boot_count = 1U;
    st->crc32 = state_crc(st);
}

cs_status_t fram_store_save(fram_state_t *st) {
    if (st == NULL) { return CS_ERR_INVALID; }
    st->magic = FRAM_MAGIC;
    st->version = FRAM_VERSION;
    st->seq++;
    st->crc32 = state_crc(st);

    /* Write Slot A first, then Slot B; report error if EITHER slot fails to persist. */
    cs_status_t sa = hal_fram_write(FRAM_SLOT_A_ADDR, (const uint8_t *)st, sizeof(*st));
    cs_status_t sb = hal_fram_write(FRAM_SLOT_B_ADDR, (const uint8_t *)st, sizeof(*st));
    if (sa != CS_OK || sb != CS_OK) {
        return CS_ERR_FAULT;
    }
    return CS_OK;
}

cs_status_t fram_store_load(fram_state_t *st, fram_diag_t *diag) {
    if (st == NULL) { return CS_ERR_INVALID; }
    fram_state_t a;
    fram_state_t b;
    memset(&a, 0, sizeof(a));
    memset(&b, 0, sizeof(b));

    cs_status_t ra = hal_fram_read(FRAM_SLOT_A_ADDR, (uint8_t *)&a, sizeof(a));
    cs_status_t rb = hal_fram_read(FRAM_SLOT_B_ADDR, (uint8_t *)&b, sizeof(b));
    bool a_ok = (ra == CS_OK) && state_valid(&a);
    bool b_ok = (rb == CS_OK) && state_valid(&b);

    if (diag != NULL) {
        if (!a_ok) { diag->slot_a_errors++; }
        if (!b_ok) { diag->slot_b_errors++; }
    }

    if (a_ok && b_ok) {
        if (a.seq >= b.seq) {
            *st = a;
            if (a.seq != b.seq) {
                (void)hal_fram_write(FRAM_SLOT_B_ADDR, (const uint8_t *)&a, sizeof(a));
                if (diag != NULL) { diag->auto_heals++; }
            }
        } else {
            *st = b;
            (void)hal_fram_write(FRAM_SLOT_A_ADDR, (const uint8_t *)&b, sizeof(b));
            if (diag != NULL) { diag->auto_heals++; }
        }
        if (diag != NULL) { diag->loads_ok++; }
        return CS_OK;
    }

    if (a_ok) {
        *st = a;
        (void)hal_fram_write(FRAM_SLOT_B_ADDR, (const uint8_t *)&a, sizeof(a));
        if (diag != NULL) { diag->auto_heals++; diag->loads_ok++; }
        return CS_OK;
    }

    if (b_ok) {
        *st = b;
        (void)hal_fram_write(FRAM_SLOT_A_ADDR, (const uint8_t *)&b, sizeof(b));
        if (diag != NULL) { diag->auto_heals++; diag->loads_ok++; }
        return CS_OK;
    }

    fram_state_defaults(st);
    (void)hal_fram_write(FRAM_SLOT_A_ADDR, (const uint8_t *)st, sizeof(*st));
    (void)hal_fram_write(FRAM_SLOT_B_ADDR, (const uint8_t *)st, sizeof(*st));
    return CS_ERR_CRC;
}
