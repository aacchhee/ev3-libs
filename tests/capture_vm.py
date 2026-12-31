"""Run the recorder subset of a compiled RBF against a virtual clock and files."""

import math
import struct

import ev3_dc as ev

from rbf import IMAGE, THREAD
from tests.test_until import MOVES, JUMPS as BRANCHES, SUMS

JUMPS = BRANCHES | {ev.opJr_Lteq16: ("h", int.__le__)}

COPIES = MOVES | {ev.opMove16_8: "hb", ev.opMove16_32: "hi", ev.opMove32_16: "ih"}


def execute(image, *, motor=True, sensors=None):
    """Sensors are a type and a raw reading, by time in milliseconds, for each port from 1."""
    _, _, _, count, shared = IMAGE.unpack_from(image)
    headers = [THREAD.unpack_from(image, IMAGE.size + i * THREAD.size) for i in range(count)]
    memory = bytearray(shared)
    locals_ = [bytearray(h[3]) for h in headers]
    tasks = {0: (headers[0][0], 0)}
    now, files, arrays, scans = 0, {}, {}, []
    pc, local = 0, None

    def place():
        nonlocal pc
        tag = image[pc]
        pc += 1
        if not tag & 64:
            raise AssertionError(f"expected address at {pc-1}")
        data = memory if tag & 32 else local
        if tag & 128:
            n = 1 << ((tag & 3) - 1)
            pc += n
            return data, int.from_bytes(image[pc-n:pc], "little")
        return data, tag & 31

    def read(kind="i"):
        nonlocal pc
        tag = image[pc]
        if tag & 64:
            return struct.unpack_from("<" + kind, *place())[0]
        pc += 1
        if tag < 128:
            return tag - 64 if tag & 32 else tag
        n = 1 << ((tag & 3) - 1)
        pc += n
        raw = image[pc-n:pc]
        return struct.unpack("<f", raw)[0] if kind == "f" else int.from_bytes(raw, "little", signed=True)

    def write(kind, value):
        struct.pack_into("<" + kind, *place(), value if kind == "f" else int(value))

    def string():
        nonlocal pc
        if image[pc] == 128:
            end = image.index(0, pc + 1)
            value = image[pc+1:end]
            pc = end + 1
            return value
        data, start = place()
        return bytes(data[start:data.index(0, start)])

    def put(value):
        data, start = place()
        struct.pack_into(f"{len(value)+1}s", data, start, value)

    for _ in range(100000):
        if not tasks:
            return files, memory[3], scans
        now = min(due for _, due in tasks.values())
        for task in sorted(tasks):
            if task not in tasks or tasks[task][1] > now:
                continue
            pc, due = tasks[task]
            local = locals_[task]
            for _ in range(200):
                op = image[pc:pc+1]
                pc += 1
                if op == ev.opObject_End:
                    del tasks[task]
                    break
                if op == ev.opSleep:
                    break
                if op in (ev.opObject_Start, ev.opObject_Stop):
                    index = read() - 1
                    if op == ev.opObject_Start:
                        tasks[index] = (headers[index][0], now)
                    else:
                        tasks.pop(index, None)
                elif op in COPIES:
                    src, dest = COPIES[op]
                    write(dest, read(src))
                elif op in SUMS:
                    kind, f = SUMS[op]
                    write(kind, f(read(kind), read(kind)))
                elif op in JUMPS or op in (ev.opJr, ev.opJr_Nan, ev.opJr_True, ev.opJr_False):
                    if op in JUMPS:
                        kind, f = JUMPS[op]
                        go = f(read(kind), read(kind))
                    else:
                        go = (True if op == ev.opJr else math.isnan(read("f")) if op == ev.opJr_Nan
                              else bool(read("b")) == (op == ev.opJr_True))
                    offset = read()
                    if go:
                        pc += offset
                elif op == ev.opTimer_Read:
                    write("i", now + 10000)
                elif op == ev.opTimer_Wait:
                    write("i", now + read())
                elif op == ev.opTimer_Ready:
                    due = max(now, read())
                    if due > now:
                        break
                elif op == ev.opMemory_Usage:
                    write("i", 6000)
                    write("i", 6000)
                elif op == ev.opFilename:
                    read("b")
                    write("b", string() in files)
                elif op == ev.opArray:
                    kind = {ev.CREATE32[0]: "i", ev.CREATE16[0]: "h"}[read("b")]
                    handle = len(arrays) + 1
                    arrays[handle] = kind, [None] * read()
                    write("h", handle)
                elif op in (ev.opArray_Read, ev.opArray_Write):
                    kind, data = arrays[read("h")]
                    index = read()
                    if op == ev.opArray_Read:
                        write(kind, data[index])
                    else:
                        data[index] = read(kind)
                elif op == ev.opInput_Device:
                    read("b"), read("b")
                    port = read("b")
                    write("b", sensors[port + 1][0] if port < 4 else 7 if motor else 126)
                    write("b", 0)
                elif op == ev.opInput_ReadExt:
                    _, port, _, _, _, count = (read("b") for _ in range(6))
                    for _ in range(count):
                        write("i", sensors[port + 1][1](now))
                elif op == ev.opInput_Test:
                    read("b"), read("b")
                    write("b", 0)
                elif op == ev.opOutput_Get_Count:
                    read("b"), read("b")
                    scans.append(now)
                    write("i", -now)
                elif op == ev.opFile:
                    action = read("b")
                    if action == ev.OPEN_WRITE[0]:
                        files[string().split(b"/")[-1].decode()] = bytearray()
                        write("h", len(files))
                    else:
                        body = list(files.values())[read("h")-1]
                        if action == ev.WRITE_TEXT[0]:
                            read("b")
                            body.extend(string())
                        elif action == ev.WRITE_BYTES[0]:
                            n = read()
                            data, start = place()
                            body.extend(data[start:start+n])
                        elif action != ev.CLOSE[0]:
                            raise AssertionError(action)
                elif op == ev.opStrings:
                    action = read("b")
                    if action == ev.ADD[0]:
                        put(string() + string())
                    elif action == ev.DUPLICATE[0]:
                        put(string())
                    elif action == ev.GET_SIZE[0]:
                        write("h", len(string()))
                    elif action in (ev.NUMBER_FORMATTED[0], ev.VALUE_FORMATTED[0]):
                        number = read("i" if action == ev.NUMBER_FORMATTED[0] else "f")
                        put((string() % number)[:read("b")-1])
                    else:
                        raise AssertionError(action)
                elif op == ev.opSound:
                    if read("b") == ev.TONE[0]:
                        read("b"), read("h"), read("h")
                elif op == ev.opUI_Draw:
                    if read("b") == ev.TEXT[0]:
                        read("b"), read("h"), read("h"), string()
                elif op == ev.opMath:
                    action = read("b")
                    write("f", {ev.FLOOR[0]: math.floor, ev.ROUND[0]: round}[action](read("f")))
                else:
                    raise AssertionError(f"unknown opcode {op.hex()} at {pc-1}")
            if task in tasks:
                tasks[task] = pc, due
    raise AssertionError("recorder did not finish")
