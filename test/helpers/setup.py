from typing import List

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

from .memory import Memory


async def setup(
    dut,
    program_memory: Memory,
    program: List[int],
    data_memory: Memory,
    data: List[int],
    threads: int,
):
    dut.start.value = 0
    dut.device_control_write_enable.value = 0
    dut.device_control_data.value = 0
    dut.reset.value = 1

    clock = Clock(dut.clk, 25, units="us")
    cocotb.start_soon(clock.start())

    for _ in range(2):
        await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.reset.value = 0

    program_memory.load(program)
    data_memory.load(data)

    dut.device_control_data.value = threads
    dut.device_control_write_enable.value = 1
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)

    dut.device_control_write_enable.value = 0
    dut.start.value = 1