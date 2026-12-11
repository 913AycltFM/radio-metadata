import asyncio
import json
import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from app import main


class NPRMetaPubInputTests(unittest.TestCase):
    def test_invalid_json_configuration_returns_offline_error(self):
        source = dict(self.source, input_config="{invalid")
        result = asyncio.run(main.read_npr_metapub_input(AsyncMock(), source, record_history=False))
        self.assertFalse(result['online'])
        self.assertIn('invalid JSON', result['error'])

    def test_non_object_configuration_returns_clear_error(self):
        source = dict(self.source, input_config="[]")
        result = asyncio.run(main.read_npr_metapub_input(AsyncMock(), source, record_history=False))
        self.assertFalse(result['online'])
        self.assertIn('JSON object', result['error'])

    def setUp(self):
        self.source = {
            'id': 'npr-metapub-main',
            'name': 'NPR PRSS MetaPub',
            'input_type': 'nprmetapub',
            'base_url': 'https://contentdepot.prss.org',
            'station_shortcode': 'radiodns.prss.org',
            'station_id': 'main_fm',
            'input_config': json.dumps({
                'metapub_service_id': 'streams',
                'metapub_api_key': 'test-client-id',
                'metapub_timezone': 'America/Chicago',
            }),
        }

    def run_reader(self, handler, source=None):
        async def run():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                return await main.read_npr_metapub_input(
                    client, source or self.source, record_history=False
                )
        return asyncio.run(run())

    def make_response(self, xml, status=200):
        return httpx.Response(status, text=xml, headers={'content-type': 'application/xml'}, request=httpx.Request('GET', 'https://contentdepot.prss.org/test'))

    def test_reads_active_programme_event_and_next_event(self):
        now = datetime.now(timezone.utc)
        start = now - timedelta(minutes=15)
        zone = ZoneInfo('America/Chicago')
        date = now.astimezone(zone).strftime('%Y%m%d')
        xml = f'''<?xml version="1.0" encoding="UTF-8"?>
        <epg xmlns="http://www.worlddab.org/schemas/spi">
          <schedule><programme id="crid://prss/program/123" broadcast="on-air">
            <longName>Morning News</longName>
            <location><time time="{start.isoformat()}" duration="PT1H"/></location>
            <mediaDescription><shortDescription>Daily news and analysis</shortDescription><multimedia url="https://images.example/program.jpg"/></mediaDescription>
            <programmeEvent><longName>Local Election Update</longName>
              <location><relativeTime time="PT10M" duration="PT20M"/></location>
              <mediaDescription><shortDescription>Election results update</shortDescription><multimedia url="https://images.example/story.jpg"/></mediaDescription>
              <credits><credit role="contributor"><person>Jane Reporter</person></credit></credits>
            </programmeEvent>
            <programmeEvent><longName>Weather Forecast</longName><location><relativeTime time="PT35M" duration="PT5M"/></location></programmeEvent>
          </programme></schedule>
        </epg>'''
        result = self.run_reader(lambda request: self.make_response(xml))
        self.assertTrue(result['online'], result.get('error'))
        self.assertEqual(result['title'], 'Local Election Update')
        self.assertEqual(result['artist'], 'Jane Reporter')
        self.assertEqual(result['program_name'], 'Morning News')
        self.assertEqual(result['program_id'], 'crid://prss/program/123')
        self.assertEqual(result['description'], 'Election results update')
        self.assertEqual(result['art'], 'https://images.example/story.jpg')
        self.assertEqual(result['duration'], 1200)
        self.assertEqual(result['next_title'], 'Weather Forecast')
        self.assertNotIn('is_live', result)
        args, kwargs = client.get.await_args
        self.assertIn(f'/id/radiodns.prss.org/streams/{date}_PI.xml', args[0])
        self.assertEqual(kwargs['headers']['x-radiodnsspi-api-key'], 'test-client-id')
        self.assertEqual(kwargs['headers']['Accept'], 'application/xml')

    def test_uses_programme_title_when_no_piece_is_active(self):
        now = datetime.now(timezone.utc)
        start = now - timedelta(minutes=2)
        xml = f'''<epg xmlns="http://www.worlddab.org/schemas/spi"><schedule>
        <programme id="program-2"><mediumName>All Things Considered</mediumName>
        <location><time time="{start.isoformat()}" duration="PT1H"/></location>
        </programme></schedule></epg>'''
        client = AsyncMock()
        client.get.return_value = self.make_response(xml)
        result = asyncio.run(main.read_npr_metapub_input(client, self.source, record_history=False))
        self.assertTrue(result['online'], result.get('error'))
        self.assertEqual(result['title'], 'All Things Considered')
        self.assertEqual(result['asset_type'], 'Program')

    def test_rejects_oversized_document_while_streaming(self):
        result = self.run_reader(
            lambda request: httpx.Response(200, content=b" " * 2097153)
        )
        self.assertFalse(result['online'])
        self.assertIn('exceeds 2 MiB', result['error'])

    def test_reports_no_current_programme(self):
        result = self.run_reader(lambda request: self.make_response('<epg><schedule/></epg>'))
        self.assertFalse(result['online'])
        self.assertIn('no programme active', result['error'])

    def test_reports_http_authorization_failure(self):
        result = self.run_reader(lambda request: self.make_response('<error/>', status=403))
        self.assertFalse(result['online'])
        self.assertTrue(result['error'])

    def test_requires_api_client_id(self):
        source = {**self.source, 'input_config': json.dumps({'metapub_service_id': 'streams'})}
        requests = []
        result = self.run_reader(lambda request: requests.append(request), source)
        self.assertFalse(result['online'])
        self.assertIn('API client ID', result['error'])
        self.assertEqual(requests, [])

    def test_iso8601_duration_parser(self):
        self.assertEqual(main._spi_duration_seconds('PT1H2M3.5S'), 3724)
        self.assertEqual(main._spi_duration_seconds('P1DT2H'), 93600)
        self.assertIsNone(main._spi_duration_seconds('not-a-duration'))

    def test_input_configuration_requires_key_and_approved_https_host(self):
        base = {
            'name': 'NPR MetaPub', 'input_type': 'nprmetapub',
            'base_url': 'https://contentdepot.prss.org',
            'station_shortcode': 'radiodns.prss.org', 'station_id': 'main_fm',
            'metapub_service_id': 'streams', 'metapub_api_key': 'test-key',
            'metapub_timezone': 'America/Chicago',
        }
        model = main.InputCreate(**base)
        self.assertEqual(model.input_type, 'nprmetapub')
        with self.assertRaises(Exception):
            main.InputCreate(**{**base, 'base_url': 'http://radiodns.prss.org'})


if __name__ == '__main__':
    unittest.main()
