from django.db import models


class Site(models.Model):
    """Stores spatial data for potential solar panel installation sites."""
    site_id = models.AutoField(primary_key=True)
    site_name = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=10, decimal_places=7)
    longitude = models.DecimalField(max_digits=10, decimal_places=7)
    area_sqm = models.IntegerField()
    solar_irradiance_kwh = models.DecimalField(max_digits=4, decimal_places=2,
                                               help_text='Average daily solar irradiance in kWh/m²/day')
    grid_distance_km = models.DecimalField(max_digits=5, decimal_places=2,
                                           help_text='Distance to nearest power grid in kilometers')
    slope_degrees = models.DecimalField(max_digits=4, decimal_places=2,
                                        help_text='Terrain slope in degrees')
    road_distance_km = models.DecimalField(max_digits=5, decimal_places=2,
                                           help_text='Distance to nearest road in kilometers')
    elevation_m = models.IntegerField(help_text='Elevation above sea level in meters')
    land_type = models.CharField(max_length=50)
    region = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'sites'
        indexes = [
            models.Index(fields=['latitude'], name='idx_latitude'),
            models.Index(fields=['longitude'], name='idx_longitude'),
            models.Index(fields=['region'], name='idx_region'),
            models.Index(fields=['land_type'], name='idx_land_type'),
        ]

    def __str__(self):
        return f"{self.site_name} (ID: {self.site_id})"


class AnalysisParameter(models.Model):
    """Stores configurable weights for suitability calculation."""
    param_id = models.AutoField(primary_key=True)
    parameter_name = models.CharField(max_length=100, unique=True)
    weight_value = models.DecimalField(max_digits=4, decimal_places=3,
                                       help_text='Weight value between 0 and 1')
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'analysis_parameters'

    def __str__(self):
        return f"{self.parameter_name}: {self.weight_value}"


class AnalysisResult(models.Model):
    """Stores calculated suitability scores."""
    result_id = models.AutoField(primary_key=True)
    site = models.ForeignKey(Site, on_delete=models.CASCADE, db_column='site_id',
                              related_name='analysis_results')
    solar_irradiance_score = models.DecimalField(max_digits=5, decimal_places=2)
    area_score = models.DecimalField(max_digits=5, decimal_places=2)
    grid_distance_score = models.DecimalField(max_digits=5, decimal_places=2)
    slope_score = models.DecimalField(max_digits=5, decimal_places=2)
    infrastructure_score = models.DecimalField(max_digits=5, decimal_places=2)
    total_suitability_score = models.DecimalField(max_digits=5, decimal_places=2,
                                                   help_text='Final weighted score out of 100')
    analysis_timestamp = models.DateTimeField(auto_now_add=True)
    parameters_snapshot = models.JSONField(blank=True, null=True,
                                           help_text='JSON snapshot of weights used for this analysis')

    class Meta:
        db_table = 'analysis_results'
        indexes = [
            models.Index(fields=['total_suitability_score'], name='idx_total_score'),
            models.Index(fields=['site'], name='idx_site_id'),
            models.Index(fields=['analysis_timestamp'], name='idx_analysis_timestamp'),
        ]

    def __str__(self):
        return f"Result for Site {self.site_id}: {self.total_suitability_score}"
