// SPDX-License-Identifier: Apache-2.0
`timescale 1ns / 1ps

module riscv_alu
  import riscv_alu_pkg::*;
(
    input  logic    [XLEN-1:0] a_i,
    input  logic    [XLEN-1:0] b_i,
    input  alu_op_e            op_i,
    output logic    [XLEN-1:0] result_o,
    output logic               zero_o,
    output logic               negative_o,
    output logic               carry_o,
    output logic               overflow_o
);
  localparam int ShamtW = $clog2(XLEN);

  logic [ShamtW-1:0] shamt;  //Shift Amount
  logic [    XLEN:0] add_ext;  //Extended Addition
  logic [    XLEN:0] sub_ext;  //Extended Subtraction

  assign shamt   = b_i[ShamtW-1:0];
  assign add_ext = {1'b0, a_i} + {1'b0, b_i};
  assign sub_ext = {1'b0, a_i} - {1'b0, b_i};

  always_comb begin
    result_o   = '0;
    carry_o    = 1'b0;
    overflow_o = 1'b0;

    unique case (op_i)
      ALU_ADD: begin
        result_o = add_ext[XLEN-1:0];
        carry_o = add_ext[XLEN];
        overflow_o = ((a_i[XLEN-1] == b_i[XLEN-1]) && (a_i[XLEN-1] != result_o[XLEN-1]));
      end

      ALU_SUB: begin
        result_o = sub_ext[XLEN-1:0];
        carry_o = ~sub_ext[XLEN];
        overflow_o = ((a_i[XLEN-1] != b_i[XLEN-1]) && (a_i[XLEN-1] != result_o[XLEN-1]));
      end

      ALU_SLL:  result_o = a_i << shamt;
      ALU_SLT:  result_o = ($signed(a_i) < $signed(b_i)) ? {{(XLEN - 1) {1'b0}}, 1'b1} : '0;
      ALU_SLTU: result_o = (a_i < b_i) ? {{(XLEN - 1) {1'b0}}, 1'b1} : '0;
      ALU_XOR:  result_o = a_i ^ b_i;
      ALU_SRL:  result_o = a_i >> shamt;
      ALU_SRA:  result_o = $signed(a_i) >>> shamt;
      ALU_OR:   result_o = a_i | b_i;
      ALU_AND:  result_o = a_i & b_i;

      default: begin
        result_o = '0;
      end
    endcase
  end

  assign zero_o = (result_o == '0);
  assign negative_o = result_o[XLEN-1];
endmodule
