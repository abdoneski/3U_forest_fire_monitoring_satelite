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

int memcmp(const void *a, const void *b, size_t n) {
    const uint8_t *pa = (const uint8_t *)a;
    const uint8_t *pb = (const uint8_t *)b;
    for (size_t i = 0U; i < n; ++i) {
        if (pa[i] != pb[i]) {
            return (int)pa[i] - (int)pb[i];
        }
    }
    return 0;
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
    /* Enable Cortex-M4F FPU (CP10 & CP11 full access) BEFORE any FP instruction runs! */
    volatile uint32_t *const cpacr = (volatile uint32_t *)0xE000ED88U;
    *cpacr |= (0xFU << 20U);
    __asm volatile("dsb sy\n\tisb sy" ::: "memory");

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

/* STM32L496RGT6 full vector table: 16 core exceptions + 91 external peripheral IRQs = 107 entries */
__attribute__((section(".isr_vector"), used))
void (*const g_isr_vector[107])(void) = {
    [0]  = (void (*)(void))&_estack,
    [1]  = Reset_Handler,
    [2 ... 6]   = Default_Handler,
    [11 ... 12] = Default_Handler,
    [14 ... 15] = Default_Handler,
    [16 ... 106] = Default_Handler,
};
