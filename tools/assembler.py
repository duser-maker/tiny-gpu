# 这五条算术指令都使用 Rd、Rs、Rt 三个寄存器字段。
ARITHMETIC={
    "ADD": 0x3,
    "SUB": 0x4,
    "MUL": 0x5,
    "DIV": 0x6,
    "MAC": 0xA,
}


REGISTERS = {f"R{i}": i for i in range(16)}
REGISTERS.update({
    "%BLOCKIDX": 13,
    "%BLOCKDIM": 14,
    "%THREADIDX": 15,
})


#程序内存地址是8位，每个地址存一条16位指令
PROGRAM_WORDS=256


def _register(text,*,writable=False):
    """把寄存器名换成四位编号。"""
    key=text.upper()
    if key not in REGISTERS:
        raise ValueError(f"未知寄存器 {text!r}")

    index=REGISTERS[key]
    if writable and index>=13:
        raise ValueError(f"不能写入只读寄存器 {text!r}")
    return index



def _operands(text, count):
    """按逗号拆分操作数，同时检查数量和空字段。"""
    values = [item.strip() for item in text.split(",")] if text else []
    if len(values) != count or any(not item for item in values):
        raise ValueError(f"需要 {count} 个操作数")
    return values


def _encode(instruction, labels, program_size):
    """把单条汇编指令编码成一个 16 位整数。"""
    parts = instruction.split(maxsplit=1)
    mnemonic = parts[0].upper()
    args = parts[1] if len(parts) == 2 else ""

    if mnemonic in ARITHMETIC:
        rd, rs, rt = _operands(args, 3)
        # [15:12] opcode | [11:8] Rd | [7:4] Rs | [3:0] Rt
        return (
            (ARITHMETIC[mnemonic] << 12)
            | (_register(rd, writable=True) << 8)
            | (_register(rs) << 4)
            | _register(rt)
        )

    if mnemonic == "CONST":
        rd, text = _operands(args, 2)
        # #2 是十进制，#0x10 是十六进制。
        immediate = int(text.removeprefix("#"), 0)
        if not 0 <= immediate <= 255:
            raise ValueError("CONST 立即数必须在 0 到 255 之间")
        return 0x9000 | (_register(rd, writable=True) << 8) | immediate

    if mnemonic == "LDR":
        rd, rs = _operands(args, 2)
        # 用 Rs 里的地址读内存，结果写入 Rd。
        return 0x7000 | (_register(rd, writable=True) << 8) | (_register(rs) << 4)

    if mnemonic in ("CMP", "STR"):
        rs, rt = _operands(args, 2)
        # 两条指令都没有 Rd。STR 用 Rs 作地址，Rt 作数据。
        opcode = 0x2 if mnemonic == "CMP" else 0x8
        return (opcode << 12) | (_register(rs) << 4) | _register(rt)

    if mnemonic == "BRN":
        (label,) = _operands(args, 1)
        if label not in labels or labels[label] >= program_size:
            raise ValueError(f"标签 {label!r} 没有指向一条指令")
        # 低八位放目标指令地址。
        return 0x1800 | labels[label]

    if mnemonic in ("NOP", "RET"):
        _operands(args, 0)
        return 0x0000 if mnemonic == "NOP" else 0xF000

    raise ValueError(f"未知指令 {mnemonic!r}")


def assemble(source):
    """把汇编源码变成可装入程序内存的机器码列表。"""
    labels = {}
    instructions = []

    # 第一遍确定指令地址。标签、空行和注释不占地址。
    for line_no, raw in enumerate(source.splitlines(), 1):
        line = raw.split(";", 1)[0].strip()
        if ":" in line:
            label, line = (part.strip() for part in line.split(":", 1))
            if not label.isidentifier() or label in labels:
                raise ValueError(f"第 {line_no} 行：无效或重复的标签 {label!r}")
            labels[label] = len(instructions)

        if line:
            if len(instructions) == PROGRAM_WORDS:
                raise ValueError(f"第 {line_no} 行：程序超过 256 条指令")
            instructions.append((line_no, line))

    # 第二遍使用完整的标签表编码，所以前向和后向跳转都能解析。
    words = []
    for line_no, instruction in instructions:
        try:
            words.append(_encode(instruction, labels, len(instructions)))
        except ValueError as error:
            raise ValueError(f"第 {line_no} 行：{error}") from error
    return words