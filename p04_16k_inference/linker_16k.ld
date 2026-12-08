ENTRY(_start)

MEMORY
{
    /* Physical 16 KiB SRAM boundary: 0x00000000 to 0x00004000 */
    RAM (rwx) : ORIGIN = 0x00000000, LENGTH = 16K
}

SECTIONS
{
    . = ORIGIN(RAM);

    .text : {
        KEEP(*(.text.start))
        *(.text*)
    } > RAM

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
    
    /* Ensure static firmware image does not exceed 16 KiB */
    ASSERT(. <= 0x00003A00, "Error: Firmware static footprint overlaps stack allocation (exceeds 14.5 KiB limit)!")
}
