from django.urls import path

from tracking.views import (
    ExportPageView,
    PriceHistoryCsvExportView,
    PriceAlertListView,
    ProductCreateView,
    TrackedItemCreateView,
    TrackedItemDeleteView,
    TrackedItemDetailView,
    TrackedItemListView,
)


app_name = 'tracking'

urlpatterns = [
    path('products/', TrackedItemListView.as_view(), name='tracked_item_list'),
    path('alerts/', PriceAlertListView.as_view(), name='alert_list'),
    path('exports/', ExportPageView.as_view(), name='export_page'),
    path('products/add/', ProductCreateView.as_view(), name='product_add'),
    path(
        'tracked-products/add/',
        TrackedItemCreateView.as_view(),
        name='tracked_item_add',
    ),
    path(
        'tracked-products/<int:pk>/',
        TrackedItemDetailView.as_view(),
        name='tracked_item_detail',
    ),
    path(
        'tracked-products/<int:pk>/delete/',
        TrackedItemDeleteView.as_view(),
        name='tracked_item_delete',
    ),
    path(
        'exports/price-history.csv',
        PriceHistoryCsvExportView.as_view(),
        name='price_history_csv',
    ),
]
