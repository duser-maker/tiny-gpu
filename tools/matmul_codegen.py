from dataclasses import dataclass

from .assembler import assemble


@dataclass
class MatmulProgram:
    words: list[int]   # 程序内存中的机器码
    threads: int       # 每个线程算一个 C 元素
    output_base: int   # C 在数据内存中的起始地址


def generate_matmul(m, n, k, *, use_mac=False):
    """生成 A[M, K] × B[K, N] 的 tiny-gpu 程序。"""
    if any(type(dim) is not int or dim <= 0 for dim in (m, n, k)):
        raise ValueError("M、N、K 必须是正整数")

    # A 从地址 0 开始，B 紧跟 A，C 紧跟 B。
    base_b = m * k
    base_c = base_b + k * n
    threads = m * n

    if base_c + threads > 256:
        raise ValueError("A、B、C 合计超过 256 个数据内存单元")

    # 当前 RTL 用最后一个线程槽位的 next_pc 更新 PC。
    # 第一版仅支持完整的 4 线程块。
    if threads % 4:
        raise ValueError("当前实现要求 M × N 是 4 的倍数")

    # R2 保存 N。K=N 时共用 R2，复用原来的 2×2 指令序列。
    if k == n:
        k_reg = "R2"
        k_setup = ""
        product_reg = "R12"
    else:
        k_reg = "R12"
        k_setup = f"CONST R12, #{k}"
        # R12 已保存 K。乘法读完 R10 后，可以把乘积写回 R10。
        product_reg = "R10"

    if use_mac:
        accumulate = "MAC R8, R10, R11"
    else:
        accumulate = f"MUL {product_reg}, R10, R11\nADD R8, R8, {product_reg}"

    source = f"""
        ; 全局线程号 i = 块号 × 块大小 + 块内线程号
        MUL R0, %blockIdx, %blockDim
        ADD R0, R0, %threadIdx

        CONST R1, #1
        CONST R2, #{n}
        CONST R3, #0
        CONST R4, #{base_b}
        CONST R5, #{base_c}

        ; row = i // N, col = i % N
        DIV R6, R0, R2
        MUL R7, R6, R2
        SUB R7, R0, R7
        CONST R8, #0       ; 累加器
        CONST R9, #0       ; 内循环索引 depth
        {k_setup}

    LOOP:
        ; A[row, depth] 的地址是 baseA + row * K + depth
        MUL R10, R6, {k_reg}
        ADD R10, R10, R9
        ADD R10, R10, R3
        LDR R10, R10

        ; B[depth, col] 的地址是 baseB + depth * N + col
        MUL R11, R9, R2
        ADD R11, R11, R7
        ADD R11, R11, R4
        LDR R11, R11

        {accumulate}
        ADD R9, R9, R1
        CMP R9, {k_reg}
        BRn LOOP

        ; C[row, col] 的地址是 baseC + i
        ADD R9, R5, R0
        STR R9, R8
        RET
    """
    return MatmulProgram(assemble(source), threads, base_c)