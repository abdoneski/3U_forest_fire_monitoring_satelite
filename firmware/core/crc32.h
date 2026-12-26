#ifndef CRC32_H
#define CRC32_H

#include <stddef.h>
#include <stdint.h>

/* IEEE 802.3 CRC-32 (FRAM state store) */
uint32_t crc32_ieee(const uint8_t *data, size_t len);

/* Castagnoli CRC-32C (CSP v1 packets) */
uint32_t crc32c_castagnoli(const uint8_t *data, size_t len);

#endif /* CRC32_H */
