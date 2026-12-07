import random
from pathlib import Path

import cocotb
from cocotb.triggers import Timer

try:
    from cocotb_tools.runner import get_runner
except ImportError:
    from cocotb.runner import get_runner

from model import MASK, SHAMT_MASK, XLEN, AluOp, alu_reference_model

RANDOM_SEED = 42

HEX_WIDTH = XLEN // 4

CORNER_VALUES = [
    0,
    1,
    SHAMT_MASK,
    SHAMT_MASK + 1,
    MASK >> 1,  # INT(XLEN)_MAX
    1 << (XLEN - 1),  # INT(XLEN)_MIN
    MASK - 1,
    MASK,  # -1
]

SHIFT_BOUNDARIES = [
    0,
    1,
    SHAMT_MASK // 2,
    SHAMT_MASK,
    SHAMT_MASK + 1,
    SHAMT_MASK + 2,
    MASK,
]


def sample_operand(rng: random.Random) -> int:
    """Gewichtetes Constrained Random: 25 % Corner Cases, 75 % Uniform Random."""
    if rng.random() < 0.25:
        return rng.choice(CORNER_VALUES)
    return rng.randint(0, MASK)


async def drive_and_check(dut, a: int, b: int, op: AluOp) -> None:
    dut.a_i.value = a
    dut.b_i.value = b
    dut.op_i.value = int(op)

    await Timer(1, unit="ns")

    exp = alu_reference_model(a, b, op)

    got_res = int(dut.result_o.value)
    assert got_res == exp.result, (
        f"[{op.name}] a=0x{a:0{HEX_WIDTH}X}, b=0x{b:0{HEX_WIDTH}X}: "
        f"got 0x{got_res:0{HEX_WIDTH}X}, expected 0x{exp.result:0{HEX_WIDTH}X}"
    )
    assert int(dut.zero_o.value) == exp.zero, f"[{op.name}] zero_o mismatch"
    assert int(dut.negative_o.value) == exp.negative, f"[{op.name}] negative_o mismatch"
    assert int(dut.carry_o.value) == exp.carry, f"[{op.name}] carry_o mismatch"
    assert int(dut.overflow_o.value) == exp.overflow, f"[{op.name}] overflow_o mismatch"


@cocotb.test()
async def test_directed_corner_cases(dut):
    for op in AluOp:
        for a in CORNER_VALUES:
            for b in CORNER_VALUES:
                await drive_and_check(dut, a, b, op)


@cocotb.test()
async def test_constrained_random_10k(dut):
    rng = random.Random(RANDOM_SEED)
    ops = list(AluOp)

    for _ in range(10000):
        op = rng.choice(ops)
        a = sample_operand(rng)
        b = (
            rng.choice(SHIFT_BOUNDARIES)
            if ((op in (AluOp.SLL, AluOp.SRL, AluOp.SRA)) and (rng.random() < 0.4))
            else sample_operand(rng)
        )
        await drive_and_check(dut, a, b, op)


def test_riscv_alu_runner():
    proj_dir = Path(__file__).resolve().parents[1]
    runner = get_runner("verilator")
    runner.build(
        sources=[
            proj_dir / "rtl" / "riscv_alu_pkg.sv",
            proj_dir / "rtl" / "riscv_alu.sv",
        ],
        build_args=["-Wall", "--sv"],
        hdl_toplevel="riscv_alu",
        always=True,
        build_dir=proj_dir / "sim_build",
        waves=True,
    )
    runner.test(test_module="test_alu", hdl_toplevel="riscv_alu", waves=True)
