#include <stdint.h>

#ifndef PRECISION
#define PRECISION 8
#endif

#if PRECISION != 2 && PRECISION != 4 && PRECISION != 8
#error "PRECISION must be 2, 4, or 8"
#endif

#define MARK_GEMM_START (*(volatile uint32_t *)0x0001FF08u)
#define MARK_GEMM_END   (*(volatile uint32_t *)0x0001FF0Cu)
#define RESULT_CHECKSUM (*(volatile uint32_t *)0x0001FF1Cu)
#define MARK_DONE       (*(volatile uint32_t *)0x0001FF20u)

/*
 * P0.2 Microbenchmark Case 1: Conv1 Single-Filter (No Reuse)
 * Geometry: K = 64 reduction length.
 * 64 output sliding steps (stride 8) x 1 filter = 64 dot products = 4,096 MACs.
 * Each window is packed once and immediately discarded for a single dot product.
 */
#define K_LENGTH 64u
#define NUM_OUTPUT_STEPS 64u
#define STRIDE 8u
#define LANES (32u / PRECISION)
#define WORDS_PER_DOT (K_LENGTH / LANES)
#define MASK ((1u << PRECISION) - 1u)

static inline __attribute__((always_inline)) int32_t dot_hw(uint32_t a, uint32_t b) {
    int32_t out;
#if PRECISION == 2
    __asm__ volatile (".insn r 0x0b, 0, 0, %0, %1, %2" : "=r"(out) : "r"(a), "r"(b));
#elif PRECISION == 4
    __asm__ volatile (".insn r 0x0b, 1, 0, %0, %1, %2" : "=r"(out) : "r"(a), "r"(b));
#else
    __asm__ volatile (".insn r 0x0b, 2, 0, %0, %1, %2" : "=r"(out) : "r"(a), "r"(b));
#endif
    return out;
}

/* Independent Software Reference Oracle */
static inline int32_t unpack_signed_lane(uint32_t word, uint32_t lane) {
#if PRECISION == 2
    int32_t v = (int32_t)((word >> (lane * 2)) & 0x03u);
    if (v & 0x02) v |= ~0x03;
    return v;
#elif PRECISION == 4
    int32_t v = (int32_t)((word >> (lane * 4)) & 0x0Fu);
    if (v & 0x08) v |= ~0x0F;
    return v;
#else
    int32_t v = (int32_t)((word >> (lane * 8)) & 0xFFu);
    if (v & 0x80) v |= ~0xFF;
    return v;
#endif
}

/* Pack word helper */
static inline __attribute__((always_inline)) uint32_t pack_word(const int8_t *src, uint32_t offset) {
    uint32_t packed = 0;
    for (uint32_t lane = 0; lane < LANES; ++lane) {
        int32_t q = (int32_t)src[offset + lane];
        packed |= (((uint32_t)q) & MASK) << (lane * PRECISION);
    }
    return packed;
}

/* Sensor input buffer & pre-packed filter coefficients */
static int8_t sensor_input[NUM_OUTPUT_STEPS * STRIDE + K_LENGTH];
static uint32_t packed_filter[WORDS_PER_DOT];

/* Hardware computed outputs & software oracle outputs */
static int32_t hw_outputs[NUM_OUTPUT_STEPS];
static int32_t ref_outputs[NUM_OUTPUT_STEPS];

int main(void) {
    /* Initialize sensor buffer with deterministic physical pattern */
    for (uint32_t i = 0; i < sizeof(sensor_input); i++) {
        sensor_input[i] = (int8_t)((int32_t)(i % 17) - 8);
    }

    /* Initialize filter 0 weights */
    for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
#if PRECISION == 2
        packed_filter[w] = 0x55555555u ^ (w * 0x11111111u);
#elif PRECISION == 4
        packed_filter[w] = 0x12345678u ^ (w * 0x01010101u);
#else
        packed_filter[w] = 0x01020304u ^ (w * 0x00010001u);
#endif
    }

    /* ================================================================= */
    /* STRICT TIMED KERNEL EXECUTION WINDOW (ROI)                        */
    /* ================================================================= */
    int32_t total_checksum = 0;

    /* 4-way unrolling to test register pressure under P4 */
    int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

    MARK_GEMM_START = 1;

    for (uint32_t s = 0; s < NUM_OUTPUT_STEPS; s += 4u) {
        uint32_t off0 = (s + 0) * STRIDE;
        uint32_t off1 = (s + 1) * STRIDE;
        uint32_t off2 = (s + 2) * STRIDE;
        uint32_t off3 = (s + 3) * STRIDE;

        int32_t cur0 = 0, cur1 = 0, cur2 = 0, cur3 = 0;

        for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
            uint32_t w_pw = packed_filter[w];
            uint32_t p0 = pack_word(sensor_input, off0 + w * LANES);
            uint32_t p1 = pack_word(sensor_input, off1 + w * LANES);
            uint32_t p2 = pack_word(sensor_input, off2 + w * LANES);
            uint32_t p3 = pack_word(sensor_input, off3 + w * LANES);

            cur0 += dot_hw(p0, w_pw);
            cur1 += dot_hw(p1, w_pw);
            cur2 += dot_hw(p2, w_pw);
            cur3 += dot_hw(p3, w_pw);
        }

        hw_outputs[s + 0] = cur0;
        hw_outputs[s + 1] = cur1;
        hw_outputs[s + 2] = cur2;
        hw_outputs[s + 3] = cur3;

        acc0 += cur0;
        acc1 += cur1;
        acc2 += cur2;
        acc3 += cur3;
    }

    total_checksum = acc0 + acc1 + acc2 + acc3;
    MARK_GEMM_END = 1;

    RESULT_CHECKSUM = (uint32_t)total_checksum;

    /* Independent Output Verification against Oracle (Untimed Post-GEMM) */
    uint32_t mismatches = 0;
    for (uint32_t s = 0; s < NUM_OUTPUT_STEPS; s++) {
        uint32_t in_offset = s * STRIDE;
        int32_t ref_acc = 0;
        for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
            uint32_t pw = pack_word(sensor_input, in_offset + w * LANES);
            uint32_t fw = packed_filter[w];
            for (uint32_t l = 0; l < LANES; l++) {
                ref_acc += unpack_signed_lane(pw, l) * unpack_signed_lane(fw, l);
            }
        }
        if (hw_outputs[s] != ref_acc) {
            mismatches++;
        }
    }

    if (mismatches == 0) {
        MARK_DONE = 0xC0DEC0DEu;
    } else {
        MARK_DONE = 0xBAD00000u | (mismatches & 0xFFFFu);
    }

    for (;;) __asm__ volatile ("nop");
}
