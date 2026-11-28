"""
Management command to import solar sites from CSV file.
Idempotent: safe to run multiple times.
"""
import csv
import json
import os
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from sites.models import Site, AnalysisResult, AnalysisParameter
from sites.scoring import calculate_scores


# Resolve relative to this command file instead of relying on a fixed Windows user path.
CSV_PATH = Path(__file__).resolve().parents[4] / 'solar_sites_data.csv'

DEFAULT_PARAMETERS = [
    {
        'parameter_name': 'solar_irradiance_weight',
        'weight_value': 0.350,
        'description': 'Weight for solar irradiance in suitability calculation',
        'is_active': True,
    },
    {
        'parameter_name': 'area_weight',
        'weight_value': 0.250,
        'description': 'Weight for available land area in suitability calculation',
        'is_active': True,
    },
    {
        'parameter_name': 'grid_distance_weight',
        'weight_value': 0.200,
        'description': 'Weight for distance to power grid in suitability calculation',
        'is_active': True,
    },
    {
        'parameter_name': 'slope_weight',
        'weight_value': 0.150,
        'description': 'Weight for terrain slope in suitability calculation',
        'is_active': True,
    },
    {
        'parameter_name': 'infrastructure_weight',
        'weight_value': 0.050,
        'description': 'Weight for road/infrastructure proximity in suitability calculation',
        'is_active': True,
    },
]

DEFAULT_WEIGHTS = {
    'solar': 0.35,
    'area': 0.25,
    'grid': 0.20,
    'slope': 0.15,
    'infrastructure': 0.05,
}


class Command(BaseCommand):
    help = 'Import solar sites from CSV and calculate suitability scores'

    def add_arguments(self, parser):
        parser.add_argument(
            '--csv',
            type=str,
            default=CSV_PATH,
            help='Path to the CSV file',
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            default=False,
            help='Clear existing data before import',
        )

    def handle(self, *args, **options):
        csv_path = options['csv']

        if not os.path.exists(csv_path):
            self.stderr.write(self.style.ERROR(f'CSV file not found: {csv_path}'))
            return

        if options['clear']:
            self.stdout.write('Clearing existing data...')
            AnalysisResult.objects.all().delete()
            Site.objects.all().delete()
            AnalysisParameter.objects.all().delete()

        # Create/update default analysis parameters
        self.stdout.write('Setting up analysis parameters...')
        for param_data in DEFAULT_PARAMETERS:
            param, created = AnalysisParameter.objects.get_or_create(
                parameter_name=param_data['parameter_name'],
                defaults={
                    'weight_value': param_data['weight_value'],
                    'description': param_data['description'],
                    'is_active': param_data['is_active'],
                }
            )
            if created:
                self.stdout.write(f'  Created parameter: {param_data["parameter_name"]}')
            else:
                self.stdout.write(f'  Parameter already exists: {param_data["parameter_name"]}')

        parameters_snapshot = {
            'solar_weight': DEFAULT_WEIGHTS['solar'],
            'area_weight': DEFAULT_WEIGHTS['area'],
            'grid_weight': DEFAULT_WEIGHTS['grid'],
            'slope_weight': DEFAULT_WEIGHTS['slope'],
            'infra_weight': DEFAULT_WEIGHTS['infrastructure'],
        }

        self.stdout.write(f'Reading CSV from: {csv_path}')
        sites_created = 0
        sites_updated = 0
        results_created = 0

        with open(csv_path, newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)

            with transaction.atomic():
                for row in reader:
                    site_id = int(row['site_id'])

                    # Create or update the site
                    site, created = Site.objects.update_or_create(
                        site_id=site_id,
                        defaults={
                            'site_name': row['site_name'].strip(),
                            'latitude': float(row['latitude']),
                            'longitude': float(row['longitude']),
                            'area_sqm': int(row['area_sqm']),
                            'solar_irradiance_kwh': float(row['solar_irradiance_kwh']),
                            'grid_distance_km': float(row['grid_distance_km']),
                            'slope_degrees': float(row['slope_degrees']),
                            'road_distance_km': float(row['road_distance_km']),
                            'elevation_m': int(row['elevation_m']),
                            'land_type': row['land_type'].strip(),
                            'region': row['region'].strip(),
                        }
                    )

                    if created:
                        sites_created += 1
                    else:
                        sites_updated += 1

                    # Calculate scores
                    scores = calculate_scores(site, DEFAULT_WEIGHTS)

                    # Check if analysis result already exists for this site
                    # (idempotent: skip if already has a result with default weights)
                    existing = site.analysis_results.filter(
                        parameters_snapshot__solar_weight=DEFAULT_WEIGHTS['solar'],
                        parameters_snapshot__area_weight=DEFAULT_WEIGHTS['area'],
                        parameters_snapshot__grid_weight=DEFAULT_WEIGHTS['grid'],
                        parameters_snapshot__slope_weight=DEFAULT_WEIGHTS['slope'],
                        parameters_snapshot__infra_weight=DEFAULT_WEIGHTS['infrastructure'],
                    ).first()

                    if not existing:
                        AnalysisResult.objects.create(
                            site=site,
                            solar_irradiance_score=round(scores['solar'], 2),
                            area_score=round(scores['area'], 2),
                            grid_distance_score=round(scores['grid'], 2),
                            slope_score=round(scores['slope'], 2),
                            infrastructure_score=round(scores['infrastructure'], 2),
                            total_suitability_score=round(scores['total'], 2),
                            parameters_snapshot=parameters_snapshot,
                        )
                        results_created += 1

        self.stdout.write(self.style.SUCCESS(
            f'\nImport complete!\n'
            f'  Sites created: {sites_created}\n'
            f'  Sites updated: {sites_updated}\n'
            f'  Analysis results created: {results_created}\n'
            f'  Total sites in DB: {Site.objects.count()}'
        ))
