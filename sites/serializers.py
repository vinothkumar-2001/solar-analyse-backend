from rest_framework import serializers
from .models import Site, AnalysisResult, AnalysisParameter


class AnalysisResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalysisResult
        fields = [
            'result_id',
            'solar_irradiance_score',
            'area_score',
            'grid_distance_score',
            'slope_score',
            'infrastructure_score',
            'total_suitability_score',
            'analysis_timestamp',
            'parameters_snapshot',
        ]


class SiteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Site
        fields = [
            'site_id',
            'site_name',
            'latitude',
            'longitude',
            'area_sqm',
            'solar_irradiance_kwh',
            'grid_distance_km',
            'slope_degrees',
            'road_distance_km',
            'elevation_m',
            'land_type',
            'region',
            'created_at',
            'updated_at',
        ]


class SiteWithScoreSerializer(serializers.ModelSerializer):
    """Site with its latest analysis result scores."""
    total_suitability_score = serializers.SerializerMethodField()
    solar_irradiance_score = serializers.SerializerMethodField()
    area_score = serializers.SerializerMethodField()
    grid_distance_score = serializers.SerializerMethodField()
    slope_score = serializers.SerializerMethodField()
    infrastructure_score = serializers.SerializerMethodField()
    analysis_timestamp = serializers.SerializerMethodField()

    class Meta:
        model = Site
        fields = [
            'site_id',
            'site_name',
            'latitude',
            'longitude',
            'area_sqm',
            'solar_irradiance_kwh',
            'grid_distance_km',
            'slope_degrees',
            'road_distance_km',
            'elevation_m',
            'land_type',
            'region',
            'total_suitability_score',
            'solar_irradiance_score',
            'area_score',
            'grid_distance_score',
            'slope_score',
            'infrastructure_score',
            'analysis_timestamp',
            'created_at',
            'updated_at',
        ]

    def _get_latest_result(self, obj):
        """Get the latest analysis result for the site."""
        # Cache per object to avoid repeated queries
        if not hasattr(obj, '_latest_result_cache'):
            obj._latest_result_cache = obj.analysis_results.order_by('-analysis_timestamp').first()
        return obj._latest_result_cache

    def get_total_suitability_score(self, obj):
        result = self._get_latest_result(obj)
        return float(result.total_suitability_score) if result else None

    def get_solar_irradiance_score(self, obj):
        result = self._get_latest_result(obj)
        return float(result.solar_irradiance_score) if result else None

    def get_area_score(self, obj):
        result = self._get_latest_result(obj)
        return float(result.area_score) if result else None

    def get_grid_distance_score(self, obj):
        result = self._get_latest_result(obj)
        return float(result.grid_distance_score) if result else None

    def get_slope_score(self, obj):
        result = self._get_latest_result(obj)
        return float(result.slope_score) if result else None

    def get_infrastructure_score(self, obj):
        result = self._get_latest_result(obj)
        return float(result.infrastructure_score) if result else None

    def get_analysis_timestamp(self, obj):
        result = self._get_latest_result(obj)
        return result.analysis_timestamp.isoformat() if result else None


class AnalysisParameterSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalysisParameter
        fields = [
            'param_id',
            'parameter_name',
            'weight_value',
            'description',
            'is_active',
            'created_at',
            'updated_at',
        ]
