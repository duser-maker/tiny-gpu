import cocotb

from .test_matmul import run_matmul


DATA = (
    # A，2×3
    1, 2, 3,
    4, 5, 6,

    # B，3×4
    1, 2, 3, 4,
    5, 6, 7, 8,
    9, 10, 11, 12,
)


@cocotb.test()
async def test_matmul_rect(dut):
    await run_matmul(dut, m=2, n=4, k=3, data=DATA, use_mac=False)


@cocotb.test()
async def test_matmul_rect_mac(dut):
    await run_matmul(dut, m=2, n=4, k=3, data=DATA, use_mac=True)