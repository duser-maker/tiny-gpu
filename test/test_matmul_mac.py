import cocotb

from .test_matmul import run_matmul


@cocotb.test()
async def test_matmul_mac(dut):
    await run_matmul(dut, use_mac=True)


@cocotb.test()
async def test_matmul_mac_wraparound(dut):
    # C[0,0] = 125 * 2 + 2 * 3 = 256, which wraps to zero.
    await run_matmul(dut, use_mac=True, data=(125, 2, 255, 0, 2, 255, 3, 4))
