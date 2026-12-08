#include <stdint.h>
#include <stdbool.h>

// Include policy weights based on build flag
#if defined(POLICY_MIXED1)
#include "weights_mixed1.h"
#define POLICY_NAME "Mixed-1 (8/4/4/8)"
#define CONV1_BITS 8
#define CONV2_BITS 4
#define CONV3_BITS 4
#define FC_BITS    8
#elif defined(POLICY_INT8)
#include "weights_int8.h"
#define POLICY_NAME "Uniform INT8 (8/8/8/8)"
#define CONV1_BITS 8
#define CONV2_BITS 8
#define CONV3_BITS 8
#define FC_BITS    8
#elif defined(POLICY_INT4)
#include "weights_int4.h"
#define POLICY_NAME "Uniform INT4 (4/4/4/4)"
#define CONV1_BITS 4
#define CONV2_BITS 4
#define CONV3_BITS 4
#define FC_BITS    4
#elif defined(POLICY_INT2)
#include "weights_int2.h"
#define POLICY_NAME "Uniform INT2 (2/2/2/2)"
#define CONV1_BITS 2
#define CONV2_BITS 2
#define CONV3_BITS 2
#define FC_BITS    2
#else
#error "No policy defined! Specify -DPOLICY_MIXED1, -DPOLICY_INT8, etc."
#endif

#include "test_samples.h"

// Hardware MMIO Markers
#define MMIO_BASE           0x0001FF00
#define MARK_INFER_START    (*(volatile uint32_t*)(MMIO_BASE + 0x08))
#define MARK_INFER_END      (*(volatile uint32_t*)(MMIO_BASE + 0x0C))
#define MARK_CONV1_END      (*(volatile uint32_t*)(MMIO_BASE + 0x10))
#define MARK_CONV2_END      (*(volatile uint32_t*)(MMIO_BASE + 0x14))
#define MARK_CONV3_END      (*(volatile uint32_t*)(MMIO_BASE + 0x18))
#define RESULT_PRED_CLASS   (*(volatile uint32_t*)(MMIO_BASE + 0x1C))
#define STACK_HIGH_WATER    (*(volatile uint32_t*)(MMIO_BASE + 0x20))
#define CANARY_ERROR        (*(volatile uint32_t*)(MMIO_BASE + 0x24))
#define MARK_DONE           (*(volatile uint32_t*)(MMIO_BASE + 0x28))

// Custom SIMD instructions for PicoRV32 PCPI (Opcode 0x0b = CUSTOM_0)
// funct3 = 0x0: INT2 (16 lanes)
// funct3 = 0x1: INT4 (8 lanes)
// funct3 = 0x2: INT8 (4 lanes)
static inline int32_t dot_int2(uint32_t a, uint32_t b) {
    int32_t res;
    asm volatile (".insn r 0x0b, 0x0, 0x0, %0, %1, %2" : "=r"(res) : "r"(a), "r"(b));
    return res;
}

static inline int32_t dot_int4(uint32_t a, uint32_t b) {
    int32_t res;
    asm volatile (".insn r 0x0b, 0x1, 0x0, %0, %1, %2" : "=r"(res) : "r"(a), "r"(b));
    return res;
}

static inline int32_t dot_int8(uint32_t a, uint32_t b) {
    int32_t res;
    asm volatile (".insn r 0x0b, 0x2, 0x0, %0, %1, %2" : "=r"(res) : "r"(a), "r"(b));
    return res;
}

// Activation Ping-Pong Storage (3,072 bytes total)
// Buffer A: 2048 bytes (Conv1 output [16, 128] / Conv3 output [64, 16])
// Buffer B: 1024 bytes (Conv2 output [32, 32])
static int8_t buf_a[2048];
static int8_t buf_b[1024];
static int32_t gap[64];
static int32_t logits[4];

// Pack 4 signed 8-bit values into 32-bit word
static inline uint32_t pack4_int8(int8_t b0, int8_t b1, int8_t b2, int8_t b3) {
    return ((uint32_t)(uint8_t)b0) |
           (((uint32_t)(uint8_t)b1) << 8) |
           (((uint32_t)(uint8_t)b2) << 16) |
           (((uint32_t)(uint8_t)b3) << 24);
}

// Pack 8 signed 4-bit values into 32-bit word
static inline uint32_t pack8_int4(int8_t v0, int8_t v1, int8_t v2, int8_t v3,
                                  int8_t v4, int8_t v5, int8_t v6, int8_t v7) {
    return (((uint32_t)(v0 & 0x0F))) |
           (((uint32_t)(v1 & 0x0F)) << 4) |
           (((uint32_t)(v2 & 0x0F)) << 8) |
           (((uint32_t)(v3 & 0x0F)) << 12) |
           (((uint32_t)(v4 & 0x0F)) << 16) |
           (((uint32_t)(v5 & 0x0F)) << 20) |
           (((uint32_t)(v6 & 0x0F)) << 24) |
           (((uint32_t)(v7 & 0x0F)) << 28);
}

// Single-sample inference function with filter reuse and P4 register unrolling
int run_inference_single_sample(const int8_t *sample_input) {
    // -------------------------------------------------------------
    // Layer 1: Conv1D (16 filters x 1 in x 64 taps, stride 8, pad 28)
    // Input: sample_input[1024], Output: buf_a[16][128]
    // -------------------------------------------------------------
    for (int t = 0; t < 128; t++) {
        int start_idx = t * 8 - 28;

#if CONV1_BITS == 8
        uint32_t w_in[16];
        for (int k = 0; k < 16; k++) {
            int idx = start_idx + k * 4;
            int8_t x0 = (idx + 0 >= 0 && idx + 0 < 1024) ? sample_input[idx + 0] : 0;
            int8_t x1 = (idx + 1 >= 0 && idx + 1 < 1024) ? sample_input[idx + 1] : 0;
            int8_t x2 = (idx + 2 >= 0 && idx + 2 < 1024) ? sample_input[idx + 2] : 0;
            int8_t x3 = (idx + 3 >= 0 && idx + 3 < 1024) ? sample_input[idx + 3] : 0;
            w_in[k] = pack4_int8(x0, x1, x2, x3);
        }

        for (int fb = 0; fb < 16; fb += 4) {
            const uint32_t *w0 = (const uint32_t*)&w_conv1[(fb + 0) * 64];
            const uint32_t *w1 = (const uint32_t*)&w_conv1[(fb + 1) * 64];
            const uint32_t *w2 = (const uint32_t*)&w_conv1[(fb + 2) * 64];
            const uint32_t *w3 = (const uint32_t*)&w_conv1[(fb + 3) * 64];
            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (int k = 0; k < 16; k++) {
                uint32_t in_val = w_in[k];
                acc0 += dot_int8(in_val, w0[k]);
                acc1 += dot_int8(in_val, w1[k]);
                acc2 += dot_int8(in_val, w2[k]);
                acc3 += dot_int8(in_val, w3[k]);
            }

            int32_t s0 = (acc0 * M_CONV1) >> SHIFT_CONV1;
            int32_t s1 = (acc1 * M_CONV1) >> SHIFT_CONV1;
            int32_t s2 = (acc2 * M_CONV1) >> SHIFT_CONV1;
            int32_t s3 = (acc3 * M_CONV1) >> SHIFT_CONV1;

            if (s0 < 0) s0 = 0; if (s0 > QMAX_A1) s0 = QMAX_A1;
            if (s1 < 0) s1 = 0; if (s1 > QMAX_A1) s1 = QMAX_A1;
            if (s2 < 0) s2 = 0; if (s2 > QMAX_A1) s2 = QMAX_A1;
            if (s3 < 0) s3 = 0; if (s3 > QMAX_A1) s3 = QMAX_A1;

            buf_a[(fb + 0) * 128 + t] = (int8_t)s0;
            buf_a[(fb + 1) * 128 + t] = (int8_t)s1;
            buf_a[(fb + 2) * 128 + t] = (int8_t)s2;
            buf_a[(fb + 3) * 128 + t] = (int8_t)s3;
        }

#elif CONV1_BITS == 4
        uint32_t w_in[8];
        for (int k = 0; k < 8; k++) {
            int idx = start_idx + k * 8;
            int8_t x[8];
            for (int i = 0; i < 8; i++) {
                int p = idx + i;
                x[i] = (p >= 0 && p < 1024) ? sample_input[p] : 0;
            }
            w_in[k] = pack8_int4(x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7]);
        }

        for (int fb = 0; fb < 16; fb += 4) {
            const uint32_t *w0 = (const uint32_t*)&w_conv1[(fb + 0) * 32];
            const uint32_t *w1 = (const uint32_t*)&w_conv1[(fb + 1) * 32];
            const uint32_t *w2 = (const uint32_t*)&w_conv1[(fb + 2) * 32];
            const uint32_t *w3 = (const uint32_t*)&w_conv1[(fb + 3) * 32];
            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (int k = 0; k < 8; k++) {
                uint32_t in_val = w_in[k];
                acc0 += dot_int4(in_val, w0[k]);
                acc1 += dot_int4(in_val, w1[k]);
                acc2 += dot_int4(in_val, w2[k]);
                acc3 += dot_int4(in_val, w3[k]);
            }

            int32_t s0 = (acc0 * M_CONV1) >> SHIFT_CONV1;
            int32_t s1 = (acc1 * M_CONV1) >> SHIFT_CONV1;
            int32_t s2 = (acc2 * M_CONV1) >> SHIFT_CONV1;
            int32_t s3 = (acc3 * M_CONV1) >> SHIFT_CONV1;

            if (s0 < 0) s0 = 0; if (s0 > QMAX_A1) s0 = QMAX_A1;
            if (s1 < 0) s1 = 0; if (s1 > QMAX_A1) s1 = QMAX_A1;
            if (s2 < 0) s2 = 0; if (s2 > QMAX_A1) s2 = QMAX_A1;
            if (s3 < 0) s3 = 0; if (s3 > QMAX_A1) s3 = QMAX_A1;

            buf_a[(fb + 0) * 128 + t] = (int8_t)s0;
            buf_a[(fb + 1) * 128 + t] = (int8_t)s1;
            buf_a[(fb + 2) * 128 + t] = (int8_t)s2;
            buf_a[(fb + 3) * 128 + t] = (int8_t)s3;
        }

#else // INT2
        uint32_t w_in[4];
        for (int k = 0; k < 4; k++) {
            int idx = start_idx + k * 16;
            uint32_t p = 0;
            for (int i = 0; i < 16; i++) {
                int p_idx = idx + i;
                int8_t x = (p_idx >= 0 && p_idx < 1024) ? sample_input[p_idx] : 0;
                p |= (((uint32_t)(x & 0x03)) << (i * 2));
            }
            w_in[k] = p;
        }

        for (int fb = 0; fb < 16; fb += 4) {
            const uint32_t *w0 = (const uint32_t*)&w_conv1[(fb + 0) * 16];
            const uint32_t *w1 = (const uint32_t*)&w_conv1[(fb + 1) * 16];
            const uint32_t *w2 = (const uint32_t*)&w_conv1[(fb + 2) * 16];
            const uint32_t *w3 = (const uint32_t*)&w_conv1[(fb + 3) * 16];
            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (int k = 0; k < 4; k++) {
                uint32_t in_val = w_in[k];
                acc0 += dot_int2(in_val, w0[k]);
                acc1 += dot_int2(in_val, w1[k]);
                acc2 += dot_int2(in_val, w2[k]);
                acc3 += dot_int2(in_val, w3[k]);
            }

            int32_t s0 = (acc0 * M_CONV1) >> SHIFT_CONV1;
            int32_t s1 = (acc1 * M_CONV1) >> SHIFT_CONV1;
            int32_t s2 = (acc2 * M_CONV1) >> SHIFT_CONV1;
            int32_t s3 = (acc3 * M_CONV1) >> SHIFT_CONV1;

            if (s0 < 0) s0 = 0; if (s0 > QMAX_A1) s0 = QMAX_A1;
            if (s1 < 0) s1 = 0; if (s1 > QMAX_A1) s1 = QMAX_A1;
            if (s2 < 0) s2 = 0; if (s2 > QMAX_A1) s2 = QMAX_A1;
            if (s3 < 0) s3 = 0; if (s3 > QMAX_A1) s3 = QMAX_A1;

            buf_a[(fb + 0) * 128 + t] = (int8_t)s0;
            buf_a[(fb + 1) * 128 + t] = (int8_t)s1;
            buf_a[(fb + 2) * 128 + t] = (int8_t)s2;
            buf_a[(fb + 3) * 128 + t] = (int8_t)s3;
        }
#endif
    }
    MARK_CONV1_END = 1;

    // -------------------------------------------------------------
    // Layer 2: Conv1D (32 filters x 16 in x 16 taps, stride 4, pad 6)
    // Input: buf_a[16][128], Output: buf_b[32][32]
    // Filter reuse: input packed once per timestep, reused over all 32 filters
    // Register unrolling: 4 filters per bundle (P4 schedule)
    // -------------------------------------------------------------
    for (int t = 0; t < 32; t++) {
        int start_idx = t * 4 - 6;

#if CONV2_BITS == 4
        uint32_t in_pack[16][2];
        for (int c = 0; c < 16; c++) {
            const int8_t *in_chan = &buf_a[c * 128];
            int8_t x[16];
            for (int i = 0; i < 16; i++) {
                int idx = start_idx + i;
                x[i] = (idx >= 0 && idx < 128) ? in_chan[idx] : 0;
            }
            in_pack[c][0] = pack8_int4(x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7]);
            in_pack[c][1] = pack8_int4(x[8], x[9], x[10], x[11], x[12], x[13], x[14], x[15]);
        }

        for (int fb = 0; fb < 32; fb += 4) {
            const uint32_t *w0 = (const uint32_t*)&w_conv2[(fb + 0) * 128];
            const uint32_t *w1 = (const uint32_t*)&w_conv2[(fb + 1) * 128];
            const uint32_t *w2 = (const uint32_t*)&w_conv2[(fb + 2) * 128];
            const uint32_t *w3 = (const uint32_t*)&w_conv2[(fb + 3) * 128];
            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (int c = 0; c < 16; c++) {
                uint32_t p0 = in_pack[c][0];
                uint32_t p1 = in_pack[c][1];
                acc0 += dot_int4(p0, w0[c*2 + 0]) + dot_int4(p1, w0[c*2 + 1]);
                acc1 += dot_int4(p0, w1[c*2 + 0]) + dot_int4(p1, w1[c*2 + 1]);
                acc2 += dot_int4(p0, w2[c*2 + 0]) + dot_int4(p1, w2[c*2 + 1]);
                acc3 += dot_int4(p0, w3[c*2 + 0]) + dot_int4(p1, w3[c*2 + 1]);
            }

            int32_t s0 = (acc0 * M_CONV2) >> SHIFT_CONV2;
            int32_t s1 = (acc1 * M_CONV2) >> SHIFT_CONV2;
            int32_t s2 = (acc2 * M_CONV2) >> SHIFT_CONV2;
            int32_t s3 = (acc3 * M_CONV2) >> SHIFT_CONV2;

            if (s0 < 0) s0 = 0; if (s0 > QMAX_A2) s0 = QMAX_A2;
            if (s1 < 0) s1 = 0; if (s1 > QMAX_A2) s1 = QMAX_A2;
            if (s2 < 0) s2 = 0; if (s2 > QMAX_A2) s2 = QMAX_A2;
            if (s3 < 0) s3 = 0; if (s3 > QMAX_A2) s3 = QMAX_A2;

            buf_b[(fb + 0) * 32 + t] = (int8_t)s0;
            buf_b[(fb + 1) * 32 + t] = (int8_t)s1;
            buf_b[(fb + 2) * 32 + t] = (int8_t)s2;
            buf_b[(fb + 3) * 32 + t] = (int8_t)s3;
        }

#elif CONV2_BITS == 8
        uint32_t in_pack[16][4];
        for (int c = 0; c < 16; c++) {
            const int8_t *in_chan = &buf_a[c * 128];
            int8_t x[16];
            for (int i = 0; i < 16; i++) {
                int idx = start_idx + i;
                x[i] = (idx >= 0 && idx < 128) ? in_chan[idx] : 0;
            }
            in_pack[c][0] = pack4_int8(x[0], x[1], x[2], x[3]);
            in_pack[c][1] = pack4_int8(x[4], x[5], x[6], x[7]);
            in_pack[c][2] = pack4_int8(x[8], x[9], x[10], x[11]);
            in_pack[c][3] = pack4_int8(x[12], x[13], x[14], x[15]);
        }

        for (int fb = 0; fb < 32; fb += 4) {
            const uint32_t *w0 = (const uint32_t*)&w_conv2[(fb + 0) * 256];
            const uint32_t *w1 = (const uint32_t*)&w_conv2[(fb + 1) * 256];
            const uint32_t *w2 = (const uint32_t*)&w_conv2[(fb + 2) * 256];
            const uint32_t *w3 = (const uint32_t*)&w_conv2[(fb + 3) * 256];
            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (int c = 0; c < 16; c++) {
                for (int p = 0; p < 4; p++) {
                    uint32_t pw = in_pack[c][p];
                    acc0 += dot_int8(pw, w0[c*4 + p]);
                    acc1 += dot_int8(pw, w1[c*4 + p]);
                    acc2 += dot_int8(pw, w2[c*4 + p]);
                    acc3 += dot_int8(pw, w3[c*4 + p]);
                }
            }

            int32_t s0 = (acc0 * M_CONV2) >> SHIFT_CONV2;
            int32_t s1 = (acc1 * M_CONV2) >> SHIFT_CONV2;
            int32_t s2 = (acc2 * M_CONV2) >> SHIFT_CONV2;
            int32_t s3 = (acc3 * M_CONV2) >> SHIFT_CONV2;

            if (s0 < 0) s0 = 0; if (s0 > QMAX_A2) s0 = QMAX_A2;
            if (s1 < 0) s1 = 0; if (s1 > QMAX_A2) s1 = QMAX_A2;
            if (s2 < 0) s2 = 0; if (s2 > QMAX_A2) s2 = QMAX_A2;
            if (s3 < 0) s3 = 0; if (s3 > QMAX_A2) s3 = QMAX_A2;

            buf_b[(fb + 0) * 32 + t] = (int8_t)s0;
            buf_b[(fb + 1) * 32 + t] = (int8_t)s1;
            buf_b[(fb + 2) * 32 + t] = (int8_t)s2;
            buf_b[(fb + 3) * 32 + t] = (int8_t)s3;
        }

#else // INT2
        uint32_t in_pack[16];
        for (int c = 0; c < 16; c++) {
            const int8_t *in_chan = &buf_a[c * 128];
            uint32_t p = 0;
            for (int i = 0; i < 16; i++) {
                int idx = start_idx + i;
                int8_t x = (idx >= 0 && idx < 128) ? in_chan[idx] : 0;
                p |= (((uint32_t)(x & 0x03)) << (i * 2));
            }
            in_pack[c] = p;
        }

        for (int fb = 0; fb < 32; fb += 4) {
            const uint32_t *w0 = (const uint32_t*)&w_conv2[(fb + 0) * 64];
            const uint32_t *w1 = (const uint32_t*)&w_conv2[(fb + 1) * 64];
            const uint32_t *w2 = (const uint32_t*)&w_conv2[(fb + 2) * 64];
            const uint32_t *w3 = (const uint32_t*)&w_conv2[(fb + 3) * 64];
            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (int c = 0; c < 16; c++) {
                uint32_t pw = in_pack[c];
                acc0 += dot_int2(pw, w0[c]);
                acc1 += dot_int2(pw, w1[c]);
                acc2 += dot_int2(pw, w2[c]);
                acc3 += dot_int2(pw, w3[c]);
            }

            int32_t s0 = (acc0 * M_CONV2) >> SHIFT_CONV2;
            int32_t s1 = (acc1 * M_CONV2) >> SHIFT_CONV2;
            int32_t s2 = (acc2 * M_CONV2) >> SHIFT_CONV2;
            int32_t s3 = (acc3 * M_CONV2) >> SHIFT_CONV2;

            if (s0 < 0) s0 = 0; if (s0 > QMAX_A2) s0 = QMAX_A2;
            if (s1 < 0) s1 = 0; if (s1 > QMAX_A2) s1 = QMAX_A2;
            if (s2 < 0) s2 = 0; if (s2 > QMAX_A2) s2 = QMAX_A2;
            if (s3 < 0) s3 = 0; if (s3 > QMAX_A2) s3 = QMAX_A2;

            buf_b[(fb + 0) * 32 + t] = (int8_t)s0;
            buf_b[(fb + 1) * 32 + t] = (int8_t)s1;
            buf_b[(fb + 2) * 32 + t] = (int8_t)s2;
            buf_b[(fb + 3) * 32 + t] = (int8_t)s3;
        }
#endif
    }
    MARK_CONV2_END = 1;

    // -------------------------------------------------------------
    // Layer 3: Conv1D (64 filters x 32 in x 3 taps, stride 2, pad 1)
    // Input: buf_b[32][32], Output: buf_a[64][16] (reuse buf_a)
    // 32 channels * 3 taps = 96 input values per timestep
    // Packed into 12 words (INT4), 24 words (INT8), or 6 words (INT2)
    // Filter reuse: input packed once per timestep, reused across 64 filters
    // Register unrolling: 4 filters per bundle (P4 schedule)
    // -------------------------------------------------------------
    for (int t = 0; t < 16; t++) {
        int start_idx = t * 2 - 1;

        // Gather 96 scalar inputs across all 32 channels and 3 taps
        int8_t patch[96];
        for (int c = 0; c < 32; c++) {
            const int8_t *in_chan = &buf_b[c * 32];
            int8_t x0 = (start_idx + 0 >= 0 && start_idx + 0 < 32) ? in_chan[start_idx + 0] : 0;
            int8_t x1 = (start_idx + 1 >= 0 && start_idx + 1 < 32) ? in_chan[start_idx + 1] : 0;
            int8_t x2 = (start_idx + 2 >= 0 && start_idx + 2 < 32) ? in_chan[start_idx + 2] : 0;
            patch[c * 3 + 0] = x0;
            patch[c * 3 + 1] = x1;
            patch[c * 3 + 2] = x2;
        }

#if CONV3_BITS == 4
        // 96 inputs packed into 12 32-bit words (8 signed 4-bit nibbles each)
        uint32_t patch_words[12];
        for (int w = 0; w < 12; w++) {
            patch_words[w] = pack8_int4(patch[w*8+0], patch[w*8+1], patch[w*8+2], patch[w*8+3],
                                        patch[w*8+4], patch[w*8+5], patch[w*8+6], patch[w*8+7]);
        }

        for (int fb = 0; fb < 64; fb += 4) {
            const uint32_t *w0 = (const uint32_t*)&w_conv3[(fb + 0) * 48];
            const uint32_t *w1 = (const uint32_t*)&w_conv3[(fb + 1) * 48];
            const uint32_t *w2 = (const uint32_t*)&w_conv3[(fb + 2) * 48];
            const uint32_t *w3 = (const uint32_t*)&w_conv3[(fb + 3) * 48];
            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (int w = 0; w < 12; w++) {
                uint32_t pw = patch_words[w];
                acc0 += dot_int4(pw, w0[w]);
                acc1 += dot_int4(pw, w1[w]);
                acc2 += dot_int4(pw, w2[w]);
                acc3 += dot_int4(pw, w3[w]);
            }

            int32_t s0 = (acc0 * M_CONV3) >> SHIFT_CONV3;
            int32_t s1 = (acc1 * M_CONV3) >> SHIFT_CONV3;
            int32_t s2 = (acc2 * M_CONV3) >> SHIFT_CONV3;
            int32_t s3 = (acc3 * M_CONV3) >> SHIFT_CONV3;

            if (s0 < 0) s0 = 0; if (s0 > QMAX_A3) s0 = QMAX_A3;
            if (s1 < 0) s1 = 0; if (s1 > QMAX_A3) s1 = QMAX_A3;
            if (s2 < 0) s2 = 0; if (s2 > QMAX_A3) s2 = QMAX_A3;
            if (s3 < 0) s3 = 0; if (s3 > QMAX_A3) s3 = QMAX_A3;

            buf_a[(fb + 0) * 16 + t] = (int8_t)s0;
            buf_a[(fb + 1) * 16 + t] = (int8_t)s1;
            buf_a[(fb + 2) * 16 + t] = (int8_t)s2;
            buf_a[(fb + 3) * 16 + t] = (int8_t)s3;
        }

#elif CONV3_BITS == 8
        // 96 inputs packed into 24 32-bit words (4 signed 8-bit bytes each)
        uint32_t patch_words[24];
        for (int w = 0; w < 24; w++) {
            patch_words[w] = pack4_int8(patch[w*4+0], patch[w*4+1], patch[w*4+2], patch[w*4+3]);
        }

        for (int fb = 0; fb < 64; fb += 4) {
            const uint32_t *w0 = (const uint32_t*)&w_conv3[(fb + 0) * 96];
            const uint32_t *w1 = (const uint32_t*)&w_conv3[(fb + 1) * 96];
            const uint32_t *w2 = (const uint32_t*)&w_conv3[(fb + 2) * 96];
            const uint32_t *w3 = (const uint32_t*)&w_conv3[(fb + 3) * 96];
            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (int w = 0; w < 24; w++) {
                uint32_t pw = patch_words[w];
                acc0 += dot_int8(pw, w0[w]);
                acc1 += dot_int8(pw, w1[w]);
                acc2 += dot_int8(pw, w2[w]);
                acc3 += dot_int8(pw, w3[w]);
            }

            int32_t s0 = (acc0 * M_CONV3) >> SHIFT_CONV3;
            int32_t s1 = (acc1 * M_CONV3) >> SHIFT_CONV3;
            int32_t s2 = (acc2 * M_CONV3) >> SHIFT_CONV3;
            int32_t s3 = (acc3 * M_CONV3) >> SHIFT_CONV3;

            if (s0 < 0) s0 = 0; if (s0 > QMAX_A3) s0 = QMAX_A3;
            if (s1 < 0) s1 = 0; if (s1 > QMAX_A3) s1 = QMAX_A3;
            if (s2 < 0) s2 = 0; if (s2 > QMAX_A3) s2 = QMAX_A3;
            if (s3 < 0) s3 = 0; if (s3 > QMAX_A3) s3 = QMAX_A3;

            buf_a[(fb + 0) * 16 + t] = (int8_t)s0;
            buf_a[(fb + 1) * 16 + t] = (int8_t)s1;
            buf_a[(fb + 2) * 16 + t] = (int8_t)s2;
            buf_a[(fb + 3) * 16 + t] = (int8_t)s3;
        }

#else // INT2
        // 96 inputs packed into 6 32-bit words (16 signed 2-bit values each)
        uint32_t patch_words[6];
        for (int w = 0; w < 6; w++) {
            uint32_t p = 0;
            for (int i = 0; i < 16; i++) {
                p |= (((uint32_t)(patch[w * 16 + i] & 0x03)) << (i * 2));
            }
            patch_words[w] = p;
        }

        for (int fb = 0; fb < 64; fb += 4) {
            const uint32_t *w0 = (const uint32_t*)&w_conv3[(fb + 0) * 24];
            const uint32_t *w1 = (const uint32_t*)&w_conv3[(fb + 1) * 24];
            const uint32_t *w2 = (const uint32_t*)&w_conv3[(fb + 2) * 24];
            const uint32_t *w3 = (const uint32_t*)&w_conv3[(fb + 3) * 24];
            int32_t acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

            for (int w = 0; w < 6; w++) {
                uint32_t pw = patch_words[w];
                acc0 += dot_int2(pw, w0[w]);
                acc1 += dot_int2(pw, w1[w]);
                acc2 += dot_int2(pw, w2[w]);
                acc3 += dot_int2(pw, w3[w]);
            }

            int32_t s0 = (acc0 * M_CONV3) >> SHIFT_CONV3;
            int32_t s1 = (acc1 * M_CONV3) >> SHIFT_CONV3;
            int32_t s2 = (acc2 * M_CONV3) >> SHIFT_CONV3;
            int32_t s3 = (acc3 * M_CONV3) >> SHIFT_CONV3;

            if (s0 < 0) s0 = 0; if (s0 > QMAX_A3) s0 = QMAX_A3;
            if (s1 < 0) s1 = 0; if (s1 > QMAX_A3) s1 = QMAX_A3;
            if (s2 < 0) s2 = 0; if (s2 > QMAX_A3) s2 = QMAX_A3;
            if (s3 < 0) s3 = 0; if (s3 > QMAX_A3) s3 = QMAX_A3;

            buf_a[(fb + 0) * 16 + t] = (int8_t)s0;
            buf_a[(fb + 1) * 16 + t] = (int8_t)s1;
            buf_a[(fb + 2) * 16 + t] = (int8_t)s2;
            buf_a[(fb + 3) * 16 + t] = (int8_t)s3;
        }
#endif
    }
    MARK_CONV3_END = 1;

    // -------------------------------------------------------------
    // Global Average Pooling (GAP across 16 time steps)
    // -------------------------------------------------------------
    for (int f = 0; f < 64; f++) {
        int32_t sum = 0;
        for (int t = 0; t < 16; t++) {
            sum += buf_a[f * 16 + t];
        }
        gap[f] = sum >> 4; // exact division by 16
    }

    // -------------------------------------------------------------
    // Fully Connected Classifier (4 classes x 64 inputs)
    // -------------------------------------------------------------
    int32_t max_logit = -2147483647;
    int best_class = 0;

#if FC_BITS == 8
    uint32_t gap_pack[16];
    for (int c = 0; c < 16; c++) {
        gap_pack[c] = pack4_int8((int8_t)gap[c*4+0], (int8_t)gap[c*4+1], (int8_t)gap[c*4+2], (int8_t)gap[c*4+3]);
    }
    for (int k = 0; k < 4; k++) {
        const uint32_t *w_row = (const uint32_t*)&w_fc[k * 64];
        int32_t acc = 0;
        for (int c = 0; c < 16; c++) {
            acc += dot_int8(gap_pack[c], w_row[c]);
        }
        logits[k] = acc;
        if (acc > max_logit) {
            max_logit = acc;
            best_class = k;
        }
    }
#elif FC_BITS == 4
    uint32_t gap_pack[8];
    for (int c = 0; c < 8; c++) {
        gap_pack[c] = pack8_int4((int8_t)gap[c*8+0], (int8_t)gap[c*8+1], (int8_t)gap[c*8+2], (int8_t)gap[c*8+3],
                                 (int8_t)gap[c*8+4], (int8_t)gap[c*8+5], (int8_t)gap[c*8+6], (int8_t)gap[c*8+7]);
    }
    for (int k = 0; k < 4; k++) {
        const uint32_t *w_row = (const uint32_t*)&w_fc[k * 32];
        int32_t acc = 0;
        for (int c = 0; c < 8; c++) {
            acc += dot_int4(gap_pack[c], w_row[c]);
        }
        logits[k] = acc;
        if (acc > max_logit) {
            max_logit = acc;
            best_class = k;
        }
    }
#else // INT2
    uint32_t gap_pack[4];
    for (int c = 0; c < 4; c++) {
        uint32_t p = 0;
        for (int i = 0; i < 16; i++) {
            p |= (((uint32_t)(gap[c*16 + i] & 0x03)) << (i * 2));
        }
        gap_pack[c] = p;
    }
    for (int k = 0; k < 4; k++) {
        const uint32_t *w_row = (const uint32_t*)&w_fc[k * 16];
        int32_t acc = 0;
        for (int c = 0; c < 4; c++) {
            acc += dot_int2(gap_pack[c], w_row[c]);
        }
        logits[k] = acc;
        if (acc > max_logit) {
            max_logit = acc;
            best_class = k;
        }
    }
#endif

    return best_class;
}

// Function to measure stack watermark (highest memory used downwards from 0x4000)
static uint32_t measure_stack_usage(void) {
    uint32_t *canary_base = (uint32_t*)0x00003A00;

    // First verify hard canary at 0x3A00
    if (*canary_base != 0xCAFEBABE) {
        CANARY_ERROR = 0xDEADBEEF; // Signal hard failure
        return 0xFFFFFFFF;
    }

    // Scan upwards from 0x3A04 to 0x3FF8 looking for lowest modified word
    uint32_t *ptr = (uint32_t*)0x00003A04;
    while (ptr < (uint32_t*)0x00003FF8) {
        if (*ptr != 0xA5A5A5A5) {
            uint32_t lowest_addr = (uint32_t)ptr;
            uint32_t stack_depth = 0x00004000 - lowest_addr;
            return stack_depth;
        }
        ptr++;
    }
    return 64; // minimal stack
}

int main(void) {
    // Single-Sample Integer Inference (Sample 0: Normal baseline bearing)
    MARK_INFER_START = 0;
    int pred = run_inference_single_sample(test_inputs[0]);
    MARK_INFER_END = 0;
    RESULT_PRED_CLASS = pred;

    // Measure peak stack depth
    uint32_t peak_stack = measure_stack_usage();
    STACK_HIGH_WATER = peak_stack;

    // Mark inference run done
    MARK_DONE = 0xC0DEC0DE;

    return 0;
}
