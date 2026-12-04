import random
from pathlib import Path

import cocotb
from cocotb.runner import get_runner
from cocotb.triggers import Timer

from model import MASK, SHAMT_MASK, XLEN, AluOp, alu_reference_model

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
