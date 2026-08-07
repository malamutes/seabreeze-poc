"""Offline contract checks for explicit ECMWF model verification."""

import unittest
from unittest.mock import Mock, patch

import data_sources
from openmeteo_sdk.Model import Model


class OpenMeteoModelSelectionTests(unittest.TestCase):
    def _client_returning(self, response: Mock) -> Mock:
        client = Mock()
        client.weather_api.return_value = [response]
        return client

    @patch("data_sources._openmeteo_client")
    def test_marine_response_model_must_be_ecmwf_wam(self, client_factory: Mock) -> None:
        response = Mock()
        response.Model.return_value = Model.ecmwf_wam
        client_factory.return_value = self._client_returning(response)

        returned, provenance = data_sources._fetch_model_response(
            data_sources.MARINE_URL,
            {"models": [data_sources.ECMWF_WAM_MODEL]},
            expected_model=data_sources.ECMWF_WAM_MODEL,
            expected_model_number=Model.ecmwf_wam,
        )

        self.assertIs(returned, response)
        self.assertEqual(provenance["returned_model_number"], Model.ecmwf_wam)
        self.assertEqual(provenance["returned_model_name"], "ecmwf_wam")

    @patch("data_sources._openmeteo_client")
    def test_weather_response_rejects_wrong_model_enum(self, client_factory: Mock) -> None:
        response = Mock()
        response.Model.return_value = Model.ecmwf_ifs025
        client_factory.return_value = self._client_returning(response)

        with self.assertRaisesRegex(RuntimeError, "Expected Open-Meteo model ecmwf_ifs"):
            data_sources._fetch_model_response(
                data_sources.WEATHER_URL,
                {"models": [data_sources.ECMWF_IFS_MODEL]},
                expected_model=data_sources.ECMWF_IFS_MODEL,
                expected_model_number=Model.ecmwf_ifs,
            )


if __name__ == "__main__":
    unittest.main()
