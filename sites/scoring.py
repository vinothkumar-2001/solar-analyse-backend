"""
Scoring utility functions for Solar Site Analyzer.
Implements the exact scoring formula from the assessment spec.
"""


def calc_solar_score(irradiance):
    """Solar irradiance score (0-100)."""
    irr = float(irradiance)
    if irr >= 5.5:
        return 100.0
    elif irr < 3.0:
        return 0.0
    else:
        return ((irr - 3.0) / 2.5) * 100.0


def calc_area_score(area_sqm):
    """Area score (0-100)."""
    area = float(area_sqm)
    if area >= 50000:
        return 100.0
    elif area < 5000:
        return 0.0
    else:
        return ((area - 5000) / 45000) * 100.0


def calc_grid_score(grid_distance_km):
    """Grid distance score (0-100, inverse relationship)."""
    dist = float(grid_distance_km)
    if dist <= 1:
        return 100.0
    elif dist >= 20:
        return 0.0
    else:
        return 100.0 - ((dist - 1) / 19) * 100.0


def calc_slope_score(slope_degrees):
    """Slope score (0-100)."""
    s = float(slope_degrees)
    if s <= 5:
        return 100.0
    elif s > 20:
        return 0.0
    elif s <= 15:
        return 100.0 - ((s - 5) / 10) * 50.0
    else:
        return 50.0 - ((s - 15) / 5) * 50.0


def calc_infra_score(road_distance_km):
    """Infrastructure/road proximity score (0-100)."""
    road = float(road_distance_km)
    if road <= 0.5:
        return 100.0
    elif road >= 5:
        return 0.0
    else:
        return 100.0 - ((road - 0.5) / 4.5) * 100.0


def calculate_scores(site, weights=None):
    """
    Calculate all individual and total scores for a site.
    
    Default weights:
      solar=0.35, area=0.25, grid=0.20, slope=0.15, infrastructure=0.05
    
    Returns dict with solar, area, grid, slope, infrastructure, total scores.
    """
    if weights is None:
        weights = {
            'solar': 0.35,
            'area': 0.25,
            'grid': 0.20,
            'slope': 0.15,
            'infrastructure': 0.05,
        }

    solar = calc_solar_score(site.solar_irradiance_kwh)
    area = calc_area_score(site.area_sqm)
    grid = calc_grid_score(site.grid_distance_km)
    slope = calc_slope_score(site.slope_degrees)
    infra = calc_infra_score(site.road_distance_km)

    total = (
        solar * weights['solar'] +
        area * weights['area'] +
        grid * weights['grid'] +
        slope * weights['slope'] +
        infra * weights['infrastructure']
    )

    return {
        'solar': solar,
        'area': area,
        'grid': grid,
        'slope': slope,
        'infrastructure': infra,
        'total': total,
    }
