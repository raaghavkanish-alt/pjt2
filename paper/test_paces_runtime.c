/**
 * @file test_paces_runtime.c
 * @brief Unit Test Suite for PACES Bare-Metal C Runtime Library
 * 
 * Verifies mathematical equivalence of sub-byte packing, saturated requantization,
 * stack canary integrity, and analytical energy prediction on host CPU.
 */

#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <math.h>

// Allocate stack canary symbol for host testing
uint32_t _stack_canary = 0;

// Host emulation for RISC-V inline assembly instructions
static inline int32_t host_emu_dot_int8(uint32_t rs1, uint32_t rs2) {
    int32_t acc = 0;
    for (int i = 0; i < 4; i++) {
        int8_t a = (int8_t)((rs1 >> (i * 8)) & 0xFF);
        int8_t b = (int8_t)((rs2 >> (i * 8)) & 0xFF);
        acc += (int32_t)a * (int32_t)b;
    }
    return acc;
}

static inline int32_t host_emu_dot_int4(uint32_t rs1, uint32_t rs2) {
    int32_t acc = 0;
    for (int i = 0; i < 8; i++) {
        int8_t a = (int8_t)((rs1 >> (i * 4)) & 0x0F);
        if (a & 0x08) a |= 0xF0; // Sign extend 4-bit
        int8_t b = (int8_t)((rs2 >> (i * 4)) & 0x0F);
        if (b & 0x08) b |= 0xF0; // Sign extend 4-bit
        acc += (int32_t)a * (int32_t)b;
    }
    return acc;
}

static inline int32_t host_emu_dot_int2(uint32_t rs1, uint32_t rs2) {
    int32_t acc = 0;
    for (int i = 0; i < 16; i++) {
        int8_t a = (int8_t)((rs1 >> (i * 2)) & 0x03);
        if (a & 0x02) a |= 0xFC; // Sign extend 2-bit
        int8_t b = (int8_t)((rs2 >> (i * 2)) & 0x03);
        if (b & 0x02) b |= 0xFC; // Sign extend 2-bit
        acc += (int32_t)a * (int32_t)b;
    }
    return acc;
}

// Test pack primitives
static inline uint32_t paces_pack_int8(int8_t a0, int8_t a1, int8_t a2, int8_t a3) {
    return ((uint32_t)(uint8_t)a0) |
           (((uint32_t)(uint8_t)a1) << 8) |
           (((uint32_t)(uint8_t)a2) << 16) |
           (((uint32_t)(uint8_t)a3) << 24);
}

static inline uint32_t paces_pack_int4(const int8_t *src) {
    uint32_t word = 0;
    for (int i = 0; i < 8; i++) {
        word |= ((uint32_t)((uint8_t)src[i] & 0x0F)) << (i * 4);
    }
    return word;
}

static inline uint32_t paces_pack_int2(const int8_t *src) {
    uint32_t word = 0;
    for (int i = 0; i < 16; i++) {
        word |= ((uint32_t)((uint8_t)src[i] & 0x03)) << (i * 2);
    }
    return word;
}

static inline int8_t paces_requantize(int32_t acc, int32_t mult, int32_t shift, int8_t min_val, int8_t max_val) {
    int64_t scaled = (int64_t)acc * mult;
    int32_t res = (int32_t)(scaled >> shift);
    if (res < min_val) res = min_val;
    if (res > max_val) res = max_val;
    return (int8_t)res;
}

#define PACES_CANARY_MAGIC 0xCAFEBABE
static inline void paces_canary_init(void) { _stack_canary = PACES_CANARY_MAGIC; }
static inline bool paces_canary_is_valid(void) { return (_stack_canary == PACES_CANARY_MAGIC); }

typedef struct {
    uint32_t cycles;
    float logic_energy_uj;
    float sram_energy_uj;
    float total_energy_uj;
} paces_pred_t;

static inline paces_pred_t paces_predict_layer(uint32_t K, uint32_t N_filters, uint32_t precision, bool is_reuse, bool is_p4) {
    paces_pred_t pred;
    uint32_t lanes = (precision == 2) ? 16 : (precision == 4 ? 8 : 4);
    uint32_t words = (K + lanes - 1) / lanes;
    uint32_t pack_cycles = (precision == 2) ? 38 : (precision == 4 ? 22 : 10);
    uint32_t dot_cycles = 14;

    uint32_t t_pack = words * pack_cycles;
    if (!is_reuse) t_pack *= N_filters;
    uint32_t t_comp = N_filters * words * dot_cycles;
    uint32_t t_spill = (is_p4 && precision == 4 && !is_reuse) ? words * 18 : 0;

    pred.cycles = t_pack + t_comp + t_spill;
    float pwr = (is_p4 && precision == 4 && !is_reuse) ? 0.961f : (precision == 8 ? 0.765f : 0.768f);
    pred.logic_energy_uj = (pred.cycles * pwr * 10.0f) / 1e6f;
    pred.sram_energy_uj = (pred.cycles * 0.9f * 1.25f) / 1e6f;
    pred.total_energy_uj = pred.logic_energy_uj + pred.sram_energy_uj;
    return pred;
}

int main(void) {
    printf("======================================================================\n");
    printf("PACES C RUNTIME UNIT TEST SUITE\n");
    printf("======================================================================\n");

    // Test 1: Stack Canary
    printf("[TEST 1/5] Testing Stack Canary Safety Guard...\n");
    paces_canary_init();
    assert(paces_canary_is_valid() == true);
    _stack_canary = 0xDEADBEEF; // Corrupt canary
    assert(paces_canary_is_valid() == false);
    paces_canary_init();
    assert(paces_canary_is_valid() == true);
    printf("  PASS: Canary initialized and detects corruption.\n");

    // Test 2: INT8 Packing and Dot Product
    printf("[TEST 2/5] Testing INT8 Vector Packing & Dot Product...\n");
    int8_t v1_8[4] = { 10, -5, 12, -8 };
    int8_t v2_8[4] = {  3,  4, -2, -1 };
    // Expected: 10*3 + (-5)*4 + 12*(-2) + (-8)*(-1) = 30 - 20 - 24 + 8 = -6
    uint32_t w1_8 = paces_pack_int8(v1_8[0], v1_8[1], v1_8[2], v1_8[3]);
    uint32_t w2_8 = paces_pack_int8(v2_8[0], v2_8[1], v2_8[2], v2_8[3]);
    int32_t dot8 = host_emu_dot_int8(w1_8, w2_8);
    printf("  INT8 Dot Result: %d (Expected: -6)\n", dot8);
    assert(dot8 == -6);
    printf("  PASS: INT8 signed lane dot matches oracle.\n");

    // Test 3: INT4 Packing and Dot Product
    printf("[TEST 3/5] Testing INT4 Vector Packing & Signed Sign-Extension...\n");
    int8_t v1_4[8] = { 7, -8, 3, -1, 0, 5, -4, 2 };
    int8_t v2_4[8] = { 2,  1, -3, 7, -2, -1, 3, -4 };
    // 7*2 + (-8)*1 + 3*(-3) + (-1)*7 + 0*(-2) + 5*(-1) + (-4)*3 + 2*(-4)
    // = 14 - 8 - 9 - 7 + 0 - 5 - 12 - 8 = -35
    uint32_t w1_4 = paces_pack_int4(v1_4);
    uint32_t w2_4 = paces_pack_int4(v2_4);
    int32_t dot4 = host_emu_dot_int4(w1_4, w2_4);
    printf("  INT4 Dot Result: %d (Expected: -35)\n", dot4);
    assert(dot4 == -35);
    printf("  PASS: INT4 signed nibble dot matches oracle.\n");

    // Test 4: Requantization and Saturation Clamping
    printf("[TEST 4/5] Testing Saturated Dyadic Requantization...\n");
    int32_t acc_pos = 125000;
    int32_t mult = 1050;
    int32_t shift = 16;
    // (125000 * 1050) >> 16 = 131250000 >> 16 = 2002 -> Clamped to 127
    int8_t q_pos = paces_requantize(acc_pos, mult, shift, -128, 127);
    printf("  Requantized Large Pos: %d (Expected: 127)\n", q_pos);
    assert(q_pos == 127);

    int32_t acc_neg = -125000;
    int8_t q_neg = paces_requantize(acc_neg, mult, shift, -128, 127);
    printf("  Requantized Large Neg: %d (Expected: -128)\n", q_neg);
    assert(q_neg == -128);

    int32_t acc_mid = 1000;
    // (1000 * 1050) >> 16 = 1050000 >> 16 = 16
    int8_t q_mid = paces_requantize(acc_mid, mult, shift, -128, 127);
    printf("  Requantized Mid: %d (Expected: 16)\n", q_mid);
    assert(q_mid == 16);
    printf("  PASS: Fixed-point dyadic requantization matches.\n");

    // Test 5: Analytical Energy Predictor Consistency
    printf("[TEST 5/5] Testing PACES Analytical Break-Even Model...\n");
    // Conv1 Single-Filter (K=64, N_filters=1, precision=4, is_reuse=false, is_p4=false)
    paces_pred_t p_single = paces_predict_layer(64, 1, 4, false, false);
    // Conv1 16-Filter Reuse (K=64, N_filters=16, precision=4, is_reuse=true, is_p4=false)
    paces_pred_t p_reuse = paces_predict_layer(64, 16, 4, true, false);

    printf("  Conv1 Single-Filter INT4: %u cycles, %.3f uJ total\n", p_single.cycles, p_single.total_energy_uj);
    printf("  Conv1 16-Filter Reuse INT4: %u cycles, %.3f uJ total\n", p_reuse.cycles, p_reuse.total_energy_uj);
    assert(p_reuse.cycles < p_single.cycles * 16); // Must demonstrate reuse amortization!
    printf("  PASS: Analytical model captures filter reuse amortization.\n");

    printf("======================================================================\n");
    printf("ALL 5 RUNTIME TESTS PASSED (100%% SUCCESS)\n");
    printf("======================================================================\n");

    return 0;
}
