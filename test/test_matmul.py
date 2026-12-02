import cocotb
from cocotb.triggers import ReadOnly, RisingEdge

from tools.matmul_codegen import generate_matmul

from .helpers.format import format_cycle
from .helpers.logger import logger
from .helpers.memory import Memory
from .helpers.setup import setup


@cocotb.test()
async def test_matmul(dut):
    await run_matmul(dut, use_mac=False)


async def run_matmul(
    dut, *, use_mac, m=2, n=2, k=2, data=(1, 2, 3, 4, 1, 2, 3, 4)
):
    launch = generate_matmul(m, n, k, use_mac=use_mac)
    assert len(data) == m * k + k * n, "输入应按行主序依次装入 A 和 B"

    program_memory = Memory(
        dut=dut, addr_bits=8, data_bits=16, channels=1, name="program"
    )
    data_memory = Memory(
        dut=dut, addr_bits=8, data_bits=8, channels=4, name="data"
    )

    await setup(
        dut=dut,
        program_memory=program_memory,
        program=launch.words,
        data_memory=data_memory,
        data=data,
        threads=launch.threads,
    )

    memory_words = launch.output_base + launch.threads
    data_memory.display(memory_words)

    cycles = 0
    while dut.done.value != 1:
        assert cycles < 2000, "MatMul did not finish within 2000 cycles"
        data_memory.run()
        program_memory.run()

        await ReadOnly()
        format_cycle(dut, cycles, thread_id=1)
        await RisingEdge(dut.clk)
        cycles += 1

    variant = "MAC" if use_mac else "MUL+ADD"
    logger.info(f"Completed in {cycles} cycles")
    cocotb.log.info("%s program_words=%d cycles=%d", variant, len(launch.words), cycles)
    data_memory.display(memory_words)

    # 用 Python 独立算参考值，按当前指令语义只保留低八位。
    base_b = m * k
    for row in range(m):
        for col in range(n):
            expected = sum(
                data[row * k + depth] * data[base_b + depth * n + col]
                for depth in range(k)
            ) & 0xFF
            result = data_memory.memory[launch.output_base + row * n + col]
            assert result == expected, f"C[{row}, {col}]: expected {expected}, got {result}"