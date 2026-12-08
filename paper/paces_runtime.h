/**
 * @file paces_runtime.h
 * @brief PACES (Precision-Aware Compiler/Energy Selection) C Runtime Library
 * @version 1.0.0
 * @date 2026-11-08
 * 
 * Drop-in bare-metal RISC-V runtime header for sub-byte SIMD acceleration,
 * fixed-scale integer dyadic inference, stack canary safety, and
 * analytical break-even energy prediction.
 * 
 * Target: PicoRV32 RV32IMC + PCPI Sub-Byte Vector Accelerator
 * (INT2: custom0, INT4: custom1, INT8: custom2)
 */

#ifndef PACES_RUNTIME_H
#define PACES_RUNTIME_H

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

/* ========================================================================== */
/* 1. PCPI CUSTOM INSTRUCTION MACROS                                         */
/* ========================================================================== */

/**
 * @brief INT8 packed dot-product (4 signed 8x8 MAC lanes per word).
 * Instruction format: custom2 (funct3 = 0x2, opcode = 0x0B)
 */
static inline __attribute__((always_inline)) int32_t paces_dot_int8(uint32_t rs1, uint32_t rs2) {
    int32_t rd;
    asm volatile (
        ".insn r 0x0B, 0x2, 0x00, %0, %1, %2"
        : "=r"(rd)
        : "r"(rs1), "r"(rs2)
    );
    return rd;
}

/**
 * @brief INT4 packed dot-product (8 signed 4x4 MAC lanes per word).
 * Instruction format: custom1 (funct3 = 0x1, opcode = 0x0B)
 */
static inline __attribute__((always_inline)) int32_t paces_dot_int4(uint32_t rs1, uint32_t rs2) {
    int32_t rd;
    asm volatile (
        ".insn r 0x0B, 0x1, 0x00, %0, %1, %2"
        : "=r"(rd)
        : "r"(rs1), "r"(rs2)
    );
    return rd;
}

/**
 * @brief INT2 packed dot-product (16 signed 2x2 MAC lanes per word).
 * Instruction format: custom0 (funct3 = 0x0, opcode = 0x0B)
 */
static inline __attribute__((always_inline)) int32_t paces_dot_int2(uint32_t rs1, uint32_t rs2) {
    int32_t rd;
    asm volatile (
        ".insn r 0x0B, 0x0, 0x00, %0, %1, %2"
        : "=r"(rd)
        : "r"(rs1), "r"(rs2)
    );
    return rd;
}

/* ========================================================================== */
/* 2. OPERAND PACKING PRIMITIVES                                             */
/* ========================================================================== */

/**
 * @brief Pack four 8-bit signed bytes into a 32-bit register word.
 */
static inline __attribute__((always_inline)) uint32_t paces_pack_int8(
    int8_t a0, int8_t a1, int8_t a2, int8_t a3
) {
    return ((uint32_t)(uint8_t)a0) |
           (((uint32_t)(uint8_t)a1) << 8) |
           (((uint32_t)(uint8_t)a2) << 16) |
           (((uint32_t)(uint8_t)a3) << 24);
}

/**
 * @brief Pack eight 4-bit signed nibbles into a 32-bit register word.
 */
static inline __attribute__((always_inline)) uint32_t paces_pack_int4(const int8_t *src) {
    uint32_t word = 0;
    for (int i = 0; i < 8; i++) {
        word |= ((uint32_t)((uint8_t)src[i] & 0x0F)) << (i * 4);
    }
    return word;
}

/**
 * @brief Pack sixteen 2-bit signed crumbs into a 32-bit register word.
 */
static inline __attribute__((always_inline)) uint32_t paces_pack_int2(const int8_t *src) {
    uint32_t word = 0;
    for (int i = 0; i < 16; i++) {
        word |= ((uint32_t)((uint8_t)src[i] & 0x03)) << (i * 2);
    }
    return word;
}

/* ========================================================================== */
/* 3. FIXED-POINT DYADIC REQUANTIZATION                                      */
/* ========================================================================== */

/**
 * @brief Saturated fixed-point dyadic scaling and requantization.
 * Evaluates: clip((acc * mult) >> shift, min_val, max_val)
 */
static inline __attribute__((always_inline)) int8_t paces_requantize(
    int32_t acc, int32_t mult, int32_t shift, int8_t min_val, int8_t max_val
) {
    int64_t scaled = (int64_t)acc * mult;
    int32_t res = (int32_t)(scaled >> shift);
    if (res < min_val) res = min_val;
    if (res > max_val) res = max_val;
    return (int8_t)res;
}

/* ========================================================================== */
/* 4. PHYSICAL STACK CANARY SECURITY PRIMITIVES                              */
/* ========================================================================== */

#define PACES_CANARY_MAGIC 0xCAFEBABE

extern uint32_t _stack_canary;

static inline void paces_canary_init(void) {
    _stack_canary = PACES_CANARY_MAGIC;
}

static inline bool paces_canary_is_valid(void) {
    return (_stack_canary == PACES_CANARY_MAGIC);
}

/* ========================================================================== */
/* 5. PACES ANALYTICAL DECISION-THEORETIC PREDICTOR                          */
/* ========================================================================== */

typedef struct {
    uint32_t cycles;
    float logic_energy_uj;
    float sram_energy_uj;
    float total_energy_uj;
    bool fits_16k_sram;
} paces_prediction_t;

/**
 * @brief Predict execution cycles and physical energy for a convolution layer.
 * 
 * @param K Reduction length (Cin * Kw)
 * @param N_filters Output filter count
 * @param precision Bits per weight (2, 4, or 8)
 * @param is_reuse True if input patch is packed once and reused across filters
 * @param is_p4 True if compiler register pressure (P4) applies
 * @return paces_prediction_t Predicted cycles, logic energy, and SRAM energy
 */
static inline paces_prediction_t paces_predict_layer(
    uint32_t K, uint32_t N_filters, uint32_t precision, bool is_reuse, bool is_p4
) {
    paces_prediction_t pred;
    uint32_t lanes = (precision == 2) ? 16 : (precision == 4 ? 8 : 4);
    uint32_t words_per_patch = (K + lanes - 1) / lanes;
    
    // Preparation/packing cycles per word
    uint32_t pack_cycles_per_word = (precision == 2) ? 38 : (precision == 4 ? 22 : 10);
    uint32_t dot_cycles_per_call = 14; // PCPI issue + decode overhead

    uint32_t total_pack_cycles = words_per_patch * pack_cycles_per_word;
    if (!is_reuse) {
        total_pack_cycles *= N_filters;
    }
    
    uint32_t total_compute_cycles = N_filters * words_per_patch * dot_cycles_per_call;
    uint32_t spill_cycles = 0;
    if (is_p4 && precision == 4 && !is_reuse) {
        spill_cycles = words_per_patch * 18; // Register spills under P4
    }

    pred.cycles = total_pack_cycles + total_compute_cycles + spill_cycles;

    // Power model calibrated to OpenROAD ASAP7 7nm FinFET
    float power_mw = 0.768f;
    if (is_p4 && precision == 4 && !is_reuse) {
        power_mw = 0.961f; // Memory bus switching surge
    } else if (precision == 8) {
        power_mw = 0.765f;
    }

    pred.logic_energy_uj = (pred.cycles * power_mw * 10.0f) / 1000000.0f;
    pred.sram_energy_uj = (pred.cycles * 0.9f * 1.25f) / 1000000.0f;
    pred.total_energy_uj = pred.logic_energy_uj + pred.sram_energy_uj;
    pred.fits_16k_sram = true; // Determined by network total memory

    return pred;
}

#ifdef __cplusplus
}
#endif

#endif /* PACES_RUNTIME_H */
