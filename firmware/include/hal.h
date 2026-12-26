#ifndef CUBESAT_HAL_H
#define CUBESAT_HAL_H

#include "cubesat_types.h"

/* HAL abstraction shared by STM32 freestanding targets and host unit tests / SIL. */

typedef struct {
    uint32_t scl_toggles;
    uint32_t recoveries;
    uint32_t escalations;
    uint32_t timeouts;
    bool sda_stuck_low;
} hal_i2c_diag_t;

typedef struct {
    uint32_t id;
    uint8_t  dlc;
    uint8_t  data[8];
} hal_can_frame_t;

uint32_t    hal_time_ms(void);
void        hal_time_set_ms(uint32_t now_ms);
void        hal_time_advance_ms(uint32_t delta_ms);

cs_status_t hal_gpio_write(uint32_t pin, bool level);
bool        hal_gpio_read(uint32_t pin);

cs_status_t hal_spi_transfer(uint8_t bus_id, uint8_t cs_pin, const uint8_t *tx, uint8_t *rx, size_t len);

/* Direct FRAM byte buffer hook (mapped to SPI1 MB85RS2MTAPNF on flight target) */
cs_status_t hal_fram_read(uint32_t addr, uint8_t *buf, size_t len);
cs_status_t hal_fram_write(uint32_t addr, const uint8_t *buf, size_t len);

/* I2C with bounded timeout and 9-clock SCL stuck-bus recovery */
cs_status_t hal_i2c_write_read(uint8_t bus_id, uint8_t addr7,
                               const uint8_t *tx, size_t tx_len,
                               uint8_t *rx, size_t rx_len,
                               uint32_t timeout_ms);
cs_status_t hal_i2c_recover_bus(uint8_t bus_id);
void        hal_i2c_get_diag(uint8_t bus_id, hal_i2c_diag_t *out);
void        hal_i2c_inject_stuck(uint8_t bus_id, bool stuck_low);

cs_status_t hal_can_send(uint8_t bus_id, const hal_can_frame_t *frame);
cs_status_t hal_can_recv(uint8_t bus_id, hal_can_frame_t *frame);

cs_status_t hal_uart_write(uint8_t bus_id, const uint8_t *data, size_t len);
uint16_t    hal_adc_read_mv(uint8_t channel);

void        hal_wdt_kick_local(void);
void        hal_wdt_kick_eps(void);
uint32_t    hal_wdt_get_local_kicks(void);
uint32_t    hal_wdt_get_eps_kicks(void);
void        hal_reset_mcu(void);

#endif /* CUBESAT_HAL_H */
