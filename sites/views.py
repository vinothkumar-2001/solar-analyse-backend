import csv
import io
import json
from decimal import Decimal

from django.db import models as django_models
from django.db.models import Avg, Min, Max, Count
from django.http import HttpResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Site, AnalysisResult, AnalysisParameter
from .serializers import (
    SiteSerializer, SiteWithScoreSerializer,
    AnalysisResultSerializer, AnalysisParameterSerializer
)
from .scoring import calculate_scores


class SiteListView(APIView):
    """
    GET /api/sites/
    Returns list of sites with optional filters:
    ?min_score, ?max_score, ?limit, ?offset, ?land_type, ?region, ?sort_by
    """

    def get(self, request):
        # Start with all sites, prefetch latest analysis results
        sites = Site.objects.prefetch_related('analysis_results').all()

        # Filtering by land_type
        land_type = request.query_params.get('land_type')
        if land_type:
            sites = sites.filter(land_type__iexact=land_type)

        # Filtering by region
        region = request.query_params.get('region')
        if region:
            sites = sites.filter(region__icontains=region)

        # Annotate with latest total score using subquery
        from django.db.models import OuterRef, Subquery
        latest_score = AnalysisResult.objects.filter(
            site=OuterRef('pk')
        ).order_by('-analysis_timestamp').values('total_suitability_score')[:1]

        sites = sites.annotate(latest_score=Subquery(latest_score))

        # Filter by min_score
        min_score = request.query_params.get('min_score')
        if min_score is not None:
            try:
                sites = sites.filter(latest_score__gte=float(min_score))
            except (ValueError, TypeError):
                pass

        # Filter by max_score
        max_score = request.query_params.get('max_score')
        if max_score is not None:
            try:
                sites = sites.filter(latest_score__lte=float(max_score))
            except (ValueError, TypeError):
                pass

        # Sorting
        sort_by = request.query_params.get('sort_by', '-latest_score')
        valid_sort_fields = {
            'score': 'latest_score',
            '-score': '-latest_score',
            'name': 'site_name',
            '-name': '-site_name',
            'area': 'area_sqm',
            '-area': '-area_sqm',
        }
        sort_field = valid_sort_fields.get(sort_by, '-latest_score')
        sites = sites.order_by(sort_field)

        # Pagination
        total_count = sites.count()
        try:
            offset = int(request.query_params.get('offset', 0))
        except (ValueError, TypeError):
            offset = 0
        try:
            limit = int(request.query_params.get('limit', 50))
            limit = min(limit, 200)  # max 200
        except (ValueError, TypeError):
            limit = 50

        sites = sites[offset:offset + limit]

        serializer = SiteWithScoreSerializer(sites, many=True)
        return Response({
            'count': total_count,
            'offset': offset,
            'limit': limit,
            'results': serializer.data,
        })


class SiteDetailView(APIView):
    """
    GET /api/sites/{id}/
    Returns full site details with score breakdown.
    """

    def get(self, request, site_id):
        try:
            site = Site.objects.prefetch_related('analysis_results').get(site_id=site_id)
        except Site.DoesNotExist:
            return Response({'error': f'Site with id {site_id} not found'}, status=status.HTTP_404_NOT_FOUND)

        # Get the latest analysis result
        latest_result = site.analysis_results.order_by('-analysis_timestamp').first()

        site_data = SiteSerializer(site).data
        result_data = AnalysisResultSerializer(latest_result).data if latest_result else None

        return Response({
            'site': site_data,
            'score_breakdown': result_data,
        })


class Top10View(APIView):
    """
    GET /api/sites/top10/
    Returns top 10 sites by total suitability score.
    """

    def get(self, request):
        from django.db.models import OuterRef, Subquery

        latest_score = AnalysisResult.objects.filter(
            site=OuterRef('pk')
        ).order_by('-analysis_timestamp').values('total_suitability_score')[:1]

        sites = Site.objects.prefetch_related('analysis_results').annotate(
            latest_score=Subquery(latest_score)
        ).filter(
            latest_score__isnull=False
        ).order_by('-latest_score')[:10]

        serializer = SiteWithScoreSerializer(sites, many=True)
        return Response({
            'count': len(serializer.data),
            'results': serializer.data,
        })


class AnalyzeView(APIView):
    """
    POST /api/analyze/
    Recalculate scores with custom weights.
    Body: {"weights": {"solar": X, "area": X, "grid": X, "slope": X, "infrastructure": X}}
    """

    def post(self, request):
        weights_data = request.data.get('weights', {})

        # Validate and extract weights
        try:
            solar_w = float(weights_data.get('solar', 0.35))
            area_w = float(weights_data.get('area', 0.25))
            grid_w = float(weights_data.get('grid', 0.20))
            slope_w = float(weights_data.get('slope', 0.15))
            infra_w = float(weights_data.get('infrastructure', 0.05))
        except (ValueError, TypeError) as e:
            return Response({'error': f'Invalid weight values: {e}'}, status=status.HTTP_400_BAD_REQUEST)

        # Validate weights sum to ~1
        total_weight = solar_w + area_w + grid_w + slope_w + infra_w
        if abs(total_weight - 1.0) > 0.01:
            return Response(
                {'error': f'Weights must sum to 1.0, got {total_weight:.3f}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        weights = {
            'solar': solar_w,
            'area': area_w,
            'grid': grid_w,
            'slope': slope_w,
            'infrastructure': infra_w,
        }

        parameters_snapshot = {
            'solar_weight': solar_w,
            'area_weight': area_w,
            'grid_weight': grid_w,
            'slope_weight': slope_w,
            'infra_weight': infra_w,
        }

        # Calculate scores for all sites
        sites = Site.objects.all()
        results = []

        for site in sites:
            scores = calculate_scores(site, weights)
            result = AnalysisResult.objects.create(
                site=site,
                solar_irradiance_score=round(scores['solar'], 2),
                area_score=round(scores['area'], 2),
                grid_distance_score=round(scores['grid'], 2),
                slope_score=round(scores['slope'], 2),
                infrastructure_score=round(scores['infrastructure'], 2),
                total_suitability_score=round(scores['total'], 2),
                parameters_snapshot=parameters_snapshot,
            )
            results.append({
                'site_id': site.site_id,
                'site_name': site.site_name,
                'solar_irradiance_score': float(result.solar_irradiance_score),
                'area_score': float(result.area_score),
                'grid_distance_score': float(result.grid_distance_score),
                'slope_score': float(result.slope_score),
                'infrastructure_score': float(result.infrastructure_score),
                'total_suitability_score': float(result.total_suitability_score),
            })

        # Sort results by total score
        results.sort(key=lambda x: x['total_suitability_score'], reverse=True)

        return Response({
            'message': f'Analysis completed for {len(results)} sites',
            'weights_used': weights,
            'results': results,
        }, status=status.HTTP_201_CREATED)


class StatisticsView(APIView):
    """
    GET /api/statistics/
    Returns avg/min/max score, distribution, by land_type, by region.
    """

    def get(self, request):
        from django.db.models import OuterRef, Subquery

        # Get latest score per site
        latest_score_subq = AnalysisResult.objects.filter(
            site=OuterRef('pk')
        ).order_by('-analysis_timestamp').values('total_suitability_score')[:1]

        sites_with_scores = Site.objects.annotate(
            latest_score=Subquery(latest_score_subq)
        ).filter(latest_score__isnull=False)

        # Overall stats
        agg = sites_with_scores.aggregate(
            avg_score=Avg('latest_score'),
            min_score=Min('latest_score'),
            max_score=Max('latest_score'),
            total_sites=Count('site_id'),
        )

        # Score distribution buckets
        all_scores = list(sites_with_scores.values_list('latest_score', flat=True))
        distribution = {
            '0-20': 0,
            '20-40': 0,
            '40-60': 0,
            '60-80': 0,
            '80-100': 0,
        }
        for score in all_scores:
            s = float(score)
            if s < 20:
                distribution['0-20'] += 1
            elif s < 40:
                distribution['20-40'] += 1
            elif s < 60:
                distribution['40-60'] += 1
            elif s < 80:
                distribution['60-80'] += 1
            else:
                distribution['80-100'] += 1

        # By land_type
        by_land_type = {}
        land_type_data = sites_with_scores.values('land_type').annotate(
            avg_score=Avg('latest_score'),
            min_score=Min('latest_score'),
            max_score=Max('latest_score'),
            count=Count('site_id'),
        )
        for row in land_type_data:
            by_land_type[row['land_type']] = {
                'count': row['count'],
                'avg_score': round(float(row['avg_score']), 2),
                'min_score': round(float(row['min_score']), 2),
                'max_score': round(float(row['max_score']), 2),
            }

        # By region
        by_region = {}
        region_data = sites_with_scores.values('region').annotate(
            avg_score=Avg('latest_score'),
            min_score=Min('latest_score'),
            max_score=Max('latest_score'),
            count=Count('site_id'),
        )
        for row in region_data:
            by_region[row['region']] = {
                'count': row['count'],
                'avg_score': round(float(row['avg_score']), 2),
                'min_score': round(float(row['min_score']), 2),
                'max_score': round(float(row['max_score']), 2),
            }

        return Response({
            'overall': {
                'total_sites': agg['total_sites'],
                'avg_score': round(float(agg['avg_score']), 2) if agg['avg_score'] else None,
                'min_score': round(float(agg['min_score']), 2) if agg['min_score'] else None,
                'max_score': round(float(agg['max_score']), 2) if agg['max_score'] else None,
            },
            'distribution': distribution,
            'by_land_type': by_land_type,
            'by_region': by_region,
        })


class ExportView(APIView):
    """
    GET /api/export/
    Export sites data as CSV or JSON.
    ?format=csv|json&min_score=X&max_score=X
    """

    def get(self, request):
        from django.db.models import OuterRef, Subquery

        export_format = request.query_params.get('format', 'json').lower()

        latest_result_subq = AnalysisResult.objects.filter(
            site=OuterRef('pk')
        ).order_by('-analysis_timestamp')

        latest_score = latest_result_subq.values('total_suitability_score')[:1]

        sites = Site.objects.prefetch_related('analysis_results').annotate(
            latest_score=Subquery(latest_score)
        )

        # Filter by score
        min_score = request.query_params.get('min_score')
        if min_score is not None:
            try:
                sites = sites.filter(latest_score__gte=float(min_score))
            except (ValueError, TypeError):
                pass

        max_score = request.query_params.get('max_score')
        if max_score is not None:
            try:
                sites = sites.filter(latest_score__lte=float(max_score))
            except (ValueError, TypeError):
                pass

        sites = sites.order_by('-latest_score')

        if export_format == 'csv':
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow([
                'site_id', 'site_name', 'latitude', 'longitude',
                'area_sqm', 'solar_irradiance_kwh', 'grid_distance_km',
                'slope_degrees', 'road_distance_km', 'elevation_m',
                'land_type', 'region',
                'total_suitability_score', 'solar_irradiance_score',
                'area_score', 'grid_distance_score', 'slope_score',
                'infrastructure_score', 'analysis_timestamp',
            ])
            for site in sites:
                result = site.analysis_results.order_by('-analysis_timestamp').first()
                writer.writerow([
                    site.site_id, site.site_name, site.latitude, site.longitude,
                    site.area_sqm, site.solar_irradiance_kwh, site.grid_distance_km,
                    site.slope_degrees, site.road_distance_km, site.elevation_m,
                    site.land_type, site.region,
                    float(result.total_suitability_score) if result else '',
                    float(result.solar_irradiance_score) if result else '',
                    float(result.area_score) if result else '',
                    float(result.grid_distance_score) if result else '',
                    float(result.slope_score) if result else '',
                    float(result.infrastructure_score) if result else '',
                    result.analysis_timestamp.isoformat() if result else '',
                ])
            response = HttpResponse(output.getvalue(), content_type='text/csv')
            response['Content-Disposition'] = 'attachment; filename="solar_sites_export.csv"'
            return response

        else:
            # JSON export
            serializer = SiteWithScoreSerializer(sites, many=True)
            return Response({
                'count': len(serializer.data),
                'results': serializer.data,
            })


class ParametersView(APIView):
    """
    GET /api/parameters/ — current weights
    PUT /api/parameters/ — update weights
    """

    def get(self, request):
        params = AnalysisParameter.objects.filter(is_active=True)
        serializer = AnalysisParameterSerializer(params, many=True)
        return Response({
            'parameters': serializer.data,
        })

    def put(self, request):
        weights_data = request.data.get('weights', {})

        # Map from API field name to parameter_name in DB
        field_map = {
            'solar': 'solar_irradiance_weight',
            'area': 'area_weight',
            'grid': 'grid_distance_weight',
            'slope': 'slope_weight',
            'infrastructure': 'infrastructure_weight',
        }

        updated = []
        errors = []

        for field_key, param_name in field_map.items():
            if field_key in weights_data:
                try:
                    value = float(weights_data[field_key])
                    if not (0 <= value <= 1):
                        errors.append(f'{field_key}: must be between 0 and 1')
                        continue
                    param, _ = AnalysisParameter.objects.get_or_create(
                        parameter_name=param_name,
                        defaults={'weight_value': value, 'is_active': True}
                    )
                    param.weight_value = round(value, 3)
                    param.save()
                    updated.append(param_name)
                except (ValueError, TypeError):
                    errors.append(f'{field_key}: invalid value')

        if errors:
            return Response({'errors': errors}, status=status.HTTP_400_BAD_REQUEST)

        params = AnalysisParameter.objects.filter(is_active=True)
        serializer = AnalysisParameterSerializer(params, many=True)
        return Response({
            'message': f'Updated {len(updated)} parameters',
            'updated': updated,
            'parameters': serializer.data,
        })
