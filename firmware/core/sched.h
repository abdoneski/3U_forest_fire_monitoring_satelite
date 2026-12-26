#ifndef SCHED_H
#define SCHED_H

#include "cubesat_types.h"

#define SCHED_MAX_TASKS 8U

typedef void (*sched_fn_t)(uint32_t now_ms, void *ctx);

typedef struct {
    const char *name;
    sched_fn_t  fn;
    void       *ctx;
    uint32_t    period_ms;
    uint32_t    last_run_ms;
    bool        critical;
    bool        checked_in;
    bool        enabled;
} sched_task_t;

typedef struct {
    sched_task_t tasks[SCHED_MAX_TASKS];
    size_t       count;
    uint32_t     wdt_kicks;
    uint32_t     wdt_withheld;
} sched_t;

void        sched_init(sched_t *s);
cs_status_t sched_register(sched_t *s, const char *name, sched_fn_t fn, void *ctx,
                           uint32_t period_ms, bool critical);
/* Run all due tasks; kick WDT ONLY when every critical task checked in within period. */
void        sched_tick(sched_t *s, uint32_t now_ms);

/* Fixed-capacity static ring queue (no heap) */
#define RING_Q_CAP 16U
#define RING_Q_ITEM_MAX 256U

typedef struct {
    uint8_t  buf[RING_Q_CAP][RING_Q_ITEM_MAX];
    uint16_t len[RING_Q_CAP];
    uint8_t  head;
    uint8_t  tail;
    uint8_t  count;
} static_ringq_t;

void        ringq_init(static_ringq_t *q);
cs_status_t ringq_push(static_ringq_t *q, const uint8_t *data, uint16_t len);
cs_status_t ringq_pop(static_ringq_t *q, uint8_t *out, uint16_t out_cap, uint16_t *out_len);

#endif /* SCHED_H */
