#ifndef FRAM_STORE_H
#define FRAM_STORE_H

#include "cubesat_types.h"

/* Dual-copy redundant FRAM state store (Slot A + Slot B) with monotonic sequence
 * counter and IEEE 802.3 CRC-32 protection for SEU tolerance. */
#define FRAM_SLOT_A_ADDR 0x0000U
#define FRAM_SLOT_B_ADDR 0x0100U
#define FRAM_MAGIC       0x43533355U /* "CS3U" */
#define FRAM_VERSION     2U

typedef struct {
    uint32_t magic;
    uint16_t version;
    uint16_t mode;
    uint32_t seq;
    uint32_t boot_count;
    uint32_t met_sec;            /* Mission elapsed time (s) */
    uint32_t deploy_timer_sec;   /* Persisted post-deploy wait (0..1800 s) */
    uint32_t rf_silence_sec;     /* Persisted RF silence timer (0..2700 s) */
    uint8_t  ant_deployed;
    uint8_t  sol_deployed;
    uint8_t  safe_reason;
    uint8_t  wdt_reset_count;    /* Consecutive WDT resets in current orbit */
    uint8_t  pay_locked_out;     /* Latched 1 after >= 2 payload LCL trips */
    uint8_t  pay_lcl_trips;      /* Persisted payload LCL trip count */
    uint8_t  reserved[2];
    uint32_t crc32;
} fram_state_t;

typedef struct {
    uint32_t loads_ok;
    uint32_t slot_a_errors;
    uint32_t slot_b_errors;
    uint32_t auto_heals;
} fram_diag_t;

void        fram_state_defaults(fram_state_t *st);
cs_status_t fram_store_save(fram_state_t *st);
cs_status_t fram_store_load(fram_state_t *st, fram_diag_t *diag);

#endif /* FRAM_STORE_H */
