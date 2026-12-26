#include "crc32.h"
#include "fram_store.h"
#include "hal.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    /* IEEE 802.3 CRC-32 standard check vector ("123456789" -> 0xCBF43926) */
    const uint8_t vec[] = "123456789";
    assert(crc32_ieee(vec, 9U) == 0xCBF43926U);
    /* Castagnoli CRC-32C standard check vector ("123456789" -> 0xE3069283) */
    assert(crc32c_castagnoli(vec, 9U) == 0xE3069283U);

    fram_state_t st;
    fram_state_defaults(&st);
    st.deploy_timer_sec = 900U;
    st.rf_silence_sec = 900U;
    assert(fram_store_save(&st) == CS_OK);

    /* Inject SEU bit-flip in Slot A */
    uint8_t byte = 0U;
    assert(hal_fram_read(FRAM_SLOT_A_ADDR + 8U, &byte, 1U) == CS_OK);
    byte ^= 0x5AU;
    assert(hal_fram_write(FRAM_SLOT_A_ADDR + 8U, &byte, 1U) == CS_OK);

    fram_state_t loaded;
    fram_diag_t diag;
    memset(&diag, 0, sizeof(diag));
    assert(fram_store_load(&loaded, &diag) == CS_OK);
    assert(loaded.deploy_timer_sec == 900U);
    assert(loaded.rf_silence_sec == 900U);
    assert(diag.slot_a_errors == 1U);
    assert(diag.auto_heals == 1U);

    /* Verify Slot A was auto-healed cleanly */
    memset(&diag, 0, sizeof(diag));
    assert(fram_store_load(&loaded, &diag) == CS_OK);
    assert(diag.slot_a_errors == 0U && diag.slot_b_errors == 0U);

    puts("test_fram_crc: PASS");
    return 0;
}
