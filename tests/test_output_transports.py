import asyncio
import unittest

from app.outputs import deliver_output


class CaptureDatagram(asyncio.DatagramProtocol):
    def __init__(self):
        self.received = asyncio.get_running_loop().create_future()

    def datagram_received(self, data, addr):
        if not self.received.done():
            self.received.set_result(data)


class OutputTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_tcp_output_sends_utf8_payload_and_newline(self):
        received = asyncio.get_running_loop().create_future()

        async def handle(reader, writer):
            received.set_result(await reader.readline())
            writer.close()
            await writer.wait_closed()

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        try:
            result = await deliver_output({
                "id": "tcp-test", "name": "TCP test", "transport": "tcp",
                "host": "127.0.0.1", "port": port, "append_newline": True,
                "content_type": "text/plain", "payload_template": "{artist} - {title}",
            }, {"artist": "Example Artist", "title": "Example Track"})
            self.assertTrue(result["success"], result["message"])
            self.assertEqual(await asyncio.wait_for(received, 2), b"Example Artist - Example Track\\n")
        finally:
            server.close()
            await server.wait_closed()

    async def test_udp_output_sends_one_utf8_datagram(self):
        loop = asyncio.get_running_loop()
        protocol = CaptureDatagram()
        transport, _ = await loop.create_datagram_endpoint(
            lambda: protocol, local_addr=("127.0.0.1", 0)
        )
        port = transport.get_extra_info("sockname")[1]
        try:
            result = await deliver_output({
                "id": "udp-test", "name": "UDP test", "transport": "udp",
                "host": "127.0.0.1", "port": port,
                "content_type": "text/plain", "payload_template": "{title}",
            }, {"title": "UDP Track"})
            self.assertTrue(result["success"], result["message"])
            self.assertEqual(await asyncio.wait_for(protocol.received, 2), b"UDP Track")
        finally:
            transport.close()

    async def test_network_output_rejects_missing_endpoint(self):
        result = await deliver_output({
            "id": "tcp-test", "name": "TCP test", "transport": "tcp",
            "host": "", "port": None, "payload_template": "{title}",
        }, {"title": "Track"})
        self.assertFalse(result["success"])
        self.assertIn("host or port", result["message"].lower())


if __name__ == "__main__":
    unittest.main()
