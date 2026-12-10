from __future__ import annotations

from dataclasses import dataclass

UECP_START = 0xFE
UECP_STOP = 0xFF
UECP_ESCAPE = 0xFD
UECP_MAX_MESSAGE_LENGTH = 255


class UECPFrameError(ValueError):
    """Raised when a UECP data frame is malformed or fails its CRC."""


@dataclass(frozen=True, slots=True)
class UECPFrame:
    site_address: int
    encoder_address: int
    sequence: int
    message: bytes


def crc16_uecp(data: bytes) -> int:
    """UECP CRC-16/CCITT calculation (polynomial 0x1021, init FFFF, xorout FFFF)."""
    if not isinstance(data, bytes):
        raise TypeError("UECP CRC input must be bytes")
    crc = 0xFFFF
    for value in data:
        crc ^= value << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc ^ 0xFFFF


def _stuff(data: bytes) -> bytes:
    result = bytearray()
    for value in data:
        if value == UECP_ESCAPE:
            result.extend((UECP_ESCAPE, 0x00))
        elif value == UECP_START:
            result.extend((UECP_ESCAPE, 0x01))
        elif value == UECP_STOP:
            result.extend((UECP_ESCAPE, 0x02))
        else:
            result.append(value)
    return bytes(result)


def _unstuff(data: bytes) -> bytes:
    result = bytearray()
    index = 0
    escapes = {0x00: UECP_ESCAPE, 0x01: UECP_START, 0x02: UECP_STOP}
    while index < len(data):
        value = data[index]
        if value != UECP_ESCAPE:
            if value in (UECP_START, UECP_STOP):
                raise UECPFrameError("Unescaped UECP frame delimiter inside frame")
            result.append(value)
            index += 1
            continue
        if index + 1 >= len(data):
            raise UECPFrameError("Incomplete UECP escape sequence")
        replacement = escapes.get(data[index + 1])
        if replacement is None:
            raise UECPFrameError("Invalid UECP escape sequence")
        result.append(replacement)
        index += 2
    return bytes(result)


def encode_frame(
    message: bytes,
    *,
    site_address: int = 0,
    encoder_address: int = 0,
    sequence: int = 0,
) -> bytes:
    """Encode one UECP data-link frame around an already-built message field.

    This function deliberately does not invent Message Element Codes (MECs).
    Callers must supply a message field built for the target encoder/UECP revision.
    """
    if not isinstance(message, bytes):
        raise TypeError("UECP message field must be bytes")
    if len(message) > UECP_MAX_MESSAGE_LENGTH:
        raise ValueError("UECP message field cannot exceed 255 bytes")
    if not 0 <= site_address <= 0x3FF:
        raise ValueError("UECP site address must be between 0 and 1023")
    if not 0 <= encoder_address <= 0x3F:
        raise ValueError("UECP encoder address must be between 0 and 63")
    if not 0 <= sequence <= 0xFF:
        raise ValueError("UECP sequence counter must be between 0 and 255")

    address = (site_address << 6) | encoder_address
    body = bytes((
        (address >> 8) & 0xFF,
        address & 0xFF,
        sequence,
        len(message),
    )) + message
    checksum = crc16_uecp(body)
    body += bytes(((checksum >> 8) & 0xFF, checksum & 0xFF))
    return bytes((UECP_START,)) + _stuff(body) + bytes((UECP_STOP,))


def decode_frame(frame: bytes) -> UECPFrame:
    """Validate and decode one complete UECP data-link frame."""
    if not isinstance(frame, bytes):
        raise TypeError("UECP frame must be bytes")
    if len(frame) < 7 or frame[0] != UECP_START or frame[-1] != UECP_STOP:
        raise UECPFrameError("Invalid UECP frame delimiters or frame length")

    body = _unstuff(frame[1:-1])
    if len(body) < 6:
        raise UECPFrameError("UECP frame body is too short")

    message_length = body[3]
    expected_length = 4 + message_length + 2
    if len(body) != expected_length:
        raise UECPFrameError(
            f"UECP message length mismatch: expected {expected_length} body bytes, got {len(body)}"
        )

    content, received_crc = body[:-2], (body[-2] << 8) | body[-1]
    calculated_crc = crc16_uecp(content)
    if received_crc != calculated_crc:
        raise UECPFrameError(
            f"UECP CRC mismatch: received 0x{received_crc:04X}, calculated 0x{calculated_crc:04X}"
        )

    address = (body[0] << 8) | body[1]
    return UECPFrame(
        site_address=(address >> 6) & 0x3FF,
        encoder_address=address & 0x3F,
        sequence=body[2],
        message=body[4:-2],
    )
