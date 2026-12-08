`timescale 1ns/1ps

module DFFHQNx1_ASAP7_75t_R (
    output QN,
    input D,
    input CLK
);

    // Power-on reset initialization (Q=0, QN=1)
    // Resolves unknown 'x' state propagation in post-route gate simulation
    reg qn_reg = 1'b1;

    always @(posedge CLK)
        qn_reg <= ~D;

    assign QN = qn_reg;

endmodule
