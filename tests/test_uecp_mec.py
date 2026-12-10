import unittest

from app.rds.mec import (
    UECPMessageError,
    build_message_field,
    build_ps_element,
    build_rt_element,
)


class UECPMessageElementTests(unittest.TestCase):
    def test_ps_element_is_eight_printable_ascii_bytes(self):
        self.assertEqual(
            build_ps_element("RADIO"),
            bytes((0x02, 0x00, 0x00)) + b"RADIO   ",
        )

    def test_ps_element_supports_explicit_data_set_and_psn(self):
        self.assertEqual(
            build_ps_element("TEST FM", data_set=2, program_service=7),
            bytes((0x02, 0x02, 0x07)) + b"TEST FM ",
        )

    def test_ps_rejects_long_or_non_ascii_names(self):
        with self.assertRaises(UECPMessageError):
            build_ps_element("TOO LONG NAME")
        with self.assertRaises(UECPMessageError):
            build_ps_element("RADIÖ")

    def test_rt_element_contains_control_byte_and_text(self):
        self.assertEqual(
            build_rt_element(
                "Artist - Song",
                buffer_configuration=2,
                transmissions=3,
                toggle_ab=True,
            ),
            bytes((0x0A, 0x00, 0x00, 14, 0x47)) + b"Artist - Song",
        )

    def test_rt_empty_text_clears_buffer(self):
        self.assertEqual(build_rt_element(""), bytes((0x0A, 0x00, 0x00, 0x00)))

    def test_rt_rejects_overlong_and_non_ascii_text(self):
        with self.assertRaises(UECPMessageError):
            build_rt_element("x" * 65)
        with self.assertRaises(UECPMessageError):
            build_rt_element("Beyoncé")

    def test_rt_rejects_invalid_control_fields(self):
        with self.assertRaises(UECPMessageError):
            build_rt_element("Song", buffer_configuration=4)
        with self.assertRaises(UECPMessageError):
            build_rt_element("Song", transmissions=16)

    def test_message_field_joins_complete_elements(self):
        ps = build_ps_element("RADIO")
        rt = build_rt_element("Artist - Song")
        self.assertEqual(build_message_field(ps, rt), ps + rt)

    def test_message_field_enforces_frame_limit(self):
        with self.assertRaises(UECPMessageError):
            build_message_field(b"x" * 256)


if ( __name__ == "__main__"):
    unittest.main()
