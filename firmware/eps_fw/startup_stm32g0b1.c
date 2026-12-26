#include <stddef.h>
#include <stdint.h>

extern uint32_t _estack;
extern uint32_t _sidata;
extern uint32_t _sdata;
extern uint32_t _edata;
extern uint32_t _sbss;
extern uint32_t _ebss;

extern int main(void);

void *memcpy(void *dst, const void *src, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    for (size_t i = 0U; i < n; ++i) {
        d[i] = s[i];
    }
    return dst;
}

void *memset(void *dst, int c, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    for (size_t i = 0U; i < n; ++i) {
        d[i] = (uint8_t)c;
    }
    return dst;
}

void Default_Handler(void) {
    __asm volatile("dsb sy" ::: "memory");
    volatile uint32_t *const aircr = (volatile uint32_t *)0xE000ED0CU;
    *aircr = 0x05FA0004U;
    __asm volatile("dsb sy" ::: "memory");
    for (;;) {
    }
}

void Reset_Handler(void) {
    uint32_t *src = &_sidata;
    uint32_t *dst = &_sdata;
    while (dst < &_edata) {
        *dst++ = *src++;
    }
    dst = &_sbss;
    while (dst < &_ebss) {
        *dst++ = 0U;
    }
    (void)main();
    Default_Handler();
}

/* STM32G0B1CBT6 full vector table: 16 core exceptions + 32 external peripheral IRQs = 48 entries */
__attribute__((section(".isr_vector"), used))
void (*const g_isr_vector[48])(void) = {
    [0]  = (void (*)(void))&_estack,
    [1]  = Reset_Handler,
    [2 ... 3]   = Default_Handler,
    [11]        = Default_Handler,
    [14 ... 15] = Default_Handler,
    [16 ... 47] = Default_Handler,
};
