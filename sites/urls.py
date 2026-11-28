from django.urls import path
from .views import (
    SiteListView,
    SiteDetailView,
    Top10View,
    AnalyzeView,
    StatisticsView,
    ExportView,
    ParametersView,
)

urlpatterns = [
    # 1. List all sites with filtering
    path('sites/', SiteListView.as_view(), name='site-list'),

    # 2. Top 10 sites by score (must be before <int:site_id>/)
    path('sites/top10/', Top10View.as_view(), name='site-top10'),

    # 3. Site detail
    path('sites/<int:site_id>/', SiteDetailView.as_view(), name='site-detail'),

    # 4. Analyze with custom weights
    path('analyze/', AnalyzeView.as_view(), name='analyze'),

    # 5. Statistics
    path('statistics/', StatisticsView.as_view(), name='statistics'),

    # 6. Export
    path('export/', ExportView.as_view(), name='export'),

    # 7 & 8. Parameters (GET + PUT)
    path('parameters/', ParametersView.as_view(), name='parameters'),
]
