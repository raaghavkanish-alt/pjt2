.section .reset_vec, "ax"
.global _reset
_reset:
    j _start

.section .text.start, "ax"
.global _start
.global get_sp

_start:
    /* Set stack pointer to top of 16 KiB SRAM */
    li sp, 0x00004000

    /* Initialize stack region (0x3A00 to 0x3FF8) with watermark pattern 0xA5A5A5A5 */
    li t0, 0x00003A00
    li t1, 0x00003FF8
    li t2, 0xA5A5A5A5

init_stack_loop:
    sw t2, 0(t0)
    addi t0, t0, 4
    blt t0, t1, init_stack_loop

    /* Set hard stack canary at 0x3A00 */
    li t0, 0x00003A00
    li t2, 0xCAFEBABE
    sw t2, 0(t0)

    /* Call C main entry point */
    call main

    /* After main returns, check stack canary integrity */
    li t0, 0x00003A00
    lw t1, 0(t0)
    li t2, 0xCAFEBABE
    bne t1, t2, canary_fail

canary_pass:
    j canary_pass

canary_fail:
    /* Signal canary corruption to testbench via MMIO 0x0001FF24 */
    li t3, 0x0001FF24
    li t4, 0xDEADDEAD
    sw t4, 0(t3)
1:
    j 1b

get_sp:
    mv a0, sp
    ret
