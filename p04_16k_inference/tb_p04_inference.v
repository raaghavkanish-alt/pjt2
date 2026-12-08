`timescale 1ns/1ps

module tb_p04_inference;

    reg clk = 0;
    reg resetn = 0;

    always #5 clk = ~clk; // 100 MHz clock (10 ns period)

    wire trap;
    wire mem_valid;
    wire mem_instr;
    reg  mem_ready;
    wire [31:0] mem_addr;
    wire [31:0] mem_wdata;
    wire [3:0]  mem_wstrb;
    reg  [31:0] mem_rdata;

    wire dbg_pcpi_valid;
    wire [31:0] dbg_pcpi_insn;
    wire [31:0] dbg_pcpi_rs1;
    wire [31:0] dbg_pcpi_rs2;
    wire dbg_pcpi_wr;
    wire [31:0] dbg_pcpi_rd;
    wire dbg_pcpi_wait;
    wire dbg_pcpi_ready;

    // 128 KB simulated unified address space (32768 x 32-bit words)
    // 0x00000000 - 0x00003FFF : 16 KiB Physical SRAM
    // 0x00004000 - 0x0000FFFF : Unmapped (Illegal for SRAM)
    // 0x00010000 - 0x0001FFFF : 64 KiB Flash
    // 0x0001FF00 - 0x0001FF3F : MMIO Control & Telemetry
    reg [31:0] memory [0:32767];

    integer total_cycles = 0;
    integer sample_active = 0;

    // Metrics accounting
    integer infer_cycles = 0;
    integer conv1_cycles = 0;
    integer conv2_cycles = 0;
    integer conv3_cycles = 0;
    integer infer_start_cycle = 0;

    integer insn_fetches = 0;
    integer sram_reads = 0;
    integer sram_writes = 0;
    integer flash_dreads = 0;
    integer stack_loads = 0;
    integer stack_stores = 0;
    integer custom_int2 = 0;
    integer custom_int4 = 0;
    integer custom_int8 = 0;
    integer rf_reads = 0;
    integer rf_writes = 0;

    integer pred_class = -1;
    integer canary_error_flag = 0;
    integer sram_oob_error_flag = 0;
    integer flash_write_error_flag = 0;
    integer reported_stack_depth = 0;

    integer f;
    reg [1023:0] fwfile;
    reg [1023:0] outfile;

    localparam [31:0] MMIO_BASE        = 32'h0001FF00;
    localparam [31:0] MARK_INFER_START = 32'h0001FF08;
    localparam [31:0] MARK_INFER_END   = 32'h0001FF0C;
    localparam [31:0] MARK_CONV1_END   = 32'h0001FF10;
    localparam [31:0] MARK_CONV2_END   = 32'h0001FF14;
    localparam [31:0] MARK_CONV3_END   = 32'h0001FF18;
    localparam [31:0] RESULT_PRED      = 32'h0001FF1C;
    localparam [31:0] STACK_HIGH_WATER = 32'h0001FF20;
    localparam [31:0] CANARY_ERROR     = 32'h0001FF24;
    localparam [31:0] MARK_DONE        = 32'h0001FF28;

    picorv32_mpq_top dut (
        .clk(clk), .resetn(resetn), .trap(trap),
        .mem_valid(mem_valid), .mem_instr(mem_instr),
        .mem_ready(mem_ready), .mem_addr(mem_addr),
        .mem_wdata(mem_wdata), .mem_wstrb(mem_wstrb),
        .mem_rdata(mem_rdata),
        .dbg_pcpi_valid(dbg_pcpi_valid),
        .dbg_pcpi_insn(dbg_pcpi_insn),
        .dbg_pcpi_rs1(dbg_pcpi_rs1),
        .dbg_pcpi_rs2(dbg_pcpi_rs2),
        .dbg_pcpi_wr(dbg_pcpi_wr),
        .dbg_pcpi_rd(dbg_pcpi_rd),
        .dbg_pcpi_wait(dbg_pcpi_wait),
        .dbg_pcpi_ready(dbg_pcpi_ready)
    );

    function is_mmio;
        input [31:0] a;
        begin
            is_mmio = (a >= MMIO_BASE && a <= (MMIO_BASE + 32'h3F));
        end
    endfunction

    function is_sram;
        input [31:0] a;
        begin
            // 16 KiB Physical SRAM: 0x00000000 to 0x00003FFF
            is_sram = (a < 32'h00004000);
        end
    endfunction

    function is_sram_oob;
        input [31:0] a;
        begin
            // Unmapped gap between 16 KiB SRAM and Flash
            is_sram_oob = (a >= 32'h00004000 && a < 32'h00010000);
        end
    endfunction

    function is_flash;
        input [31:0] a;
        begin
            // 64 KiB Flash: 0x00010000 to 0x0001FFFF
            is_flash = (a >= 32'h00010000 && a < 32'h00020000);
        end
    endfunction

    function is_stack;
        input [31:0] a;
        begin
            // Stack reserved region: 0x00003A00 to 0x00004000 (1.5 KiB)
            is_stack = (a >= 32'h00003A00 && a < 32'h00004000);
        end
    endfunction

    task count_rf_reads_writes;
        input [31:0] insn;
        reg [6:0] op;
        begin
            op = insn[6:0];
            case (op)
                7'b0110111, 7'b0010111, 7'b1101111: begin // LUI, AUIPC, JAL
                    if (insn[11:7] != 0) rf_writes = rf_writes + 1;
                end
                7'b1100111: begin // JALR
                    rf_reads = rf_reads + 1;
                    if (insn[11:7] != 0) rf_writes = rf_writes + 1;
                end
                7'b1100011: begin // Branch
                    rf_reads = rf_reads + 2;
                end
                7'b0000011: begin // Load
                    rf_reads = rf_reads + 1;
                    if (insn[11:7] != 0) rf_writes = rf_writes + 1;
                end
                7'b0100011: begin // Store
                    rf_reads = rf_reads + 2;
                end
                7'b0010011: begin // Op-imm
                    rf_reads = rf_reads + 1;
                    if (insn[11:7] != 0) rf_writes = rf_writes + 1;
                end
                7'b0110011: begin // Op / Mul
                    rf_reads = rf_reads + 2;
                    if (insn[11:7] != 0) rf_writes = rf_writes + 1;
                end
                7'b0001011: begin // Custom dot
                    rf_reads = rf_reads + 2;
                    if (insn[11:7] != 0) rf_writes = rf_writes + 1;
                end
                default: ;
            endcase
        end
    endtask

    always @* begin
        mem_ready = 0;
        mem_rdata = 0;
        if (mem_valid) begin
            mem_ready = 1;
            if (!is_mmio(mem_addr))
                mem_rdata = memory[mem_addr[16:2]];
        end
    end

    always @(posedge clk) begin
        if (resetn) begin
            total_cycles <= total_cycles + 1;
            if (sample_active)
                infer_cycles <= infer_cycles + 1;

            if (total_cycles % 200000 == 0) begin
                $display("[PROGRESS] Cycle: %0d (Active=%0d, SRAM R=%0d, W=%0d, Flash R=%0d)",
                         total_cycles, sample_active, sram_reads, sram_writes, flash_dreads);
                $fflush;
            end
        end

        if (resetn && mem_valid && mem_ready) begin
            // Check illegal SRAM out-of-bounds access
            if (is_sram_oob(mem_addr)) begin
                $display("CRITICAL ERROR: Memory access at 0x%08x violates 16 KiB SRAM boundary!", mem_addr);
                $fflush;
                sram_oob_error_flag = sram_oob_error_flag + 1;
            end

            // Check illegal write to Flash
            if (is_flash(mem_addr) && |mem_wstrb && !is_mmio(mem_addr)) begin
                $display("CRITICAL ERROR: Attempted write to Read-Only Flash at 0x%08x!", mem_addr);
                $fflush;
                flash_write_error_flag = flash_write_error_flag + 1;
            end

            // Memory writes to SRAM
            if (!mem_instr && !is_mmio(mem_addr) && |mem_wstrb && is_sram(mem_addr)) begin
                if (mem_wstrb[0]) memory[mem_addr[16:2]][7:0]   <= mem_wdata[7:0];
                if (mem_wstrb[1]) memory[mem_addr[16:2]][15:8]  <= mem_wdata[15:8];
                if (mem_wstrb[2]) memory[mem_addr[16:2]][23:16] <= mem_wdata[23:16];
                if (mem_wstrb[3]) memory[mem_addr[16:2]][31:24] <= mem_wdata[31:24];
            end

            // Metrics accounting
            if (mem_instr) begin
                if (sample_active) insn_fetches = insn_fetches + 1;
                count_rf_reads_writes(mem_rdata);
            end else if (!is_mmio(mem_addr)) begin
                if (|mem_wstrb) begin
                    if (is_sram(mem_addr)) begin
                        if (sample_active) sram_writes = sram_writes + 1;
                        if (is_stack(mem_addr)) begin
                            if (sample_active) stack_stores = stack_stores + 1;
                        end
                    end
                end else begin
                    if (is_sram(mem_addr)) begin
                        if (sample_active) sram_reads = sram_reads + 1;
                        if (is_stack(mem_addr)) begin
                            if (sample_active) stack_loads = stack_loads + 1;
                        end
                    end else if (is_flash(mem_addr)) begin
                        if (sample_active) flash_dreads = flash_dreads + 1;
                    end
                end
            end
        end

        // PCPI accepted instructions
        if (resetn && dbg_pcpi_valid && dbg_pcpi_ready) begin
            case (dbg_pcpi_insn[14:12])
                3'b000: begin
                    if (sample_active) custom_int2 = custom_int2 + 1;
                end
                3'b001: begin
                    if (sample_active) custom_int4 = custom_int4 + 1;
                end
                3'b010: begin
                    if (sample_active) custom_int8 = custom_int8 + 1;
                end
                default: ;
            endcase
        end

        // MMIO control registers
        if (resetn && mem_valid && mem_ready && |mem_wstrb && is_mmio(mem_addr)) begin
            case (mem_addr)
                MARK_INFER_START: begin
                    sample_active = 1;
                    infer_start_cycle = total_cycles;
                    $display("[TB] INFER_START at cycle %0d", total_cycles);
                    $fflush;
                end
                MARK_CONV1_END: begin
                    conv1_cycles = total_cycles - infer_start_cycle;
                    $display("[TB] CONV1_END (+%0d cycles)", conv1_cycles);
                    $fflush;
                end
                MARK_CONV2_END: begin
                    conv2_cycles = (total_cycles - infer_start_cycle) - conv1_cycles;
                    $display("[TB] CONV2_END (+%0d cycles)", conv2_cycles);
                    $fflush;
                end
                MARK_CONV3_END: begin
                    conv3_cycles = (total_cycles - infer_start_cycle) - (conv1_cycles + conv2_cycles);
                    $display("[TB] CONV3_END (+%0d cycles)", conv3_cycles);
                    $fflush;
                end
                MARK_INFER_END: begin
                    sample_active = 0;
                    $display("[TB] INFER_END at cycle %0d (duration: %0d cycles)",
                             total_cycles, infer_cycles);
                    $fflush;
                end
                RESULT_PRED: begin
                    pred_class = mem_wdata;
                    $display("[TB] RESULT_PRED -> predicted class %0d (expected 0)", mem_wdata);
                    $fflush;
                end
                STACK_HIGH_WATER: begin
                    reported_stack_depth = mem_wdata;
                    $display("[TB] STACK_HIGH_WATER mark: %0d bytes", mem_wdata);
                    $fflush;
                end
                CANARY_ERROR: begin
                    canary_error_flag = 1;
                    $display("CRITICAL ERROR: Stack canary corruption detected by firmware! Payload: 0x%08x", mem_wdata);
                    $fflush;
                end
                MARK_DONE: begin
                    $display("[TB] MARK_DONE received at cycle %0d with code 0x%08x", total_cycles, mem_wdata);
                    $fflush;
                    write_results();
                    $finish;
                end
                default: ;
            endcase
        end
    end

    task write_results;
        reg [31:0] canary_val;
        integer canary_intact;
        begin
            canary_val = memory[32'h00003A00 >> 2];
            canary_intact = (canary_val == 32'hCAFEBABE) && (canary_error_flag == 0);

            $display("================================================================================");
            $display("P0.4 16 KiB INFERENCE EXECUTION SUMMARY");
            $display("================================================================================");
            $display("Total simulation cycles : %0d", total_cycles);
            $display("Inference ROI cycles    : %0d", infer_cycles);
            $display("  Conv1 cycles          : %0d", conv1_cycles);
            $display("  Conv2 cycles          : %0d", conv2_cycles);
            $display("  Conv3 cycles          : %0d", conv3_cycles);
            $display("  GAP+FC cycles         : %0d", infer_cycles - (conv1_cycles + conv2_cycles + conv3_cycles));
            $display("Canary at 0x00003A00    : 0x%08x (Status: %s)", canary_val, canary_intact ? "INTACT (PASS)" : "CORRUPTED (FAIL)");
            $display("Measured Stack High-Water: %0d bytes (Reserved: 1536 bytes)", reported_stack_depth);
            $display("SRAM OOB Violations     : %0d", sram_oob_error_flag);
            $display("Flash Write Violations  : %0d", flash_write_error_flag);
            $display("Memory Traffic (ROI):");
            $display("  Instruction Fetches   : %0d", insn_fetches);
            $display("  SRAM Data Reads       : %0d", sram_reads);
            $display("  SRAM Data Writes      : %0d", sram_writes);
            $display("  Flash Data Reads      : %0d", flash_dreads);
            $display("  Stack Loads / Stores  : %0d / %0d", stack_loads, stack_stores);
            $display("PCPI Custom Instructions:");
            $display("  INT8 Dot Products     : %0d", custom_int8);
            $display("  INT4 Dot Products     : %0d", custom_int4);
            $display("  INT2 Dot Products     : %0d", custom_int2);
            $display("Classification Result   : Predicted=%0d, Expected=0 [%s]",
                     pred_class, (pred_class == 0) ? "MATCH" : "MISMATCH");
            $display("================================================================================");
            $fflush;

            f = $fopen(outfile, "w");
            $fdisplay(f, "expected_class,pred_class,total_cycles,infer_cycles,conv1_cycles,conv2_cycles,conv3_cycles,gap_fc_cycles,insn_fetches,sram_reads,sram_writes,flash_dreads,stack_loads,stack_stores,custom_int2,custom_int4,custom_int8,stack_watermark_bytes,canary_pass,sram_oob_clean");
            $fdisplay(f, "0,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",
                      pred_class, total_cycles, infer_cycles,
                      conv1_cycles, conv2_cycles, conv3_cycles,
                      infer_cycles - (conv1_cycles + conv2_cycles + conv3_cycles),
                      insn_fetches, sram_reads, sram_writes, flash_dreads,
                      stack_loads, stack_stores,
                      custom_int2, custom_int4, custom_int8,
                      reported_stack_depth, canary_intact, (sram_oob_error_flag == 0));
            $fclose(f);
        end
    endtask

    initial begin
        for (i = 0; i < 32768; i = i + 1) memory[i] = 32'h00000000;

        if (!$value$plusargs("fw=%s", fwfile)) begin
            $display("ERROR: +fw=<hexfile> required!");
            $fflush;
            $finish;
        end
        if (!$value$plusargs("out=%s", outfile)) begin
            outfile = "p04_results.csv";
        end

        $display("Loading firmware into 128 KiB memory from %0s", fwfile);
        $fflush;
        $readmemh(fwfile, memory);

        // Reset sequence
        #20;
        @(posedge clk);
        resetn <= 1;

        // Timeout guard (25,000,000 cycles = 250 ms at 100 MHz)
        repeat (25000000) @(posedge clk);
        $display("ERROR: Simulation timed out after 25,000,000 cycles!");
        $fflush;
        $finish;
    end

    integer i;

endmodule
