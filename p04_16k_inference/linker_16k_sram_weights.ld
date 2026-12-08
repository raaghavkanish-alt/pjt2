ENTRY(_reset)

MEMORY
{
    /* Physical 16 KiB SRAM: 0x00000000 to 0x00004000 */
    RAM   (rwx) : ORIGIN = 0x00000000, LENGTH = 16K

    /* Read-Only Flash / Code: 0x00010000 to 0x00020000 (64 KiB) */
    FLASH (rx)  : ORIGIN = 0x00010000, LENGTH = 64K
}

SECTIONS
{
    /* Reset vector at 0x00000000 (4 bytes) */
    .reset_vec 0x00000000 : {
        KEEP(*(.reset_vec))
    } > RAM

    /* Firmware code and test vectors in Flash */
    .text : {
        KEEP(*(.text.start))
        *(.text*)
    } > FLASH

    .test_vectors : {
        KEEP(*(.test_vectors*))
    } > FLASH

    /* SRAM residency: weights (.rodata), data, and bss (scratch activation buffers) */
    .rodata : {
        *(.rodata*)
        *(.srodata*)
    } > RAM

    .data : {
        *(.data*)
        *(.sdata*)
    } > RAM

    .bss : {
        __bss_start = .;
        *(.bss*)
        *(.sbss*)
        *(COMMON)
        __bss_end = .;
    } > RAM

    . = ALIGN(4);
    _end = .;

    /* Enforce that SRAM residency (reset stub + weights + activations + globals) leaves at least 1.5 KiB for stack */
    ASSERT(. <= 0x00003A00, "Error: Firmware SRAM residency exceeds 14.5 KiB limit (violates 16 KiB SRAM budget)!")
}
