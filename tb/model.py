# SPDX-License-Identifier: Apache-2.0
from dataclasses import dataclass
from enum import IntEnum

XLEN = 32
MASK = (1 << XLEN) - 1
SHAMT_W = (XLEN - 1).bit_length()
SHAMT_MASK = (1 << SHAMT_W) - 1


class AluOp(IntEnum):
    ADD = 0b0000
    SUB = 0b1000
    SLL = 0b0001
    SLT = 0b0010
    SLTU = 0b0011
    XOR = 0b0100
    SRL = 0b0101
    SRA = 0b1101
    OR = 0b0110
    AND = 0b0111


@dataclass(frozen=True)
class AluExpected:
    result: int
    zero: int
    negative: int
    carry: int
    overflow: int


def to_signed(val: int) -> int:
    val &= MASK
    sign_bit = 1 << (XLEN - 1)
    return val - (1 << XLEN) if (val & sign_bit) else val


def alu_reference_model(a: int, b: int, op: AluOp) -> AluExpected:
    a &= MASK
    b &= MASK
    shamt = b & SHAMT_MASK
    carry = 0
    overflow = 0
    sign_bit = 1 << (XLEN - 1)

    match op:
        case AluOp.ADD:
            raw = a + b
            result = raw & MASK
            carry = (raw >> XLEN) & 1
            overflow = int(((a ^ result) & (b ^ result) & sign_bit) != 0)
        case AluOp.SUB:
            raw = a - b
            result = raw & MASK
            carry = int(a >= b)
            overflow = int(((a ^ b) & (a ^ result) & sign_bit) != 0)
        case AluOp.SLL:
            result = (a << shamt) & MASK
        case AluOp.SLT:
            result = int(to_signed(a) < to_signed(b))
        case AluOp.SLTU:
            result = int(a < b)
        case AluOp.XOR:
            result = a ^ b
        case AluOp.SRL:
            result = (a >> shamt) & MASK
        case AluOp.SRA:
            result = (to_signed(a) >> shamt) & MASK
        case AluOp.OR:
            result = a | b
        case AluOp.AND:
            result = a & b
        case _:
            result = 0

    return AluExpected(
        result=result,
        zero=int(result == 0),
        negative=int(result >> (XLEN - 1)) & 1,
        carry=carry,
        overflow=overflow,
    )
