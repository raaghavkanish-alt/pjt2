#include <stdint.h>
#include <stdbool.h>

#ifndef PRECISION
#define PRECISION 8
#endif

#ifndef REUSE_LEVEL
#define REUSE_LEVEL 4
#endif

#if PRECISION != 4 && PRECISION != 8
#error "PRECISION must be 4 or 8"
#endif

#if REUSE_LEVEL != 1 && REUSE_LEVEL != 2 && REUSE_LEVEL != 4 && REUSE_LEVEL != 8 && REUSE_LEVEL != 16
#error "REUSE_LEVEL must be 1, 2, 4, 8, or 16"
#endif

#define MARK_GEMM_START         (*(volatile uint32_t *)0x0001FF08u)
#define MARK_GEMM_END           (*(volatile uint32_t *)0x0001FF0Cu)
#define REUSE_LEVEL_MMIO        (*(volatile uint32_t *)0x0001FF10u)
#define PACKING_WORK_MMIO       (*(volatile uint32_t *)0x0001FF14u)
#define RESULT_CHECKSUM         (*(volatile uint32_t *)0x0001FF1Cu)
#define MARK_DONE               (*(volatile uint32_t *)0x0001FF20u)

/*
 * P0.3d Shape Validation Microbenchmark:
 * Tests different convolution shapes while keeping total MACs fixed:
 * Shape 1 (Baseline Conv1): K=64, S=4, F=16 -> 64 dots = 4,096 MACs
 * Shape 2 (Narrower Filter): K=32, S=8, F=16 -> 128 dots = 4,096 MACs
 * Shape 3 (Deeper / Wider): K=128, S=2, F=16 -> 32 dots = 4,096 MACs
 */
#ifndef K_LENGTH
#define K_LENGTH 32u
#endif

#ifndef NUM_OUTPUT_STEPS
#define NUM_OUTPUT_STEPS 8u
#endif

#ifndef STRIDE
#define STRIDE 8u
#endif

#ifndef NUM_FILTERS
#define NUM_FILTERS 16u
#endif

#define TOTAL_DOTS (NUM_FILTERS * NUM_OUTPUT_STEPS)

#define LANES (32u / PRECISION)
#define WORDS_PER_DOT (K_LENGTH / LANES)
#define MASK ((1u << PRECISION) - 1u)

static inline __attribute__((always_inline)) int32_t dot_hw(uint32_t a, uint32_t b) {
    int32_t out;
#if PRECISION == 4
    __asm__ volatile (".insn r 0x0b, 1, 0, %0, %1, %2" : "=r"(out) : "r"(a), "r"(b));
#else
    __asm__ volatile (".insn r 0x0b, 2, 0, %0, %1, %2" : "=r"(out) : "r"(a), "r"(b));
#endif
    return out;
}

/* Independent Software Reference Oracle Signed Lane Unpack */
static inline __attribute__((always_inline)) int32_t unpack_signed_lane(uint32_t word, uint32_t lane) {
#if PRECISION == 4
    int32_t nib = (int32_t)((word >> (lane * 4)) & 0xFu);
    if (nib & 0x8) nib |= ~0xFu;
    return nib;
#elif PRECISION == 8
    int32_t b = (int32_t)((word >> (lane * 8)) & 0xFFu);
    if (b & 0x80) b |= ~0xFFu;
    return b;
#endif
}

/*
 * Activation Window Packing Function:
 * For INT8: Direct 32-bit load (4 bytes) - realistic direct memory access.
 * For INT4: Bitwise lane-packing into 32-bit registers (8 lanes of 4 bits).
 */
static inline __attribute__((always_inline)) uint32_t pack_activation_word(const int8_t *src, uint32_t offset) {
#if PRECISION == 8
    return *((const uint32_t *)(src + offset));
#elif PRECISION == 4
    uint32_t packed = 0;
    for (uint32_t lane = 0; lane < 8; lane++) {
        int8_t val = src[offset + lane];
        uint32_t nib = ((uint32_t)val) & 0xFu;
        packed |= (nib << (lane * 4));
    }
    return packed;
#endif
}

/* 4-byte aligned sensor input buffer & pre-packed filter coefficients */
static int8_t __attribute__((aligned(4))) sensor_input[NUM_OUTPUT_STEPS * STRIDE + K_LENGTH + 32];
static uint32_t packed_filters[NUM_FILTERS * WORDS_PER_DOT];

/* Hardware computed outputs & software oracle reference outputs */
static int32_t hw_outputs[TOTAL_DOTS];
static int32_t ref_outputs[TOTAL_DOTS];

static uint32_t packed_window[WORDS_PER_DOT];

#ifndef WINDOW_OFFSET
#define WINDOW_OFFSET 0
#endif

int main(void) {
    /* Initialize sensor input with deterministic pattern */
    for (uint32_t i = 0; i < sizeof(sensor_input); i++) {
        sensor_input[i] = (int8_t)((int32_t)((i + WINDOW_OFFSET) % 17) - 8);
    }

    /* Initialize all 16 filters with deterministic patterns */
    for (uint32_t f = 0; f < NUM_FILTERS; f++) {
        for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
#if PRECISION == 8
            uint32_t word = 0;
            for (uint32_t l = 0; l < 4; l++) {
                int8_t coef = (int8_t)(((f * 7 + w * 3 + l + 1) % 15) - 7);
                word |= (((uint32_t)coef) & 0xFFu) << (l * 8);
            }
            packed_filters[f * WORDS_PER_DOT + w] = word;
#elif PRECISION == 4
            uint32_t word = 0;
            for (uint32_t l = 0; l < 8; l++) {
                int8_t coef = (int8_t)(((f * 5 + w * 3 + l + 1) % 7) - 3);
                word |= (((uint32_t)coef) & 0xFu) << (l * 4);
            }
            packed_filters[f * WORDS_PER_DOT + w] = word;
#endif
        }
    }

    REUSE_LEVEL_MMIO = REUSE_LEVEL;

    int32_t total_checksum = 0;
    uint32_t packing_invocations = 0;

    /* ================================================================= */
    /* REGION OF INTEREST (ROI): Convolution Layer Execution             */
    /* ================================================================= */
    MARK_GEMM_START = 1;

    for (uint32_t s = 0; s < NUM_OUTPUT_STEPS; s++) {
        uint32_t in_offset = s * STRIDE;

        for (uint32_t f_base = 0; f_base < NUM_FILTERS; f_base += REUSE_LEVEL) {
            /* 1. Pack activation window for this group of REUSE_LEVEL filters */
            for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
                packed_window[w] = pack_activation_word(sensor_input, in_offset + w * LANES);
            }
            packing_invocations++;

            /* 2. Compute dot products for the REUSE_LEVEL filters sharing packed_window */
            for (uint32_t rf = 0; rf < REUSE_LEVEL; rf++) {
                uint32_t f = f_base + rf;
                const uint32_t *filt = &packed_filters[f * WORDS_PER_DOT];
                int32_t acc = 0;

                for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
                    acc += dot_hw(packed_window[w], filt[w]);
                }

                hw_outputs[s * NUM_FILTERS + f] = acc;
                total_checksum += acc;
            }
        }
    }

    MARK_GEMM_END = 1;

    PACKING_WORK_MMIO = packing_invocations;
    RESULT_CHECKSUM = (uint32_t)total_checksum;

    /* ================================================================= */
    /* INDEPENDENT OUTPUT VERIFICATION ORACLE (Untimed Post-GEMM)        */
    /* Every single output value is checked individually!                */
    /* ================================================================= */
    for (uint32_t i = 0; i < TOTAL_DOTS; i++) {
        ref_outputs[i] = 0;
    }

    for (uint32_t s = 0; s < NUM_OUTPUT_STEPS; s++) {
        uint32_t in_offset = s * STRIDE;
        for (uint32_t w = 0; w < WORDS_PER_DOT; w++) {
            uint32_t pw = pack_activation_word(sensor_input, in_offset + w * LANES);
            int32_t act_lanes[LANES];
            for (uint32_t l = 0; l < LANES; l++) {
                act_lanes[l] = unpack_signed_lane(pw, l);
            }

            for (uint32_t f = 0; f < NUM_FILTERS; f++) {
                const uint32_t *filt = &packed_filters[f * WORDS_PER_DOT];
                uint32_t fw = filt[w];
                int32_t term = 0;
                for (uint32_t l = 0; l < LANES; l++) {
                    term += act_lanes[l] * unpack_signed_lane(fw, l);
                }
                ref_outputs[s * NUM_FILTERS + f] += term;
            }
        }
    }

    uint32_t mismatches = 0;
    for (uint32_t i = 0; i < TOTAL_DOTS; i++) {
        if (hw_outputs[i] != ref_outputs[i]) {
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
