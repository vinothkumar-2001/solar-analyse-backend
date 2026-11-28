from io import StringIO
from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase

from sites.models import Site, AnalysisResult, AnalysisParameter
from sites.scoring import (
    calc_solar_score,
    calc_area_score,
    calc_grid_score,
    calc_slope_score,
    calc_infra_score,
    calculate_scores,
)


class ScoringFormulaTests(TestCase):
    """Tests for the exact solar site scoring formula."""

    def test_solar_score_boundaries(self):
        self.assertEqual(calc_solar_score(5.5), 100.0)
        self.assertEqual(calc_solar_score(6.2), 100.0)
        self.assertEqual(calc_solar_score(2.9), 0.0)
        self.assertAlmostEqual(calc_solar_score(4.25), 50.0, places=4)

    def test_area_score_boundaries(self):
        self.assertEqual(calc_area_score(50000), 100.0)
        self.assertEqual(calc_area_score(95000), 100.0)
        self.assertEqual(calc_area_score(4999), 0.0)
        self.assertAlmostEqual(calc_area_score(27500), 50.0, places=4)

    def test_grid_score_boundaries(self):
        self.assertEqual(calc_grid_score(1.0), 100.0)
        self.assertEqual(calc_grid_score(0.5), 100.0)
        self.assertEqual(calc_grid_score(20.0), 0.0)
        self.assertEqual(calc_grid_score(25.0), 0.0)
        self.assertAlmostEqual(calc_grid_score(10.5), 50.0, places=4)

    def test_slope_score_boundaries(self):
        self.assertEqual(calc_slope_score(5.0), 100.0)
        self.assertEqual(calc_slope_score(1.0), 100.0)
        self.assertEqual(calc_slope_score(20.1), 0.0)
        self.assertAlmostEqual(calc_slope_score(10.0), 75.0, places=4)
        self.assertAlmostEqual(calc_slope_score(15.0), 50.0, places=4)
        self.assertAlmostEqual(calc_slope_score(17.5), 25.0, places=4)

    def test_infra_score_boundaries(self):
        self.assertEqual(calc_infra_score(0.5), 100.0)
        self.assertEqual(calc_infra_score(0.2), 100.0)
        self.assertEqual(calc_infra_score(5.0), 0.0)
        self.assertEqual(calc_infra_score(6.0), 0.0)
        self.assertAlmostEqual(calc_infra_score(2.75), 50.0, places=4)

    def test_calculate_scores_total_weighted(self):
        site = Site(
            site_name='Ideal Site',
            latitude=11.0,
            longitude=77.0,
            area_sqm=60000,
            solar_irradiance_kwh=6.0,
            grid_distance_km=0.5,
            slope_degrees=2.0,
            road_distance_km=0.3,
            elevation_m=350,
            land_type='Open Land',
            region='Tamil Nadu',
        )
        scores = calculate_scores(site)
        self.assertEqual(scores['solar'], 100.0)
        self.assertEqual(scores['area'], 100.0)
        self.assertEqual(scores['grid'], 100.0)
        self.assertEqual(scores['slope'], 100.0)
        self.assertEqual(scores['infrastructure'], 100.0)
        self.assertAlmostEqual(scores['total'], 100.0, places=4)


class ImportCSVCommandTests(TestCase):
    """Tests for the import_csv management command and idempotency."""

    def test_import_csv_creates_50_sites_and_is_idempotent(self):
        out = StringIO()
        call_command('import_csv', stdout=out)
        self.assertEqual(Site.objects.count(), 50)
        self.assertEqual(AnalysisResult.objects.count(), 50)
        self.assertEqual(AnalysisParameter.objects.count(), 5)

        # Run a second time to verify idempotency
        out2 = StringIO()
        call_command('import_csv', stdout=out2)
        self.assertEqual(Site.objects.count(), 50)
        self.assertEqual(AnalysisResult.objects.count(), 50)
        self.assertEqual(AnalysisParameter.objects.count(), 5)


class SolarAPITests(APITestCase):
    """Tests for all 8 Solar Site Analyzer API endpoints."""

    @classmethod
    def setUpTestData(cls):
        call_command('import_csv', stdout=StringIO())

    def test_list_sites_and_filters(self):
        resp = self.client.get('/api/sites/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 50)
        self.assertEqual(len(resp.data['results']), 50)

        # Pagination + filters
        resp_filtered = self.client.get('/api/sites/?min_score=90&land_type=Open+Land&limit=5&offset=0&sort_by=-score')
        self.assertEqual(resp_filtered.status_code, status.HTTP_200_OK)
        self.assertLessEqual(len(resp_filtered.data['results']), 5)
        for item in resp_filtered.data['results']:
            self.assertEqual(item['land_type'], 'Open Land')
            self.assertGreaterEqual(item['total_suitability_score'], 90.0)

    def test_site_detail_and_404(self):
        resp = self.client.get('/api/sites/1/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['site']['site_id'], 1)
        self.assertIn('total_suitability_score', resp.data['score_breakdown'])

        resp_404 = self.client.get('/api/sites/9999/')
        self.assertEqual(resp_404.status_code, status.HTTP_404_NOT_FOUND)

    def test_top10_sites(self):
        resp = self.client.get('/api/sites/top10/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 10)
        scores = [s['total_suitability_score'] for s in resp.data['results']]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_statistics(self):
        resp = self.client.get('/api/statistics/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['overall']['total_sites'], 50)
        self.assertIn('distribution', resp.data)
        self.assertIn('by_land_type', resp.data)
        self.assertIn('by_region', resp.data)
        self.assertEqual(sum(resp.data['distribution'].values()), 50)

    def test_analyze_custom_weights(self):
        payload = {
            'weights': {
                'solar': 0.50,
                'area': 0.20,
                'grid': 0.15,
                'slope': 0.10,
                'infrastructure': 0.05,
            }
        }
        resp = self.client.post('/api/analyze/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(resp.data['results']), 50)

        # Invalid weights sum
        bad_payload = {'weights': {'solar': 0.9, 'area': 0.9, 'grid': 0.1, 'slope': 0.1, 'infrastructure': 0.1}}
        bad_resp = self.client.post('/api/analyze/', bad_payload, format='json')
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_export_json_and_csv(self):
        resp_json = self.client.get('/api/export/?format=json&min_score=80')
        self.assertEqual(resp_json.status_code, status.HTTP_200_OK)
        self.assertGreater(resp_json.data['count'], 0)

        resp_csv = self.client.get('/api/export/?format=csv&min_score=80')
        self.assertEqual(resp_csv.status_code, status.HTTP_200_OK)
        self.assertIn('text/csv', resp_csv['Content-Type'])
        csv_text = resp_csv.content.decode('utf-8')
        self.assertTrue(csv_text.startswith('site_id,site_name,'))

    def test_parameters_get_and_put(self):
        resp_get = self.client.get('/api/parameters/')
        self.assertEqual(resp_get.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_get.data['parameters']), 5)

        resp_put = self.client.put(
            '/api/parameters/',
            {'weights': {'solar': 0.40, 'area': 0.20}},
            format='json',
        )
        self.assertEqual(resp_put.status_code, status.HTTP_200_OK)
        self.assertIn('solar_irradiance_weight', resp_put.data['updated'])

        resp_bad = self.client.put(
            '/api/parameters/',
            {'weights': {'solar': 1.5}},
            format='json',
        )
        self.assertEqual(resp_bad.status_code, status.HTTP_400_BAD_REQUEST)
