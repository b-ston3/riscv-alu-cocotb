# SPDX-License-Identifier: Apache-2.0
import os
import random
from collections import Counter
from pathlib import Path

import cocotb
from cocotb.triggers import Timer

try:
    from cocotb_tools.runner import get_runner
except ImportError:
    from cocotb.runner import get_runner

from model import MASK, SHAMT_MASK, XLEN, AluExpected, AluOp, alu_reference_model

RANDOM_SEED = 42
DEFAULT_RANDOM_TEST_COUNT = 10_000
try:
    RANDOM_TEST_COUNT = int(
        os.getenv("ALU_RANDOM_TEST_COUNT", str(DEFAULT_RANDOM_TEST_COUNT))
    )
except ValueError as exc:
    raise ValueError("ALU_RANDOM_TEST_COUNT must be a positive integer") from exc
if RANDOM_TEST_COUNT <= 0:
    raise ValueError("ALU_RANDOM_TEST_COUNT must be a positive integer")
ENABLE_WAVES = os.getenv("WAVES", "1") == "1"

HEX_WIDTH = XLEN // 4
STEP_DELAY_NS = 1

CORNER_CASE_PROB = 0.25
SHIFT_BOUNDARY_PROB = 0.4

SHIFT_OPS = (AluOp.SLL, AluOp.SRL, AluOp.SRA)
ARITHMETIC_OPS = (AluOp.ADD, AluOp.SUB)
# Compare results are 0 or 1, so they cannot set the sign bit
COMPARE_OPS = (AluOp.SLT, AluOp.SLTU)
FLAG_NAMES = ("zero", "negative", "carry", "overflow")

LOGIC_LEVELS = frozenset({0, 1})
LOGIC_ZERO_ONLY = frozenset({0})
# Set the unused upper bits to verify that shifts ignore them
UPPER_B_MASK = MASK & ~SHAMT_MASK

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


class FunctionalCoverage:
    def __init__(self) -> None:
        self.case_count = 0
        self.operation_counts: Counter[AluOp] = Counter()
        self.shift_amounts: dict[AluOp, set[int]] = {op: set() for op in SHIFT_OPS}
        self.flag_bins: dict[str, dict[AluOp, set[int]]] = {
            flag: {op: set() for op in AluOp} for flag in FLAG_NAMES
        }

    def record(self, op: AluOp, b: int, expected: AluExpected) -> None:
        self.case_count += 1
        self.operation_counts[op] += 1
        if op in SHIFT_OPS:
            self.shift_amounts[op].add(b & SHAMT_MASK)
        self.flag_bins["zero"][op].add(expected.zero)
        self.flag_bins["negative"][op].add(expected.negative)
        self.flag_bins["carry"][op].add(expected.carry)
        self.flag_bins["overflow"][op].add(expected.overflow)

    @staticmethod
    def expected_flag_bins(op: AluOp) -> dict[str, frozenset[int]]:
        return {
            "zero": LOGIC_LEVELS,
            "negative": LOGIC_ZERO_ONLY if op in COMPARE_OPS else LOGIC_LEVELS,
            "carry": LOGIC_LEVELS if op in ARITHMETIC_OPS else LOGIC_ZERO_ONLY,
            "overflow": LOGIC_LEVELS if op in ARITHMETIC_OPS else LOGIC_ZERO_ONLY,
        }

    def assert_complete(self) -> None:
        for op in AluOp:
            assert self.operation_counts[op] > 0, f"Opcode {op.name} was never tested"
            for flag, expected in self.expected_flag_bins(op).items():
                actual = self.flag_bins[flag][op]
                assert actual == expected, (
                    f"Coverage gap for {op.name}.{flag}: "
                    f"got {sorted(actual)}, expected {sorted(expected)}"
                )

        expected_shifts = set(range(SHAMT_MASK + 1))
        for op in SHIFT_OPS:
            actual_shifts = self.shift_amounts[op]
            assert actual_shifts == expected_shifts, (
                f"Coverage gap for {op.name} shift amounts: "
                f"missing {sorted(expected_shifts - actual_shifts)}"
            )

    def summary(self) -> str:
        ops_covered = sum(1 for op in AluOp if self.operation_counts[op] > 0)
        operations = ", ".join(f"{op.name}={self.operation_counts[op]}" for op in AluOp)
        flags = []
        for flag in FLAG_NAMES:
            actual = sum(len(self.flag_bins[flag][op]) for op in AluOp)
            expected = sum(len(self.expected_flag_bins(op)[flag]) for op in AluOp)
            flags.append(f"{flag}={actual}/{expected}")
        shifts = ", ".join(
            f"{op.name}={len(self.shift_amounts[op])}/{SHAMT_MASK + 1}"
            for op in SHIFT_OPS
        )
        return (
            f"cases={self.case_count}, opcodes={ops_covered}/{len(AluOp)}, "
            f"operations=[{operations}], "
            f"flags=[{', '.join(flags)}], shifts=[{shifts}]"
        )


SUITE_COVERAGE = FunctionalCoverage()


def sample_operand(rng: random.Random) -> int:
    """Gewichtetes Constrained Random mit bevorzugten Corner Cases"""
    if rng.random() < CORNER_CASE_PROB:
        return rng.choice(CORNER_VALUES)
    return rng.randint(0, MASK)


async def drive_and_check(dut, a: int, b: int, op: AluOp, context: str) -> None:
    dut.a_i.value = a
    dut.b_i.value = b
    dut.op_i.value = int(op)

    await Timer(STEP_DELAY_NS, unit="ns")

    exp = alu_reference_model(a, b, op)

    got_res = int(dut.result_o.value)
    assert got_res == exp.result, (
        f"{context} [{op.name}] a=0x{a:0{HEX_WIDTH}X}, b=0x{b:0{HEX_WIDTH}X}: "
        f"got 0x{got_res:0{HEX_WIDTH}X}, expected 0x{exp.result:0{HEX_WIDTH}X}"
    )
    assert int(dut.zero_o.value) == exp.zero, f"{context} [{op.name}] zero_o mismatch"
    assert int(dut.negative_o.value) == exp.negative, (
        f"{context} [{op.name}] negative_o mismatch"
    )
    assert int(dut.carry_o.value) == exp.carry, (
        f"{context} [{op.name}] carry_o mismatch"
    )
    assert int(dut.overflow_o.value) == exp.overflow, (
        f"{context} [{op.name}] overflow_o mismatch"
    )

    SUITE_COVERAGE.record(op, b, exp)


@cocotb.test()
async def test_directed_corner_cases(dut):
    """Prüft Corner-Case-Paare und alle Shift-Weiten mit gesetzten oberen Bits"""
    case_index = 0
    for op in AluOp:
        for a in CORNER_VALUES:
            for b in CORNER_VALUES:
                await drive_and_check(
                    dut, a, b, op, context=f"directed corner case={case_index}"
                )
                case_index += 1

    for op in SHIFT_OPS:
        for a in CORNER_VALUES:
            for shamt in range(SHAMT_MASK + 1):
                for upper_bits in (0, UPPER_B_MASK):
                    b = upper_bits | shamt
                    await drive_and_check(
                        dut,
                        a,
                        b,
                        op,
                        context=f"directed shift case={case_index} shamt={shamt}",
                    )
                    case_index += 1

    SUITE_COVERAGE.assert_complete()
    dut._log.info(f"Directed coverage verified: {SUITE_COVERAGE.summary()}")


@cocotb.test()
async def test_constrained_random(dut):
    """Prüft gewichtete Zufallsvektoren gegen das Python-Referenzmodell"""
    rng = random.Random(RANDOM_SEED)
    ops = list(AluOp)

    for case_index in range(RANDOM_TEST_COUNT):
        op = rng.choice(ops)
        a = sample_operand(rng)
        b = (
            rng.choice(SHIFT_BOUNDARIES)
            if (op in SHIFT_OPS and rng.random() < SHIFT_BOUNDARY_PROB)
            else sample_operand(rng)
        )
        await drive_and_check(
            dut,
            a,
            b,
            op,
            context=f"random seed={RANDOM_SEED} case={case_index + 1}/{RANDOM_TEST_COUNT}",
        )

    dut._log.info(f"Total suite coverage: {SUITE_COVERAGE.summary()}")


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
        waves=ENABLE_WAVES,
    )
    runner.test(
        test_module="test_alu",
        hdl_toplevel="riscv_alu",
        waves=ENABLE_WAVES,
    )
