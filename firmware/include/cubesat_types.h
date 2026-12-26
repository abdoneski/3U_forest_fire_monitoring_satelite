#ifndef CUBESAT_TYPES_H
#define CUBESAT_TYPES_H

#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

/* Strictly zero dynamic heap allocation across all flight firmware. */
#ifdef __GNUC__
#define CS_PACKED __attribute__((packed))
#else
#define CS_PACKED
#endif

typedef enum {
    CS_OK = 0,
    CS_ERR_INVALID = -1,
    CS_ERR_TIMEOUT = -2,
    CS_ERR_BUS_STUCK = -3,
    CS_ERR_CRC = -4,
    CS_ERR_FULL = -5,
    CS_ERR_EMPTY = -6,
    CS_ERR_LOCKOUT = -7,
    CS_ERR_FAULT = -8
} cs_status_t;

typedef enum {
    MODE_STOWED_OFF = 0,
    MODE_POST_DEPLOY_WAIT = 1,
    MODE_DETUMBLE = 2,
    MODE_NOMINAL_IDLE = 3,
    MODE_WILDFIRE_IMAGING = 4,
    MODE_S_BAND_DOWNLINK = 5,
    MODE_SAFE = 6
} spacecraft_mode_t;

/* EPS switched rail indices (matches hardware/01_eps U8..U14) */
typedef enum {
    RAIL_3V3_OBC = 0,
    RAIL_3V3_ADCS = 1,
    RAIL_3V3_COMMS = 2,
    RAIL_5V_ADCS = 3,
    RAIL_5V_COMMS = 4,
    RAIL_5V_PAY = 5,
    RAIL_VBAT_PAY = 6,
    RAIL_COUNT = 7
} eps_rail_id_t;

/* Mission ConOps timing constants (CDS Rev. 14.1) */
#define DEPLOY_INHIBIT_SEC 1800U /* 30 minutes */
#define RF_INHIBIT_SEC     2700U /* 45 minutes */

/* Voltage & thermal thresholds (mV / deci-degrees C) */
#define VBAT_SAFE_MV       6800U
#define VBAT_RECOVER_MV    7200U
#define TBAT_CHG_MIN_DC    0     /* 0.0 C */
#define TBAT_HTR_ON_DC     20    /* +2.0 C */
#define TBAT_HTR_OFF_DC    60    /* +6.0 C */

#endif /* CUBESAT_TYPES_H */
