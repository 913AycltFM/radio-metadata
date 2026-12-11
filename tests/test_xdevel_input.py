import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main


class XdevelInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self, framing="newline"):
        return {
            "id": "xdevel-main",
            "name": "Xdevel Main",
            "input_type": "xdevel",
            "station_id": "main_fm",
            "enabled": True,
            "input_config": json.dumps({
                "xdevel_separator": " - ",
                "xdevel_framing": framing,
                "xdevel_port": 3603,
            }),
        }

    def test_listener_config_filter_skips_malformed_input_without_blocking_valid_peer(self):
        valid_tcp = self.source()
        malformed = self.source()
        malformed["id"] = "xdevel-bad-json"
        malformed["input_config"] = "{"
        non_object = self.source()
        non_object["id"] = "xdevel-non-object"
        non_object["input_config"] = "[]"
        udp = self.source()
        udp["id"] = "xdevel-udp"
        udp["input_config"] = json.dumps({"xdevel_protocol": "udp"})
        with patch("app.main.list_inputs", return_value=[malformed, non_object, valid_tcp, udp]), \
             patch("app.main.logger.warning") as warning:
            tcp_inputs = main._configured_xdevel_inputs("tcp")
            udp_inputs = main._configured_xdevel_inputs("udp")
        self.assertEqual([item["id"] for item in tcp_inputs], ["xdevel-main"])
        self.assertEqual([item["id"] for item in udp_inputs], ["xdevel-udp"])
        warning_text = " ".join(str(call) for call in warning.call_args_list)
        self.assertIn("xdevel-bad-json", warning_text)
        self.assertIn("xdevel-non-object", warning_text)

    def test_listener_config_filter_skips_invalid_ports_without_blocking_valid_peer(self):
        valid = self.source()
        invalid_json_number = self.source()
        invalid_json_number["id"] = "xdevel-bad-port"
        invalid_json_number["input_config"] = json.dumps({"xdevel_protocol": "tcp", "xdevel_port": "not-a-port"})
        out_of_range = self.source()
        out_of_range["id"] = "xdevel-out-of-range"
        out_of_range["input_config"] = json.dumps({"xdevel_protocol": "udp", "xdevel_port": 70000})
        with patch("app.main.list_inputs", return_value=[invalid_json_number, out_of_range, valid]), \
             patch("app.main.logger.warning") as warning:
            self.assertEqual([item["id"] for item in main._configured_xdevel_inputs("tcp")], ["xdevel-main"])
            self.assertEqual(main._configured_xdevel_inputs("udp"), [])
        self.assertGreaterEqual(warning.call_count, 2)

    def test_listener_config_filter_skips_unknown_protocol(self):
        invalid = self.source()
        invalid["input_config"] = json.dumps({"xdevel_protocol": "sctp"})
        with patch("app.main.list_inputs", return_value=[invalid]), \
             patch("app.main.logger.warning") as warning:
            self.assertEqual(main._configured_xdevel_inputs("tcp"), [])
            self.assertEqual(main._configured_xdevel_inputs("udp"), [])
        warning.assert_called()

    def test_configuration_requires_station_id(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="Xdevel", input_type="xdevel")

    def test_configuration_rejects_separator_with_line_break(self):
        with self.assertRaises(Exception):
            main.InputCreate(
                name="Xdevel", input_type="xdevel", station_id="main_fm",
                xdevel_separator="\n",
            )

    def test_input_payload_persists_tcp_settings(self):
        item = main.InputCreate(
            name="Xdevel", input_type="xdevel", station_id="main_fm",
            xdevel_port=3610, xdevel_separator=" - ", xdevel_framing="null",
        )
        payload = main.input_payload(item)
        self.assertEqual(payload["base_url"], "tcp://0.0.0.0:3610")
        config = json.loads(payload["input_config"])
        self.assertEqual(config["xdevel_port"], 3610)
        self.assertEqual(config["xdevel_framing"], "null")

    def test_input_payload_persists_udp_settings(self):
        item = main.InputCreate(name="Xdevel UDP", input_type="xdevel", station_id="main_fm", xdevel_protocol="udp", xdevel_port=3611)
        payload = main.input_payload(item)
        self.assertEqual(payload["base_url"], "udp://0.0.0.0:3611")
        config = json.loads(payload["input_config"])
        self.assertEqual(config["xdevel_protocol"], "udp")
        self.assertEqual(config["xdevel_port"], 3611)

    def test_rejects_invalid_transport(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="Xdevel", input_type="xdevel", station_id="main_fm", xdevel_protocol="sctp")

    def test_parses_artist_title_and_preserves_title_hyphens(self):
        parsed = main.parse_xdevel_line("Artist Name - Song - Remastered")
        self.assertEqual(parsed, {"artist": "Artist Name", "title": "Song - Remastered"})

    def test_parses_utf8_bom_and_crlf_wrapping(self):
        parsed = main.parse_xdevel_line(b"\xef\xbb\xbfArtist - T\xc3\xa9st\r\n")
        self.assertEqual(parsed["artist"], "Artist")
        self.assertEqual(parsed["title"], "T\u00e9st")

    def test_rejects_missing_artist_title_or_separator(self):
        for value in ("", "Artist only", " - Title", "Artist - "):
            with self.subTest(value=value), self.assertRaises(ValueError):
                main.parse_xdevel_line(value)

    def test_rejects_oversized_bytes_before_attempting_utf8_decode(self):
        with self.assertRaisesRegex(ValueError, "exceeds 64 KiB"):
            main.parse_xdevel_line(b"\xff" * 65537)

    def test_rejects_embedded_control_characters(self):
        for value in ("Artist\x00 - Song", "Artist - So\x01ng", "Artist - Song\x7f"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "control character"):
                main.parse_xdevel_line(value)

    def test_rejects_blank_or_control_character_separator(self):
        for separator in ("   ", "\t", " -\x00 "):
            with self.subTest(separator=separator), self.assertRaises(ValueError):
                main.InputCreate(
                    name="Xdevel", input_type="xdevel", station_id="main_fm",
                    xdevel_separator=separator,
                )

    async def test_udp_datagram_processes_one_artist_title_record(self):
        main.latest_stations.clear()
        source = self.source()
        source["input_config"] = json.dumps({"xdevel_protocol": "udp", "xdevel_separator": " - ", "xdevel_port": 3611})
        with patch("app.main.record_now_playing", return_value=True) as record, patch("app.main.dispatch_metadata", new_callable=AsyncMock) as dispatch:
            accepted = await main.process_xdevel_record(source, b"Artist from UDP - UDP Track")
        self.assertTrue(accepted)
        self.assertEqual(record.call_args.args[0]["artist"], "Artist from UDP")
        self.assertEqual(record.call_args.args[0]["title"], "UDP Track")
        dispatch.assert_awaited_once()

    async def test_records_metadata_and_dispatches(self):
        main.latest_stations.clear()
        with patch("app.main.record_now_playing", return_value=True) as record, \
             patch("app.main.dispatch_metadata", new_callable=AsyncMock) as dispatch:
            accepted = await main.process_xdevel_record(self.source(), b"Artist - Song")
        self.assertTrue(accepted)
        metadata = record.call_args.args[0]
        self.assertEqual(metadata["input_type"], "xdevel")
        self.assertEqual(metadata["station_id"], "main_fm")
        self.assertEqual(metadata["artist"], "Artist")
        self.assertEqual(metadata["title"], "Song")
        dispatch.assert_awaited_once()

    async def test_udp_receiver_processes_datagrams_in_arrival_order(self):
        receiver = main.XdevelUDPReceiver(self.source(), queue_limit=4)
        receiver.connection_made(None)
        try:
            with patch("app.main.process_xdevel_record", new_callable=AsyncMock) as process:
                receiver.datagram_received(b"Artist - First", ("127.0.0.1", 4000))
                receiver.datagram_received(b"Artist - Second", ("127.0.0.1", 4000))
                await receiver.queue.join()
                self.assertEqual(process.await_count, 2)
                self.assertEqual(process.await_args_list[0].args[1], b"Artist - First")
                self.assertEqual(process.await_args_list[1].args[1], b"Artist - Second")
        finally:
            receiver.connection_lost(None)
            with self.assertRaises(asyncio.CancelledError):
                await receiver.worker

    async def test_udp_receiver_drops_packets_when_queue_is_full(self):
        receiver = main.XdevelUDPReceiver(self.source(), queue_limit=1)
        receiver.datagram_received(b"Artist - First", ("127.0.0.1", 4000))
        receiver.datagram_received(b"Artist - Second", ("127.0.0.1", 4000))
        self.assertEqual(receiver.queue.qsize(), 1)
        receiver.connection_made(None)
        try:
            with patch("app.main.process_xdevel_record", new_callable=AsyncMock) as process:
                await receiver.queue.join()
                process.assert_awaited_once()
        finally:
            receiver.connection_lost(None)
            with self.assertRaises(asyncio.CancelledError):
                await receiver.worker

    async def test_udp_receiver_rejects_datagrams_above_udp_payload_limit(self):
        receiver = main.XdevelUDPReceiver(self.source(), queue_limit=1)
        receiver.datagram_received(b"x" * 65508, ("127.0.0.1", 4000))
        self.assertEqual(receiver.queue.qsize(), 0)

    async def test_record_processor_rejects_invalid_configuration(self):
        source = {
            "id": "xdevel-main", "name": "Xdevel Main", "station_id": "main_fm",
            "input_type": "xdevel", "input_config": "{not-json",
        }
        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            await main.process_xdevel_record(source, b"Artist - Title")
        source["input_config"] = "[]"
        with self.assertRaisesRegex(ValueError, "JSON object"):
            await main.process_xdevel_record(source, b"Artist - Title")
        source["input_config"] = json.dumps({"xdevel_separator": [" - "]})
        with self.assertRaisesRegex(ValueError, "separator must be text"):
            await main.process_xdevel_record(source, b"Artist - Title")

    async def test_tcp_handler_rejects_malformed_configuration_and_closes_writer(self):
        class FakeWriter:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

            async def wait_closed(self):
                return None

        for input_config in ("{", "[]", json.dumps({"xdevel_framing": "invalid"})):
            source = self.source()
            source["input_config"] = input_config
            reader = asyncio.StreamReader()
            reader.feed_data(b"Artist - Song\\n")
            reader.feed_eof()
            writer = FakeWriter()
            with patch("app.main.process_xdevel_record", new_callable=AsyncMock) as process:
                await main.handle_xdevel_client(reader, writer, source)
            self.assertTrue(writer.closed)
            process.assert_not_awaited()

    async def test_tcp_handler_reads_newline_delimited_records(self):
        import asyncio

        class FakeWriter:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

            async def wait_closed(self):
                return None

        reader = asyncio.StreamReader()
        reader.feed_data(b"Artist One - Song One\nArtist Two - Song Two\n")
        reader.feed_eof()
        writer = FakeWriter()
        with patch("app.main.process_xdevel_record", new_callable=AsyncMock) as process:
            await main.handle_xdevel_client(reader, writer, self.source())
        self.assertEqual(process.await_count, 2)
        self.assertEqual(process.await_args_list[0].args[1], b"Artist One - Song One")
        self.assertTrue(writer.closed)

    async def test_tcp_handler_reads_nul_delimited_records(self):
        import asyncio

        class FakeWriter:
            def close(self):
                pass

            async def wait_closed(self):
                return None

        reader = asyncio.StreamReader()
        reader.feed_data(b"Artist - First\x00Artist - Second\x00")
        reader.feed_eof()
        with patch("app.main.process_xdevel_record", new_callable=AsyncMock) as process:
            await main.handle_xdevel_client(reader, FakeWriter(), self.source("null"))
        self.assertEqual(process.await_count, 2)

    async def test_tcp_handler_flushes_connection_close_record(self):
        import asyncio

        class FakeWriter:
            def close(self):
                pass

            async def wait_closed(self):
                return None

        reader = asyncio.StreamReader()
        reader.feed_data(b"Artist - Song")
        reader.feed_eof()
        with patch("app.main.process_xdevel_record", new_callable=AsyncMock) as process:
            await main.handle_xdevel_client(reader, FakeWriter(), self.source("connection_close"))
        process.assert_awaited_once_with(self.source("connection_close"), b"Artist - Song")


if __name__ == "__main__":
    unittest.main()
