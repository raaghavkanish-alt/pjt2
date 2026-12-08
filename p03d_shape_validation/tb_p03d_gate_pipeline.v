`timescale 1ns/1ps

module tb_p03c_gate_pipeline;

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

    // 128 KB simulated memory (32768 x 32-bit words)
    reg [31:0] memory [0:32767];

    integer total_cycles = 0;
    integer roi_cycles = 0;
    integer gemm_active = 0;

    // Marker timestamps
    integer roi_start_cycle = 0;
    integer roi_end_cycle = 0;
    realtime roi_start_time = 0.0;
    realtime roi_end_time = 0.0;

    // MMIO captured registers
    integer captured_reuse_level = 0;
    integer captured_packing_invocations = 0;
    integer actual_checksum = 0;
    integer expected_checksum = 0;
    integer has_expected_checksum = 0;
    reg [31:0] oracle_status_code = 0;
    integer oracle_verified = 0;

    // ROI-gated counters
    integer roi_instruction_fetches = 0;
    integer roi_dmem_reads = 0;
    integer roi_dmem_writes = 0;
    integer roi_rf_reads = 0;
    integer roi_rf_writes = 0;
    integer roi_custom_int2 = 0;
    integer roi_custom_int4 = 0;
    integer roi_custom_int8 = 0;
    integer roi_stack_loads = 0;
    integer roi_stack_stores = 0;

    // Whole-run counters
    integer all_instruction_fetches = 0;
    integer all_dmem_reads = 0;
    integer all_dmem_writes = 0;
    integer all_rf_reads = 0;
    integer all_rf_writes = 0;
    integer all_custom_int2 = 0;
    integer all_custom_int4 = 0;
    integer all_custom_int8 = 0;
    integer all_stack_loads = 0;
    integer all_stack_stores = 0;

    integer f;
    integer i;
    reg [1023:0] fwfile;
    reg [1023:0] outfile;
    reg [1023:0] vcdfile;
    integer dump_enabled = 0;

    localparam [31:0] MARK_GEMM_START   = 32'h0001FF08;
    localparam [31:0] MARK_GEMM_END     = 32'h0001FF0C;
    localparam [31:0] REUSE_LEVEL_MMIO  = 32'h0001FF10;
    localparam [31:0] PACKING_WORK_MMIO = 32'h0001FF14;
    localparam [31:0] RESULT_CHECKSUM   = 32'h0001FF1C;
    localparam [31:0] MARK_DONE         = 32'h0001FF20;

    // Gate-level DUT instantiation from routed netlist 6_final.v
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
            is_mmio = (a >= 32'h0001FF00 && a <= 32'h0001FF3F);
        end
    endfunction

    function is_stack;
        input [31:0] a;
        begin
            is_stack = (a >= 32'h0001E000 && a < 32'h0001F000);
        end
    endfunction

    task count_rf_reads_writes;
        input [31:0] insn;
        reg [6:0] opcode;
        reg [4:0] rd, rs1, rs2;
        begin
            opcode = insn[6:0];
            rd = insn[11:7];
            rs1 = insn[19:15];
            rs2 = insn[24:20];

            case (opcode)
                7'b0110011: begin // R-type
                    if (rs1 != 0) begin all_rf_reads = all_rf_reads + 1; if (gemm_active) roi_rf_reads = roi_rf_reads + 1; end
                    if (rs2 != 0) begin all_rf_reads = all_rf_reads + 1; if (gemm_active) roi_rf_reads = roi_rf_reads + 1; end
                    if (rd != 0)  begin all_rf_writes = all_rf_writes + 1; if (gemm_active) roi_rf_writes = roi_rf_writes + 1; end
                end
                7'b0010011, 7'b0000011, 7'b1100111: begin // I-type
                    if (rs1 != 0) begin all_rf_reads = all_rf_reads + 1; if (gemm_active) roi_rf_reads = roi_rf_reads + 1; end
                    if (rd != 0)  begin all_rf_writes = all_rf_writes + 1; if (gemm_active) roi_rf_writes = roi_rf_writes + 1; end
                end
                7'b0100011: begin // S-type
                    if (rs1 != 0) begin all_rf_reads = all_rf_reads + 1; if (gemm_active) roi_rf_reads = roi_rf_reads + 1; end
                    if (rs2 != 0) begin all_rf_reads = all_rf_reads + 1; if (gemm_active) roi_rf_reads = roi_rf_reads + 1; end
                end
                7'b1100011: begin // B-type
                    if (rs1 != 0) begin all_rf_reads = all_rf_reads + 1; if (gemm_active) roi_rf_reads = roi_rf_reads + 1; end
                    if (rs2 != 0) begin all_rf_reads = all_rf_reads + 1; if (gemm_active) roi_rf_reads = roi_rf_reads + 1; end
                end
                7'b0110111, 7'b0010111, 7'b1101111: begin // U/J-type
                    if (rd != 0) begin all_rf_writes = all_rf_writes + 1; if (gemm_active) roi_rf_writes = roi_rf_writes + 1; end
                end
                7'b0001011: begin // Custom-0 PCPI instruction
                    if (rs1 != 0) begin all_rf_reads = all_rf_reads + 1; if (gemm_active) roi_rf_reads = roi_rf_reads + 1; end
                    if (rs2 != 0) begin all_rf_reads = all_rf_reads + 1; if (gemm_active) roi_rf_reads = roi_rf_reads + 1; end
                    if (rd != 0)  begin all_rf_writes = all_rf_writes + 1; if (gemm_active) roi_rf_writes = roi_rf_writes + 1; end
                end
                default: ;
            endcase
        end
    endtask

    task write_csv;
        begin
            f = $fopen(outfile, "w");
            $fdisplay(f, "roi_cycles,total_cycles,roi_start_cycle,roi_end_cycle,roi_start_time_ns,roi_end_time_ns,roi_insn_fetches,roi_dmem_reads,roi_dmem_writes,roi_total_mem_tx,roi_rf_reads,roi_rf_writes,roi_custom_int2,roi_custom_int4,roi_custom_int8,roi_stack_loads,roi_stack_stores,captured_reuse_level,captured_packing_invocations,checksum,oracle_status_code,oracle_pass");
            $fdisplay(f, "%0d,%0d,%0d,%0d,%0.1f,%0.1f,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,0x%08x,%0d",
                     roi_cycles, total_cycles,
                     roi_start_cycle, roi_end_cycle,
                     roi_start_time, roi_end_time,
                     roi_instruction_fetches, roi_dmem_reads, roi_dmem_writes,
                     (roi_instruction_fetches + roi_dmem_reads + roi_dmem_writes),
                     roi_rf_reads, roi_rf_writes,
                     roi_custom_int2, roi_custom_int4, roi_custom_int8,
                     roi_stack_loads, roi_stack_stores,
                     captured_reuse_level, captured_packing_invocations,
                     actual_checksum, oracle_status_code, oracle_verified);
            $fclose(f);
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
            if (gemm_active)
                roi_cycles <= roi_cycles + 1;

            if (total_cycles % 25000 == 0) begin
                $display("[PROGRESS] Cycle: %0d (ROI: %0d, Active: %0b)", total_cycles, roi_cycles, gemm_active);
                $fflush();
            end
        end

        if (resetn && mem_valid && mem_ready) begin
            if (!mem_instr && !is_mmio(mem_addr) && |mem_wstrb) begin
                if (mem_wstrb[0]) memory[mem_addr[16:2]][7:0]   <= mem_wdata[7:0];
                if (mem_wstrb[1]) memory[mem_addr[16:2]][15:8]  <= mem_wdata[15:8];
                if (mem_wstrb[2]) memory[mem_addr[16:2]][23:16] <= mem_wdata[23:16];
                if (mem_wstrb[3]) memory[mem_addr[16:2]][31:24] <= mem_wdata[31:24];
            end

            if (mem_instr) begin
                all_instruction_fetches = all_instruction_fetches + 1;
                if (gemm_active) roi_instruction_fetches = roi_instruction_fetches + 1;
                count_rf_reads_writes(mem_rdata);
            end else if (!is_mmio(mem_addr)) begin
                if (|mem_wstrb) begin
                    all_dmem_writes = all_dmem_writes + 1;
                    if (gemm_active) roi_dmem_writes = roi_dmem_writes + 1;
                    if (is_stack(mem_addr)) begin
                        all_stack_stores = all_stack_stores + 1;
                        if (gemm_active) roi_stack_stores = roi_stack_stores + 1;
                    end
                end else begin
                    all_dmem_reads = all_dmem_reads + 1;
                    if (gemm_active) roi_dmem_reads = roi_dmem_reads + 1;
                    if (is_stack(mem_addr)) begin
                        all_stack_loads = all_stack_loads + 1;
                        if (gemm_active) roi_stack_loads = roi_stack_loads + 1;
                    end
                end
            end
        end

        // PCPI accepted instructions
        if (resetn && dbg_pcpi_valid && dbg_pcpi_ready) begin
            case (dbg_pcpi_insn[14:12])
                3'b000: begin
                    all_custom_int2 = all_custom_int2 + 1;
                    if (gemm_active) roi_custom_int2 = roi_custom_int2 + 1;
                end
                3'b001: begin
                    all_custom_int4 = all_custom_int4 + 1;
                    if (gemm_active) roi_custom_int4 = roi_custom_int4 + 1;
                end
                3'b010: begin
                    all_custom_int8 = all_custom_int8 + 1;
                    if (gemm_active) roi_custom_int8 = roi_custom_int8 + 1;
                end
                default: ;
            endcase
        end

        // MMIO control registers
        if (resetn && mem_valid && mem_ready && |mem_wstrb && is_mmio(mem_addr)) begin
            case (mem_addr)
                MARK_GEMM_START: begin
                    gemm_active = 1;
                    roi_start_cycle = total_cycles;
                    roi_start_time = $realtime;
                    $display("[MARKER] ROI_START: cycle=%0d, time=%0t", total_cycles, $time);
                    $fflush();
                    if (dump_enabled) begin
                        $dumpfile(vcdfile);
                        $dumpvars(0, dut);
                    end
                end

                MARK_GEMM_END: begin
                    gemm_active = 0;
                    roi_end_cycle = total_cycles;
                    roi_end_time = $realtime;
                    $display("[MARKER] ROI_END: cycle=%0d, time=%0t (ROI cycles: %0d)", total_cycles, $time, roi_cycles);
                    $fflush();
                    if (dump_enabled) begin
                        $dumpoff;
                        $dumpflush;
                    end
                end

                REUSE_LEVEL_MMIO: begin
                    captured_reuse_level = mem_wdata;
                end

                PACKING_WORK_MMIO: begin
                    captured_packing_invocations = mem_wdata;
                end

                RESULT_CHECKSUM: begin
                    actual_checksum = $signed(mem_wdata);
                    $display("[CHECKSUM] actual=%0d", actual_checksum);
                    $fflush();
                end

                MARK_DONE: begin
                    oracle_status_code = mem_wdata;
                    if (oracle_status_code == 32'hC0DEC0DE) begin
                        oracle_verified = 1;
                        $display("ORACLE VERIFICATION: PASS (All 64 outputs matched independent integer oracle: 0xC0DEC0DE)");
                    end else begin
                        oracle_verified = 0;
                        $display("ORACLE VERIFICATION: FAIL (Output mismatches detected: 0x%08x)", oracle_status_code);
                    end

                    $display("\n=== P0.3c GATE-LEVEL EXECUTION REPORT ===");
                    $display("Total simulation cycles: %0d", total_cycles);
                    $display("ROI Cycles:              %0d", roi_cycles);
                    $display("Reuse Level:             %0d", captured_reuse_level);
                    $display("Packing Invocations:     %0d", captured_packing_invocations);
                    $display("ROI Instruction Fetches: %0d", roi_instruction_fetches);
                    $display("ROI Total Memory Tx:     %0d", roi_instruction_fetches + roi_dmem_reads + roi_dmem_writes);
                    $display("ROI Custom INT4 / INT8:  %0d / %0d", roi_custom_int4, roi_custom_int8);
                    $display("ROI Stack Loads/Stores:  %0d / %0d", roi_stack_loads, roi_stack_stores);
                    $display("Checksum:                %0d", actual_checksum);
                    $display("Oracle Status:           0x%08x", oracle_status_code);

                    write_csv();
                    $display("Wrote event metrics to %0s", outfile);
                    $fflush();
                    #10 $finish;
                end
            endcase
        end

        if (trap) begin
            $display("\nFAIL: CPU TRAP at cycle %0d", total_cycles);
            write_csv();
            $fflush();
            #1 $finish;
        end

        if (total_cycles > 2000000) begin
            $display("FAIL: timeout at cycle %0d", total_cycles);
            write_csv();
            $fflush();
            #1 $finish;
        end
    end

    initial begin
        if (!$value$plusargs("firmware=%s", fwfile))
            fwfile = "build_fw/fw_test.hex";

        if (!$value$plusargs("events=%s", outfile))
            outfile = "events_test.csv";

        if ($value$plusargs("vcd=%s", vcdfile)) begin
            dump_enabled = 1;
        end

        if ($value$plusargs("expected_checksum=%d", expected_checksum)) begin
            has_expected_checksum = 1;
        end

        for (i = 0; i < 32768; i = i + 1)
            memory[i] = 32'h00000013; // nop

        $display("Loading firmware: %0s", fwfile);
        $readmemh(fwfile, memory);
        $fflush();

        #20 resetn = 1;
    end

endmodule
