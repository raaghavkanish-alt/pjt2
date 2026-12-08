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
 * P0.2 Microbenchmark Case 2: Conv1 16-Filter Reuse
 * Geometry: K = 64 reduction length.
 * 16 filters x 4 output sliding steps = 64 dot products = 4,096 MACs.
 * Each window is packed ONCE into packed_window[] and reused across all 16 filters.
 */
#define K_LENGTH 64u
#define NUM_FILTERS 16u
#define NUM_OUTPUT_STEPS 4u
#define STRIDE 8u
#define TOTAL_DOTS (NUM_FILTERS * NUM_OUTPUT_STEPS) /* 64 dots = 4,096 MACs */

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

static inline __attribute__((always_inline)) uint32_t pack_word(const int8_t *src, uint32_t offset) {
    uint32_t packed = 0;
    for (uint32_t lane = 0; lane < LANES; ++lane) {
        int32_t q = (int32_t)src[offset + lane];
        packed |= (((uint32_t)q) & MASK) << (lane * PRECISION);
    }
    return packed;
}

/* Sensor input buffer & pre-packed filter coefficients (16 filters x WORDS_PER_DOT) */
static int8_t sensor_input[NUM_OUTPUT_STEPS * STRIDE + K_LENGTH];
static uint32_t packed_filters[NUM_FILTERS * WORDS_PER_DOT];

/* Hardware computed outputs & software oracle outputs (64 total outputs) */
static int32_t hw_outputs[TOTAL_DOTS];
static int32_t ref_outputs[TOTAL_DOTS];

int main(void) {
    /* Initialize sensor buffer with identical deterministic pattern */
    for (uint32_t i = 0; i < sizeof(sensor_input); i++) {
        sensor_input[i] = (int8_t)((int32_t)(i % 17) - 8);
    }

    /* Initialize all 16 filters with deterministic patterns (filter 0 matches single-filter case) */
    for (uint32_t f = 0; f < NUM_FILTERS; f++) {
        for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
#if PRECISION == 2
            packed_filters[f * WORDS_PER_DOT + w] = (0x55555555u ^ (w * 0x11111111u)) ^ (f * 0x03030303u);
#elif PRECISION == 4
            packed_filters[f * WORDS_PER_DOT + w] = (0x12345678u ^ (w * 0x01010101u)) ^ (f * 0x07070707u);
#else
            packed_filters[f * WORDS_PER_DOT + w] = (0x01020304u ^ (w * 0x00010001u)) ^ (f * 0x0F0F0F0Fu);
#endif
        }
    }

    /* ================================================================= */
    /* STRICT TIMED KERNEL EXECUTION WINDOW (ROI)                        */
    /* ================================================================= */
    int32_t total_checksum = 0;
    uint32_t packed_window[WORDS_PER_DOT];

    MARK_GEMM_START = 1;

    for (uint32_t s = 0; s < NUM_OUTPUT_STEPS; s++) {
        uint32_t in_offset = s * STRIDE;

        /* PACK EACH WINDOW ONCE */
        for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
            packed_window[w] = pack_word(sensor_input, in_offset + w * LANES);
        }

        /* REUSE PACKED WINDOW ACROSS ALL 16 FILTERS */
        /* Unroll across filters to evaluate register pressure */
        for (uint32_t f = 0; f < NUM_FILTERS; f += 4u) {
            const uint32_t *f0 = &packed_filters[(f + 0) * WORDS_PER_DOT];
            const uint32_t *f1 = &packed_filters[(f + 1) * WORDS_PER_DOT];
            const uint32_t *f2 = &packed_filters[(f + 2) * WORDS_PER_DOT];
            const uint32_t *f3 = &packed_filters[(f + 3) * WORDS_PER_DOT];

            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
                uint32_t pw = packed_window[w];
                acc0 += dot_hw(pw, f0[w]);
                acc1 += dot_hw(pw, f1[w]);
                acc2 += dot_hw(pw, f2[w]);
                acc3 += dot_hw(pw, f3[w]);
            }

            hw_outputs[s * NUM_FILTERS + f + 0] = acc0;
            hw_outputs[s * NUM_FILTERS + f + 1] = acc1;
            hw_outputs[s * NUM_FILTERS + f + 2] = acc2;
            hw_outputs[s * NUM_FILTERS + f + 3] = acc3;

            total_checksum += (acc0 + acc1 + acc2 + acc3);
        }
    }

    MARK_GEMM_END = 1;

    RESULT_CHECKSUM = (uint32_t)total_checksum;

    /* Independent Output Verification against Oracle (Untimed Post-GEMM) */
    uint32_t mismatches = 0;
    for (uint32_t s = 0; s < NUM_OUTPUT_STEPS; s++) {
        uint32_t in_offset = s * STRIDE;
        for (uint32_t f = 0; f < NUM_FILTERS; f++) {
            int32_t ref_acc = 0;
            const uint32_t *filt = &packed_filters[f * WORDS_PER_DOT];
            for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
                uint32_t pw = pack_word(sensor_input, in_offset + w * LANES);
                for (uint32_t l = 0; l < LANES; l++) {
                    ref_acc += unpack_signed_lane(pw, l) * unpack_signed_lane(filt[w], l);
                }
            }
            if (hw_outputs[s * NUM_FILTERS + f] != ref_acc) {
                mismatches++;
            }
        }
    }

    if (mismatches == 0) {
        MARK_DONE = 0xC0DEC0DEu;
    } else {
        MARK_DONE = 0xBAD00000u | (mismatches & 0xFFFFu);
    }

    for (;;) __asm__ volatile ("nop");
}
