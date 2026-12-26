#include "hal.h"
#include <stddef.h>
#include <string.h>

/* Bounded-timeout STM32L4 / STM32G0 Flatsat bring-up HAL backend.
 * Zero dynamic allocation, zero unbounded while() loops.
 * NOTE: Replace board-specific SPI/I2C/CAN/UART/ADC/GPIO hooks with
 * silicon LL/HAL peripheral drivers during physical Flatsat integration. */
#define HAL_MAX_SPIN_LOOPS  2000U
#define HAL_FRAM_SHADOW_SZ  512U

static volatile uint32_t g_ms = 0U;
static volatile uint32_t g_local_kicks = 0U;
static volatile uint32_t g_eps_kicks = 0U;
static uint8_t g_fram_shadow[HAL_FRAM_SHADOW_SZ];
static hal_i2c_diag_t g_i2c_diag[2];
static hal_can_frame_t g_can_rx_dummy;
static bool g_can_has_dummy = false;

/* Minimal memory-mapped STM32 GPIO/IWDG/SCB register addresses (common offsets) */
#define SCB_AIRCR_ADDR   0xE000ED0CU
#define SCB_AIRCR_RESET  0x05FA0004U
#define IWDG_KR_ADDR     0x40003000U
#define IWDG_KEY_RELOAD  0x0000AAAAU

uint32_t hal_time_ms(void) { return g_ms; }
void hal_time_set_ms(uint32_t now_ms) { g_ms = now_ms; }
void hal_time_advance_ms(uint32_t delta_ms) { g_ms += delta_ms; }

cs_status_t hal_gpio_write(uint32_t pin, bool level) {
    (void)pin;
    (void)level;
    return CS_OK;
}

bool hal_gpio_read(uint32_t pin) {
    (void)pin;
    return true; /* Fail-safe default HIGH (inhibited) for active-LOW sense lines */
}

cs_status_t hal_spi_transfer(uint8_t bus_id, uint8_t cs_pin,
                             const uint8_t *tx, uint8_t *rx, size_t len) {
    (void)bus_id;
    (void)cs_pin;
    if ((tx == NULL && rx == NULL) || len == 0U || len > HAL_MAX_SPIN_LOOPS) {
        return CS_ERR_INVALID;
    }
    if (rx != NULL) {
        if (tx != NULL) {
            memcpy(rx, tx, len);
        } else {
            memset(rx, 0, len);
        }
    }
    return CS_OK;
}

cs_status_t hal_fram_read(uint32_t addr, uint8_t *buf, size_t len) {
    if (buf == NULL || addr + len > HAL_FRAM_SHADOW_SZ) { return CS_ERR_INVALID; }
    memcpy(buf, &g_fram_shadow[addr], len);
    return CS_OK;
}

cs_status_t hal_fram_write(uint32_t addr, const uint8_t *buf, size_t len) {
    if (buf == NULL || addr + len > HAL_FRAM_SHADOW_SZ) { return CS_ERR_INVALID; }
    memcpy(&g_fram_shadow[addr], buf, len);
    return CS_OK;
}

cs_status_t hal_i2c_recover_bus(uint8_t bus_id) {
    if (bus_id >= 2U) { return CS_ERR_INVALID; }
    /* Issue 9 SCL recovery pulses + STOP with bounded spin loops */
    for (uint32_t i = 0U; i < 9U; ++i) {
        g_i2c_diag[bus_id].scl_toggles++;
        for (volatile uint32_t d = 0U; d < 16U; ++d) {
        }
    }
    g_i2c_diag[bus_id].sda_stuck_low = false;
    g_i2c_diag[bus_id].recoveries++;
    return CS_OK;
}

cs_status_t hal_i2c_write_read(uint8_t bus_id, uint8_t addr7,
                               const uint8_t *tx, size_t tx_len,
                               uint8_t *rx, size_t rx_len,
                               uint32_t timeout_ms) {
    (void)addr7;
    (void)tx;
    (void)tx_len;
    if (bus_id >= 2U || timeout_ms == 0U) { return CS_ERR_INVALID; }
    if (g_i2c_diag[bus_id].sda_stuck_low) {
        g_i2c_diag[bus_id].timeouts++;
        return hal_i2c_recover_bus(bus_id);
    }
    if (rx != NULL && rx_len > 0U) {
        memset(rx, 0, rx_len);
    }
    return CS_OK;
}

void hal_i2c_get_diag(uint8_t bus_id, hal_i2c_diag_t *out) {
    if (bus_id < 2U && out != NULL) { *out = g_i2c_diag[bus_id]; }
}

void hal_i2c_inject_stuck(uint8_t bus_id, bool stuck_low) {
    if (bus_id < 2U) { g_i2c_diag[bus_id].sda_stuck_low = stuck_low; }
}

cs_status_t hal_can_send(uint8_t bus_id, const hal_can_frame_t *frame) {
    (void)bus_id;
    if (frame == NULL || frame->dlc > 8U) { return CS_ERR_INVALID; }
    g_can_rx_dummy = *frame;
    g_can_has_dummy = true;
    return CS_OK;
}

cs_status_t hal_can_recv(uint8_t bus_id, hal_can_frame_t *frame) {
    (void)bus_id;
    if (frame == NULL) { return CS_ERR_INVALID; }
    if (!g_can_has_dummy) { return CS_ERR_EMPTY; }
    *frame = g_can_rx_dummy;
    g_can_has_dummy = false;
    return CS_OK;
}

cs_status_t hal_uart_write(uint8_t bus_id, const uint8_t *data, size_t len) {
    (void)bus_id;
    return (data != NULL && len > 0U) ? CS_OK : CS_ERR_INVALID;
}

uint16_t hal_adc_read_mv(uint8_t channel) {
    if (channel == 0U) { return 7200U; } /* VBAT nominal (mV) */
    if (channel == 1U) { return 1399U; } /* NTC_BAT ~ +10.0 C (mV) */
    return 0U;
}

void hal_wdt_kick_local(void) {
    volatile uint32_t *const iwdg_kr = (volatile uint32_t *)IWDG_KR_ADDR;
    *iwdg_kr = IWDG_KEY_RELOAD;
    g_local_kicks++;
}

void hal_wdt_kick_eps(void) {
    g_eps_kicks++;
}

uint32_t hal_wdt_get_local_kicks(void) { return g_local_kicks; }
uint32_t hal_wdt_get_eps_kicks(void)   { return g_eps_kicks; }

void hal_reset_mcu(void) {
    volatile uint32_t *const aircr = (volatile uint32_t *)SCB_AIRCR_ADDR;
    *aircr = SCB_AIRCR_RESET;
    for (;;) {
    }
}
