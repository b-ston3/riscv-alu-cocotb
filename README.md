# RV32I ALU with cocotb Verification

[![RTL Lint, Synthesis and Verification](https://github.com/b-ston3/riscv-alu-cocotb/actions/workflows/verify.yml/badge.svg)](https://github.com/b-ston3/riscv-alu-cocotb/actions/workflows/verify.yml)

A combinational RISC-V integer ALU written in SystemVerilog and verified with cocotb, pytest, and Verilator. The default datapath width is 32 bits.

This repository contains an ALU, not a complete RISC-V processor. Instruction fetch and decode, a register file, CSRs, branch-target calculation, and the multiply and divide operations from the M extension are out of scope.

## Features

- Ten base integer ALU operations: `ADD`, `SUB`, `SLL`, `SLT`, `SLTU`, `XOR`, `SRL`, `SRA`, `OR`, and `AND`.
- Auxiliary zero, negative, carry, and signed-overflow outputs.
- Directed corner-case and reproducible constrained-random verification against a Python reference model.
- CI checks for SystemVerilog lint, synthesis elaboration/checks, and functional verification.

## Architecture

The opcode definitions and `XLEN` package parameter are in [`rtl/riscv_alu_pkg.sv`](rtl/riscv_alu_pkg.sv). The combinational datapath and status outputs are implemented in [`rtl/riscv_alu.sv`](rtl/riscv_alu.sv).

```mermaid
flowchart LR
    A["a_i [XLEN-1:0]"] --> ARITH["Addition and subtraction"]
    B["b_i [XLEN-1:0]"] --> ARITH
    A --> CMP["Signed and unsigned comparisons"]
    B --> CMP
    A --> SHIFT["Shift operations"]
    B --> SHIFT
    A --> LOGIC["Bitwise logic"]
    B --> LOGIC
    OP["op_i"] --> SELECT["Operation selection"]
    ARITH --> SELECT
    CMP --> SELECT
    SHIFT --> SELECT
    LOGIC --> SELECT
    SELECT --> RESULT["result_o [XLEN-1:0]"]
    RESULT --> FLAGS["zero_o and negative_o"]
    ARITH --> FLAGS2["carry_o and overflow_o"]
```

### Datapath width

`XLEN` is a package-level parameter with a default value of 32. Both the SystemVerilog RTL (using `$clog2(XLEN)`) and the Python reference model/testbench derive their bit widths, masks, and boundary values from `XLEN`. However, `XLEN` is currently defined independently in `rtl/riscv_alu_pkg.sv` and `tb/model.py`; changing the RTL parameter alone does **not** automatically update the Python side. To verify another width (such as `XLEN = 64`), both constants must be updated to match before running the test suite.

## Module interface

The top-level module is `riscv_alu`. It is purely combinational and has no clock input. The table shows the default 32-bit configuration.

| Port | Direction | Width | Description |
|---|---|---:|---|
| `a_i` | Input | 32 bits | First operand |
| `b_i` | Input | 32 bits | Second operand |
| `op_i` | Input | 4 bits | Operation selector (`alu_op_e`) |
| `result_o` | Output | 32 bits | Operation result |
| `zero_o` | Output | 1 bit | High when `result_o` is zero |
| `negative_o` | Output | 1 bit | Mirrors the most significant result bit |
| `carry_o` | Output | 1 bit | Addition carry-out or subtraction no-borrow indicator |
| `overflow_o` | Output | 1 bit | Signed overflow for addition or subtraction |

## Supported operations

| Operation | Encoding | Semantics |
|---|---|---|
| `ALU_ADD` | `4'b0000` | `a_i + b_i`, with `XLEN`-bit wraparound |
| `ALU_SUB` | `4'b1000` | `a_i - b_i`, with `XLEN`-bit wraparound |
| `ALU_SLL` | `4'b0001` | Logical left shift by the low `$clog2(XLEN)` bits of `b_i` |
| `ALU_SLT` | `4'b0010` | Signed less-than comparison; result is zero or one |
| `ALU_SLTU` | `4'b0011` | Unsigned less-than comparison; result is zero or one |
| `ALU_XOR` | `4'b0100` | Bitwise exclusive OR |
| `ALU_SRL` | `4'b0101` | Logical right shift by the low `$clog2(XLEN)` bits of `b_i` |
| `ALU_SRA` | `4'b1101` | Arithmetic right shift by the low `$clog2(XLEN)` bits of `b_i` |
| `ALU_OR` | `4'b0110` | Bitwise inclusive OR |
| `ALU_AND` | `4'b0111` | Bitwise AND |

## Status outputs

RISC-V does not define architectural condition flags. This ALU provides auxiliary status outputs:

- `zero_o` is high when the result is zero, for every operation.
- `negative_o` mirrors the most significant result bit, for every operation. It is low for `SLT` and `SLTU`, whose results are zero or one.
- `carry_o` is active only for addition and subtraction, and is low otherwise. For addition it is the unsigned carry-out. For subtraction it indicates no borrow, equivalent to unsigned `a_i >= b_i`.
- `overflow_o` indicates signed two's-complement overflow for addition and subtraction, and is low for all other operations.

## Synthesis trade-off

The RTL expresses addition (`add_ext`), subtraction (`sub_ext`), and the signed and unsigned comparisons as separate expressions. This keeps the operations and the carry/overflow flag derivation explicit, but it does not describe a single shared add/subtract datapath such as `a + ~b + 1`. Depending on the synthesis tool, target, constraints, and optimization passes, logic may be optimized or shared; the source itself does not guarantee a particular gate count or resource-sharing result. For an area-sensitive implementation, compare synthesis reports for this version against an explicitly shared arithmetic datapath.

## Verification

The verification environment is in [`tb/`](tb/). [`tb/model.py`](tb/model.py) contains the Python reference model. [`tb/test_alu.py`](tb/test_alu.py) drives the DUT with cocotb and checks the result and all four status outputs against that model.

With the default settings, the suite runs 12,176 vectors:

- 640 directed operand-pair tests: eight boundary values are tested against one another for every operation.
- 1,536 directed shift tests: all 32 shift amounts are tested for each shift operation with both zero and set upper bits in `b_i`.
- 10,000 reproducible constrained-random tests, using seed 42.

Functional coverage is recorded across the entire 12,176-vector suite and asserted to reach 100% after the directed tests; overall suite coverage is logged after the random tests. The random test count can be changed with `ALU_RANDOM_TEST_COUNT`.

## Prerequisites

- Python 3.10 or newer
- [uv](https://docs.astral.sh/uv/)
- [Verilator](https://verilator.org/)

The lint and synthesis checks additionally require Verible, `sv2v`, and Yosys.

## Quick start

Install the locked Python dependencies and run the test suite:

```bash
uv sync --locked
uv run pytest -v -s
```

Waveform generation is enabled by default and writes `sim_build/dump.vcd`. To disable it:

```bash
WAVES=0 uv run pytest -v -s
```

To inspect the waveform, run:

```bash
gtkwave sim_build/dump.vcd
```

To change the number of random test vectors, set `ALU_RANDOM_TEST_COUNT` to a positive integer:

```bash
WAVES=0 ALU_RANDOM_TEST_COUNT=50000 uv run pytest -v -s
```

## Lint and synthesis checks

Run the SystemVerilog lint check with Verible:

```bash
verible-verilog-lint rtl/riscv_alu_pkg.sv rtl/riscv_alu.sv
```

The synthesis check converts the SystemVerilog sources with `sv2v` before running Yosys:

```bash
mkdir -p sim_build
sv2v rtl/riscv_alu_pkg.sv rtl/riscv_alu.sv > sim_build/alu_synth.v
yosys -p "read_verilog sim_build/alu_synth.v; synth -top riscv_alu; check -assert; stat"
```

This is a synthesis/check flow, not a target-specific FPGA implementation or timing/area sign-off.

## Continuous integration

GitHub Actions runs linting, synthesis checks, and cocotb verification on pushes and pull requests targeting `main` or `master`. The workflow tests Python 3.10 and 3.14.

## Repository structure

```text
riscv-alu-cocotb/
├── .github/workflows/verify.yml
├── .gitignore
├── .python-version
├── README.md
├── LICENSE
├── pyproject.toml
├── rtl/
│   ├── riscv_alu_pkg.sv
│   └── riscv_alu.sv
├── tb/
│   ├── model.py
│   └── test_alu.py
└── uv.lock
```

## License

This project is licensed under the Apache License 2.0. See [LICENSE](LICENSE) for details.