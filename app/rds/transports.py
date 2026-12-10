from __future__ import annotations

import asyncio
import importlib
from typing import Protocol


class TransportError(RuntimeError):
    """Raised when an encoder transport cannot deliver a payload."""


class ByteTransport(Protocol):
    async def send(self, payload: bytes) -> None:
        """Send one already-encoded protocol payload."""


def _validate_payload(payload: bytes) -> None:
    if not isinstance(payload, bytes) or not payload:
        raise ValueError("Encoder payload must be non-empty bytes")


class TCPTransport:
    """One-shot TCP transport for protocol frames such as UECP."""

    def __init__(self, host: str, port: int, timeout: float = 5.0) -> None:
        if not host or not 1 <= int(port) <= 65535:
            raise ValueError("A host and valid TCP port are required")
        if not 0 < timeout <= 60:
            raise ValueError("Timeout must be greater than 0 and no more than 60 seconds")
        self.host, self.port, self.timeout = host, int(port), float(timeout)

    async def send(self, payload: bytes) -> None:
        _validate_payload(payload)
        writer: asyncio.StreamWriter | None = None
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port), timeout=self.timeout
            )
            del reader
            writer.write(payload)
            await asyncio.wait_for(writer.drain(), timeout=self.timeout)
        except (OSError, asyncio.TimeoutError) as exc:
            raise TransportError(f"TCP delivery to {self.host}:{self.port} failed: {exc}") from exc
        finally:
            if writer is not None:
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass


class UDPTransport:
    """One-datagram UDP transport for encoders configured for UDP input."""

    def __init__(self, host: str, port: int, timeout: float = 5.0) -> None:
        if not host or not 1 <= int(port) <= 65535:
            raise ValueError("A host and valid UDP port are required")
        if not 0 < timeout <= 60:
            raise ValueError("Timeout must be greater than 0 and no more than 60 seconds")
        self.host, self.port, self.timeout = host, int(port), float(timeout)

    async def send(self, payload: bytes) -> None:
        _validate_payload(payload)
        if len(payload) > 65507:
            raise ValueError("UDP payload exceeds the maximum supported datagram size")
        loop = asyncio.get_running_loop()
        transport: asyncio.DatagramTransport | None = None
        try:
            transport, _ = await asyncio.wait_for(
                loop.create_datagram_endpoint(
                    asyncio.DatagramProtocol, remote_addr=(self.host, self.port)
                ),
                timeout=self.timeout,
            )
            transport.sendto(payload)
        except (OSError, asyncio.TimeoutError) as exc:
            raise TransportError(f"UDP delivery to {self.host}:{self.port} failed: {exc}") from exc
        finally:
            if transport is not None:
                transport.close()


class SerialTransport:
    """Optional pySerial transport for RS-232 and USB virtual COM ports.

    The caller is responsible for providing bytes framed for the target encoder's
    documented protocol. The port is opened for each send so a failed device does
    not leave a stale handle in the application.
    """

    def __init__(
        self,
        port: str,
        baudrate: int = 9600,
        timeout: float = 2.0,
        write_timeout: float = 2.0,
    ) -> None:
        if not port:
            raise ValueError("A serial port name is required")
        if not 1 <= int(baudrate) <= 4_000_000:
            raise ValueError("Baud rate is outside the supported range")
        if not 0 < timeout <= 60 or not 0 < write_timeout <= 60:
            raise ValueError("Serial timeouts must be greater than 0 and no more than 60 seconds")
        self.port = port
        self.baudrate = int(baudrate)
        self.timeout = float(timeout)
        self.write_timeout = float(write_timeout)

    async def send(self, payload: bytes) -> None:
        _validate_payload(payload)
        try:
            await asyncio.to_thread(self._send_sync, payload)
        except ImportError as exc:
            raise TransportError(
                "Serial support requires pySerial; install it with 'pip install pyserial'"
            ) from exc
        except Exception as exc:
            raise TransportError(f"Serial delivery on {self.port} failed: {exc}") from exc

    def _send_sync(self, payload: bytes) -> None:
        serial = importlib.import_module("serial")
        with serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=self.timeout,
            write_timeout=self.write_timeout,
            xonxoff=False,
            rtscts=False,
            dsrdtr=False,
        ) as connection:
            written = connection.write(payload)
            connection.flush()
            if written != len(payload):
                raise OSError(f"Short serial write: {written} of {len(payload)} bytes")
