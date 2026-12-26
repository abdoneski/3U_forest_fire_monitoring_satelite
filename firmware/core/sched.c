#include "sched.h"
#include "hal.h"
#include <string.h>

void sched_init(sched_t *s) {
    memset(s, 0, sizeof(*s));
}

cs_status_t sched_register(sched_t *s, const char *name, sched_fn_t fn, void *ctx,
                           uint32_t period_ms, bool critical) {
    if (s == NULL || fn == NULL || period_ms == 0U || s->count >= SCHED_MAX_TASKS) {
        return CS_ERR_INVALID;
    }
    sched_task_t *t = &s->tasks[s->count++];
    t->name = name;
    t->fn = fn;
    t->ctx = ctx;
    t->period_ms = period_ms;
    t->last_run_ms = 0U;
    t->critical = critical;
    t->checked_in = true;
    t->enabled = true;
    return CS_OK;
}

void sched_tick(sched_t *s, uint32_t now_ms) {
    if (s == NULL) { return; }
    for (size_t i = 0U; i < s->count; ++i) {
        sched_task_t *t = &s->tasks[i];
        if (!t->enabled || t->fn == NULL) { continue; }
        if ((uint32_t)(now_ms - t->last_run_ms) >= t->period_ms) {
            t->last_run_ms = now_ms;
            t->fn(now_ms, t->ctx);
            t->checked_in = true;
        }
    }

    /* Kick watchdogs only when NO critical task is overdue beyond 2x its period. */
    bool all_ok = true;
    for (size_t i = 0U; i < s->count; ++i) {
        sched_task_t *t = &s->tasks[i];
        if (!t->critical || !t->enabled) { continue; }
        uint32_t age = (uint32_t)(now_ms - t->last_run_ms);
        if (!t->checked_in || age > (t->period_ms * 2U)) {
            all_ok = false;
            break;
        }
    }
    if (all_ok) {
        hal_wdt_kick_local();
        hal_wdt_kick_eps();
        s->wdt_kicks++;
    } else {
        s->wdt_withheld++;
    }
}

void ringq_init(static_ringq_t *q) {
    memset(q, 0, sizeof(*q));
}

cs_status_t ringq_push(static_ringq_t *q, const uint8_t *data, uint16_t len) {
    if (q == NULL || data == NULL || len == 0U || len > RING_Q_ITEM_MAX) {
        return CS_ERR_INVALID;
    }
    if (q->count >= RING_Q_CAP) {
        return CS_ERR_FULL;
    }
    memcpy(q->buf[q->head], data, len);
    q->len[q->head] = len;
    q->head = (uint8_t)((q->head + 1U) % RING_Q_CAP);
    q->count++;
    return CS_OK;
}

cs_status_t ringq_pop(static_ringq_t *q, uint8_t *out, uint16_t out_cap, uint16_t *out_len) {
    if (q == NULL || out == NULL || out_len == NULL) {
        return CS_ERR_INVALID;
    }
    if (q->count == 0U) {
        return CS_ERR_EMPTY;
    }
    uint16_t n = q->len[q->tail];
    if (n > out_cap) {
        return CS_ERR_INVALID;
    }
    memcpy(out, q->buf[q->tail], n);
    *out_len = n;
    q->tail = (uint8_t)((q->tail + 1U) % RING_Q_CAP);
    q->count--;
    return CS_OK;
}
