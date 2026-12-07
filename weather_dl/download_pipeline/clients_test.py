# Copyright 2021 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import unittest
from unittest import mock

from .clients import FakeClient, CdsClient, MarsClient
from .config import Config
from .manifest import Location, NoOpManifest


class MaxWorkersTest(unittest.TestCase):
    def test_cdsclient_internal(self):
        self.assertEqual(CdsClient.num_requests_per_key("reanalysis-era5-some-data"), 5)

    def test_cdsclient_mars_hosted(self):
        self.assertEqual(CdsClient.num_requests_per_key("reanalysis-carra-height-levels"), 2)

    def test_marsclient(self):
        self.assertEqual(MarsClient.num_requests_per_key("reanalysis-era5-some-data"), 2)

    def test_fakeclient(self):
        self.assertEqual(FakeClient.num_requests_per_key("reanalysis-era5-some-data"), 1)


class CdsClientNoCacheTest(unittest.TestCase):
    def setUp(self):
        self.client = CdsClient(Config(kwargs={'api_url': 'https://cds.example', 'api_key': 'k'}))
        self.manifest = NoOpManifest(Location('noop://in-memory'))

    @mock.patch('weather_dl.download_pipeline.clients.CDSClientExtended')
    def test_does_not_add_nocache_when_not_configured(self, mock_cds_cls):
        mock_cds = mock_cds_cls.return_value
        mock_cds.fetch.return_value = {'href': 'https://cache/file.nc', 'size': 10}
        selection = {'format': 'netcdf', 'date': ['2026-11-18']}

        with self.manifest.transact('test.cfg', 'reanalysis-era5-single-levels', selection, '/tmp/out.nc', 'u'):
            self.client.retrieve('reanalysis-era5-single-levels', selection, '/tmp/out.nc', self.manifest)

        self.assertNotIn('nocache', selection)
        sent = mock_cds.fetch.call_args.args[0]
        self.assertNotIn('nocache', sent)

    @mock.patch('weather_dl.download_pipeline.clients.random.randint', side_effect=[111111, 222222])
    @mock.patch('weather_dl.download_pipeline.clients.CDSClientExtended')
    def test_overrides_fixed_nocache_with_fresh_value_per_call(self, mock_cds_cls, mock_randint):
        mock_cds = mock_cds_cls.return_value
        mock_cds.fetch.return_value = {'href': 'https://cache/file.nc', 'size': 10}
        selection = {'date': ['2026-11-18'], 'nocache': '123'}

        for _ in range(2):
            with self.manifest.transact('test.cfg', 'reanalysis-era5-single-levels', selection, '/tmp/out.nc', 'u'):
                self.client.retrieve('reanalysis-era5-single-levels', selection, '/tmp/out.nc', self.manifest)

        self.assertEqual(selection['nocache'], '123')
        sent_tokens = [call.args[0]['nocache'] for call in mock_cds.fetch.call_args_list]
        self.assertEqual(sent_tokens, ['111111', '222222'])
        mock_randint.assert_called_with(100000, 999999)


if __name__ == '__main__':
    unittest.main()
