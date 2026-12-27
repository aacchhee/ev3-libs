"""Hardware adapters for Bluetooth and synchronous packet exchanges."""

import struct

import ev3_dc as ev
from ev3_dc.ev3 import _PhysicalEV3


class LinkError(OSError):
    """The reply cannot safely be associated with the outstanding request."""


class _Packets:
    def __init__(self, channel):
        self.channel = channel
        self.reply = None

    def gettimeout(self):
        return self.channel.timeoutMillis() / 1000

    def send(self, request):
        if self.reply is not None or request[4] not in (0, 1):
            raise LinkError("Expected one synchronous EV3 command")
        reply = bytes(self.channel.exchange(request))
        if (not 5 <= len(reply) <= 1024 or struct.unpack_from("<H", reply)[0] + 2 != len(reply)
                or reply[2:4] != request[2:4]):
            raise LinkError("Incomplete or unrelated EV3 reply")
        if request[4] == 1:
            if len(reply) < 7 or reply[4] not in (3, 5) or reply[5] != request[5]:
                raise LinkError("Incomplete or unrelated EV3 file reply")
            if reply[4] == 5 or reply[6] not in (0, 8):
                raise OSError(f"EV3 refused a file command (status 0x{reply[6]:02x})")
        elif reply[4] == 4:
            raise OSError("EV3 refused a direct command")
        elif reply[4] != 2 or len(reply) != 5 + (struct.unpack_from("<H", request, 5)[0] & 1023):
            raise LinkError("EV3 command returned unexpected data")
        self.reply = reply
        return len(request)

    def recv(self, size):
        reply, self.reply = self.reply, None
        if not reply or len(reply) > size:
            raise LinkError("Missing EV3 reply")
        return reply


class _PacketConnection(_PhysicalEV3):
    def __init__(self, channel):
        self._devices = set()  # The channel owns and closes this connection.
        self.channel = channel
        super().__init__(ev.BLUETOOTH, "PACKET")

    def connect_bluetooth(self):
        self._socket = _Packets(self.channel)


class PacketBrick(ev.FileSystem):
    """Reuse ev3_dc's battery, command encoding and filesystem implementation."""
    def __init__(self, channel):
        self._conn_owner = False
        self._verbosity = 0
        self._sync_mode = ev.SYNC
        self._physical_ev3 = _PacketConnection(channel)



def open_bluetooth(host):
    """Open an EV3 filesystem connection over Bluetooth."""
    return ev.FileSystem(protocol=ev.BLUETOOTH, host=host)


def send_tone(brick, volume, frequency, milliseconds):
    """Send one finite tone when the EV3 user slot is idle."""
    from rbf import Program
    from runner import _send, wait_idle

    wait_idle(brick, ())
    command = Program()
    command.emit(ev.opSound, ev.TONE, volume, frequency, milliseconds)
    _send(brick, command, 0)


def read_ports(brick):
    """Read the eight type IDs in one direct command, without changing modes."""
    from rbf import Program
    from runner import _send

    command = Program()
    for i, address in enumerate((16, 17, 18, 19, 0, 1, 2, 3)):
        command.emit(ev.opInput_Device, ev.GET_TYPEMODE, 0, address, ev.GVX(2*i), ev.GVX(2*i+1))
    return dict(zip("ABCD1234", _send(brick, command, 16)[::2]))
