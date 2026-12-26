#include "hal.h"
#include <string.h>

#define MOCK_FRAM_SIZE  8192U
#define MOCK_I2C_BUSES  2U
#define MOCK_CAN_BUSES  2U
#define MOCK_CAN_QDEPTH 32U

static uint32_t g_now_ms = 0U;
static uint8_t  g_fram[MOCK_FRAM_SIZE];
static bool     g_gpio[65];
static hal_i2c_diag_t g_i2c_diag[MOCK_I2C_BUSES];
static uint32_t g_i2c_stuck_recover_after[MOCK_I2C_BUSES];
static hal_can_frame_t g_can_q[MOCK_CAN_BUSES][MOCK_CAN_QDEPTH];
static uint32_t g_can_head[MOCK_CAN_BUSES];
static uint32_t g_can_tail[MOCK_CAN_BUSES];
static uint32_t g_local_kicks = 0U;
static uint32_t g_eps_kicks = 0U;
static uint16_t g_adc_mv[16];

uint32_t hal_time_ms(void) { return g_now_ms; }
void hal_time_set_ms(uint32_t now_ms) { g_now_ms = now_ms; }
void hal_time_advance_ms(uint32_t delta_ms) { g_now_ms += delta_ms; }

cs_status_t hal_gpio_write(uint32_t pin, bool level) {
    if (pin >= 65U) { return CS_ERR_INVALID; }
    g_gpio[pin] = level;
    return CS_OK;
}

bool hal_gpio_read(uint32_t pin) {
    return (pin < 65U) ? g_gpio[pin] : false;
}

cs_status_t hal_spi_transfer(uint8_t bus_id, uint8_t cs_pin, const uint8_t *tx, uint8_t *rx, size_t len) {
    (void)bus_id;
    (void)cs_pin;
    if ((tx == NULL && rx == NULL) || len == 0U) { return CS_ERR_INVALID; }
    if (rx != NULL && tx != NULL) {
        memcpy(rx, tx, len);
    } else if (rx != NULL) {
        memset(rx, 0, len);
    }
    return CS_OK;
}

cs_status_t hal_fram_read(uint32_t addr, uint8_t *buf, size_t len) {
    if (buf == NULL || addr + len > MOCK_FRAM_SIZE) { return CS_ERR_INVALID; }
    memcpy(buf, &g_fram[addr], len);
    return CS_OK;
}

cs_status_t hal_fram_write(uint32_t addr, const uint8_t *buf, size_t len) {
    if (buf == NULL || addr + len > MOCK_FRAM_SIZE) { return CS_ERR_INVALID; }
    memcpy(&g_fram[addr], buf, len);
    return CS_OK;
}

cs_status_t hal_i2c_recover_bus(uint8_t bus_id) {
    if (bus_id >= MOCK_I2C_BUSES) { return CS_ERR_INVALID; }
    hal_i2c_diag_t *d = &g_i2c_diag[bus_id];
    /* Toggle SCL up to 9 clock cycles + issue STOP condition */
    for (uint32_t clk = 0U; clk < 9U; ++clk) {
        d->scl_toggles++;
        if (d->sda_stuck_low && clk >= g_i2c_stuck_recover_after[bus_id]) {
            d->sda_stuck_low = false;
            d->recoveries++;
            return CS_OK;
        }
    }
    if (d->sda_stuck_low) {
        d->escalations++;
        return CS_ERR_BUS_STUCK;
    }
    d->recoveries++;
    return CS_OK;
}

cs_status_t hal_i2c_write_read(uint8_t bus_id, uint8_t addr7,
                               const uint8_t *tx, size_t tx_len,
                               uint8_t *rx, size_t rx_len,
                               uint32_t timeout_ms) {
    (void)addr7;
    (void)tx;
    (void)tx_len;
    if (bus_id >= MOCK_I2C_BUSES || timeout_ms == 0U) { return CS_ERR_INVALID; }
    hal_i2c_diag_t *d = &g_i2c_diag[bus_id];
    if (d->sda_stuck_low) {
        d->timeouts++;
        cs_status_t rec = hal_i2c_recover_bus(bus_id);
        if (rec != CS_OK) { return CS_ERR_TIMEOUT; }
    }
    if (rx != NULL && rx_len > 0U) {
        memset(rx, 0, rx_len);
    }
    return CS_OK;
}

void hal_i2c_get_diag(uint8_t bus_id, hal_i2c_diag_t *out) {
    if (bus_id < MOCK_I2C_BUSES && out != NULL) { *out = g_i2c_diag[bus_id]; }
}

void hal_i2c_inject_stuck(uint8_t bus_id, bool stuck_low) {
    if (bus_id < MOCK_I2C_BUSES) {
        g_i2c_diag[bus_id].sda_stuck_low = stuck_low;
        g_i2c_stuck_recover_after[bus_id] = 4U; /* Clears on 5th SCL clock pulse */
    }
}

cs_status_t hal_can_send(uint8_t bus_id, const hal_can_frame_t *frame) {
    if (bus_id >= MOCK_CAN_BUSES || frame == NULL || frame->dlc > 8U) { return CS_ERR_INVALID; }
    uint32_t next = (g_can_head[bus_id] + 1U) % MOCK_CAN_QDEPTH;
    if (next == g_can_tail[bus_id]) { return CS_ERR_FULL; }
    g_can_q[bus_id][g_can_head[bus_id]] = *frame;
    g_can_head[bus_id] = next;
    return CS_OK;
}

cs_status_t hal_can_recv(uint8_t bus_id, hal_can_frame_t *frame) {
    if (bus_id >= MOCK_CAN_BUSES || frame == NULL) { return CS_ERR_INVALID; }
    if (g_can_head[bus_id] == g_can_tail[bus_id]) { return CS_ERR_EMPTY; }
    *frame = g_can_q[bus_id][g_can_tail[bus_id]];
    g_can_tail[bus_id] = (g_can_tail[bus_id] + 1U) % MOCK_CAN_QDEPTH;
    return CS_OK;
}

cs_status_t hal_uart_write(uint8_t bus_id, const uint8_t *data, size_t len) {
    (void)bus_id;
    return (data != NULL && len > 0U) ? CS_OK : CS_ERR_INVALID;
}

uint16_t hal_adc_read_mv(uint8_t channel) {
    return (channel < 16U) ? g_adc_mv[channel] : 0U;
}

void hal_wdt_kick_local(void) { g_local_kicks++; }
void hal_wdt_kick_eps(void)   { g_eps_kicks++; }
uint32_t hal_wdt_get_local_kicks(void) { return g_local_kicks; }
uint32_t hal_wdt_get_eps_kicks(void)   { return g_eps_kicks; }
void hal_reset_mcu(void) { /* No-op on host mock; preserves FRAM */ }
