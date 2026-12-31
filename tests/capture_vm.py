"""Run a compiled RBF without hardware, against a virtual clock and files."""

import math
import random
import struct

import ev3_dc as ev

from rbf import IMAGE, THREAD
from tests.test_until import MOVES, JUMPS as BRANCHES, SUMS

JUMPS = BRANCHES | {getattr(ev, f"opJr_{name}16"): ("h", f) for name, f in (
    ("Eq", int.__eq__), ("Neq", int.__ne__), ("Lt", int.__lt__), ("Gt", int.__gt__), ("Lteq", int.__le__),
    ("Gteq", int.__ge__))}

MATH = {ev.FLOOR[0]: math.floor, ev.CEIL[0]: math.ceil, ev.ROUND[0]: round, ev.ABS[0]: abs, ev.SQRT[0]: math.sqrt,
        ev.ATAN[0]: lambda x: math.degrees(math.atan(x)), ev.SIN[0]: lambda x: math.sin(math.radians(x)),
        ev.COS[0]: lambda x: math.cos(math.radians(x)),
        ev.LN[0]: math.log, ev.EXP[0]: math.exp, ev.POW[0]: math.pow, ev.MOD[0]: math.fmod}
DRAWN = {ev.CLEAN[0]: 0, ev.SELECT_FONT[0]: 1, ev.FILLRECT[0]: 5, ev.LINE[0]: 5, ev.PIXEL[0]: 3, ev.CIRCLE[0]: 4,
         ev.FILLCIRCLE[0]: 4, ev.SCROLL[0]: 1, ev.UPDATE[0]: 0}
COPIES = MOVES | {ev.opMove8_32: "bi", ev.opMove32_8: "ib", ev.opMove8_F: "bf", ev.opMove16_F: "hf",
                  ev.opMove16_8: "hb", ev.opMove16_32: "hi", ev.opMove32_16: "ih"}


WHOLE = {ev.opAnd32: int.__and__, ev.opOr32: int.__or__, ev.opXor32: int.__xor__,
         ev.opDiv32: lambda a, b: abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)}


def execute(image, *, motor=True, sensors=None, shown=None):
    """Return the files, the result code and the motor readings.

    Sensors are a type and a raw reading, by time in milliseconds, for each port from 1.
    Texts on the screen go to the list shown.
    """
    _, _, _, count, shared = IMAGE.unpack_from(image)
    headers = [THREAD.unpack_from(image, IMAGE.size + i * THREAD.size) for i in range(count)]
    memory = bytearray(shared)
    locals_ = [bytearray(h[3]) for h in headers]
    tasks = {0: (headers[0][0], 0)}
    now, files, arrays, scans = 0, {}, {}, []
    pc, local, chance = 0, None, random.Random(1)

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
        data, start = place()
        if kind == "f":
            struct.pack_into("<f", data, start, value)
        else:               # a DATA8 keeps the lowest byte
            size = struct.calcsize(kind)
            data[start:start+size] = (int(value) % 256 ** size).to_bytes(size, "little")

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
                elif op in (ev.opAdd16, ev.opDiv16):
                    a, b = read("h"), read("h")
                    write("h", a + b if op == ev.opAdd16 else a // b)
                elif op == ev.opRead32:
                    data, start = place()
                    write("i", struct.unpack_from("<i", data, start + 4 * read("h"))[0])
                elif op == ev.opRead8:
                    data, start = place()
                    write("b", struct.unpack_from("<b", data, start + read("b"))[0])
                elif op == ev.opRandom:
                    write("h", chance.randint(read("h"), read("h")))
                elif op == ev.opUI_Button:
                    read("b"), read("b")
                    write("b", 0)
                elif op in WHOLE:
                    write("i", WHOLE[op](read("i"), read("i")))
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
                    action = read("b")
                    if action == ev.READ_CONTENT[0]:
                        _, data, start, size = read("h"), arrays[read("h")][1], read(), read()
                        body, at = place()
                        for i in range(0, size, 4):     # the firmware puts zeros after the end
                            word = (start + i) // 4
                            struct.pack_into("<i", body, at + i, data[word] or 0 if word < len(data) else 0)
                        continue
                    kind = {ev.CREATE32[0]: "i", ev.CREATE16[0]: "h", ev.CREATEF[0]: "f"}[action]
                    handle = len(arrays) + 1
                    arrays[handle] = kind, [None] * read()
                    write("h", handle)
                elif op in (ev.opArray_Read, ev.opArray_Write):
                    kind, data = arrays[read("h")]
                    index = read()
                    if op == ev.opArray_Read:
                        write(kind, data[index])
                    else:
                        data += [None] * (index + 1 - len(data))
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
                    if action == ev.COMPARE[0]:
                        write("b", string() == string())
                    elif action == ev.ADD[0]:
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
                    action = read("b")
                    if action != ev.TEXT[0]:
                        for _ in range(DRAWN[action]):
                            read()
                    else:
                        read("b"), read("h"), read("h")
                        said = string()
                        if shown is not None:
                            shown.append(said.decode("latin-1"))
                elif op == ev.opMath:
                    action = read("b")
                    write("f", MATH[action](read("f"), *([read("f")] if action in (ev.POW[0], ev.MOD[0]) else ())))
                else:
                    raise AssertionError(f"unknown opcode {op.hex()} at {pc-1}")
            if task in tasks:
                tasks[task] = pc, due
    raise AssertionError("recorder did not finish")
