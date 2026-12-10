"""UECP Message Element Code builders for common RDS fields.

These functions build message-field elements only. Wrap their returned bytes
with app.rds.uecp.encode_frame() before sending them to an encoder. Text is
restricted to printable ASCII until RDS character-table support is added.
"""
from __future__ import annotations

MEC_PS = 0x02
MEC_RT = 0x0A
MAX_MESSAGE_FIELD_LENGTH = 255
MAX_RADIO_TEXT_LENGTH = 64


class UECPMessageError(ValueError):
    """Raised when a UECP message element contains invalid field data."""


def _validate_addressing(data_set: int, program_service: int) -> None:
    if not 0 <= data_set <= 0xFF:
        raise UECPMessageError("Data set number must be between 0 and 255.")
    if not 0 <= program_service <= 0xFF:
        raise UECPMessageError("Programme service number must be between 0 and 255.")


def _printable_ascii(value: str, field_name: str) -> bytes:
    if not isinstance(value, str):
        raise TypeError(f"{field_name} must be a string.")
    try:
        encoded = value.encode("ascii")
    except UnicodeEncodeError as exc:
        raise UECPMessageError(
            f"{field_name} currently supports printable ASCII characters only."
        ) from exc
    if any(byte < 0x20 or byte > 0x7E for byte in encoded):
        raise UECPMessageError(
            f"{field_name} must contain printable ASCII characters only."
        )
    return encoded


def build_ps_element(
    ps_name: str,
    *,
    data_set: int = 0,
    program_service: int = 0,
) -> bytes:
    """Build MEC 0x02: set an eight-character Program Service name."""
    _validate_addressing(data_set, program_service)
    encoded = _printable_ascii(ps_name, "PS name")
    if len(encoded) > 8:
        raise UECPMessageError("PS name cannot exceed eight characters.")
    encoded = encoded.ljust(8, b" ")
    return bytes((MEC_PS, data_set, program_service)) + encoded


def build_rt_element(
    radio_text: str,
    *,
    data_set: int = 0,
    program_service: int = 0,
    buffer_configuration: int = 0,
    transmissions: int = 0,
    toggle_ab: bool = True,
) -> bytes:
    """Build MEC 0x0A: set RadioText and its buffer-control byte.

    buffer_configuration is the two-bit buffer selector (0..3).
    transmissions is the four-bit transmission-count field (0..15).
    toggle_ab controls the RadioText A/B flag request.
    Empty text emits a zero-length element to clear the selected buffer.
    """
    _validate_addressing(data_set, program_service)
    if not 0 <= buffer_configuration <= 3:
        raise UECPMessageError("RadioText buffer configuration must be 0..3.")
    if not 0 <= transmissions <= 15:
        raise UECPMessageError("RadioText transmissions must be 0..15.")
    if not isinstance(toggle_ab, bool):
        raise UECPMessageError("RadioText A/B toggle must be a boolean.")

    encoded = _printable_ascii(radio_text, "RadioText")
    if len(encoded) > MAX_RADIO_TEXT_LENGTH:
        raise UECPMessageError("RadioText cannot exceed 64 characters.")
    if not encoded:
        return bytes((MEC_RT, data_set, program_service, 0))

    control = (buffer_configuration << 5) | (transmissions << 1) | int(toggle_ab)
    element_data = bytes((control,)) + encoded
    return bytes((MEC_RT, data_set, program_service, len(element_data))) + element_data


def build_message_field(*elements: bytes) -> bytes:
    """Join complete MEC elements into one UECP message field."""
    if not elements:
        raise UECPMessageError("At least one UECP message element is required.")
    if any(not isinstance(element, bytes) or not element for element in elements):
        raise UECPMessageError("Each UECP message element must be non-empty bytes.")
    message = b"".join(elements)
    if len(message) > MAX_MESSAGE_FIELD_LENGTH:
        raise UECPMessageError("UECP message field cannot exceed 255 bytes.")
    return message
