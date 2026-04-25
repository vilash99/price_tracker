from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Max, Min, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from tracking.models import PriceHistory, ScrapeLog, TrackedItem


def tracked_item_queryset(*, user=None, competitor_id=None, product_id=None):
    queryset = TrackedItem.objects.select_related(
        'product',
        'competitor',
    ).filter(is_active=True)

    if (
        user is not None
        and getattr(user, 'is_authenticated', False)
        and not getattr(user, 'is_superuser', False)
    ):
        queryset = queryset.filter(product__owner=user)

    if competitor_id:
        queryset = queryset.filter(competitor_id=competitor_id)

    if product_id:
        queryset = queryset.filter(product_id=product_id)

    return queryset


def latest_price_summary(*, user=None, competitor_id=None, product_id=None):
    """
    Latest vs previous price data for dashboard tables/cards.
    """

    queryset = tracked_item_queryset(
        user=user,
        competitor_id=competitor_id,
        product_id=product_id,
    ).annotate(
        price_change=ExpressionWrapper(
            F('current_price') - F('previous_price'),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        ),
    )

    return [
        {
            'tracked_item_id': item.pk,
            'product_id': item.product_id,
            'product_name': item.product.name,
            'competitor_id': item.competitor_id,
            'competitor_name': item.competitor.name,
            'display_name': item.display_name,
            'current_price': item.current_price,
            'previous_price': item.previous_price,
            'price_change': item.price_change,
            'price_change_percent': percent_change(
                item.previous_price,
                item.current_price,
            ),
            'change_direction': change_direction(
                item.previous_price,
                item.current_price,
            ),
            'currency': item.currency,
            'availability': item.current_availability,
            'observed_at': item.current_price_observed_at,
        }
        for item in queryset.order_by('product__name', 'competitor__name')
    ]


def price_trend_points(
    *,
    tracked_item_id=None,
    user=None,
    competitor_id=None,
    product_id=None,
    days=30,
):
    """
    Raw chart-ready points, one point per price observation.
    """

    since = timezone.now() - timedelta(days=days)
    tracked_items = tracked_item_queryset(
        user=user,
        competitor_id=competitor_id,
        product_id=product_id,
    )

    queryset = (
        PriceHistory.objects
        .select_related('tracked_item__product', 'tracked_item__competitor')
        .filter(
            tracked_item__in=tracked_items,
            observed_at__gte=since,
        )
        .order_by('observed_at')
    )

    if tracked_item_id:
        queryset = queryset.filter(tracked_item_id=tracked_item_id)

    return [
        {
            'tracked_item_id': history.tracked_item_id,
            'product_name': history.tracked_item.product.name,
            'competitor_name': history.tracked_item.competitor.name,
            'price': history.price,
            'currency': history.currency,
            'availability': history.availability,
            'observed_at': history.observed_at,
        }
        for history in queryset
    ]


def daily_price_trends(
    *,
    tracked_item_id=None,
    user=None,
    competitor_id=None,
    product_id=None,
    days=30,
):
    """
    Aggregated daily trend points.

    Uses min/max/count per day so the dashboard can show daily movement without
    loading every scrape observation when history gets large.
    """

    since = timezone.now() - timedelta(days=days)
    tracked_items = tracked_item_queryset(
        user=user,
        competitor_id=competitor_id,
        product_id=product_id,
    )

    queryset = PriceHistory.objects.filter(
        tracked_item__in=tracked_items,
        observed_at__gte=since,
    )

    if tracked_item_id:
        queryset = queryset.filter(tracked_item_id=tracked_item_id)

    queryset = (
        queryset
        .annotate(day=TruncDate('observed_at'))
        .values(
            'tracked_item_id',
            'tracked_item__product__name',
            'tracked_item__competitor__name',
            'currency',
            'day',
        )
        .annotate(
            observations=Count('id'),
            low_price=Min('price'),
            high_price=Max('price'),
        )
        .order_by('tracked_item_id', 'day')
    )

    return [
        {
            'tracked_item_id': row['tracked_item_id'],
            'product_name': row['tracked_item__product__name'],
            'competitor_name': row['tracked_item__competitor__name'],
            'currency': row['currency'],
            'date': row['day'],
            'low_price': row['low_price'],
            'high_price': row['high_price'],
            'observations': row['observations'],
        }
        for row in queryset
    ]


def price_change_counts(*, user=None, competitor_id=None, product_id=None):
    """
    Counts for increases, drops, unchanged items, and items without enough data.
    """

    queryset = tracked_item_queryset(
        user=user,
        competitor_id=competitor_id,
        product_id=product_id,
    )

    return queryset.aggregate(
        total=Count('id'),
        drops=Count(
            'id',
            filter=Q(
                current_price__isnull=False,
                previous_price__isnull=False,
                current_price__lt=F('previous_price'),
            ),
        ),
        increases=Count(
            'id',
            filter=Q(
                current_price__isnull=False,
                previous_price__isnull=False,
                current_price__gt=F('previous_price'),
            ),
        ),
        unchanged=Count(
            'id',
            filter=Q(
                current_price__isnull=False,
                previous_price__isnull=False,
                current_price=F('previous_price'),
            ),
        ),
        missing_comparison=Count(
            'id',
            filter=Q(current_price__isnull=True) | Q(previous_price__isnull=True),
        ),
    )


def recent_scrape_health(*, user=None, competitor_id=None, product_id=None, limit=20):
    tracked_items = tracked_item_queryset(
        user=user,
        competitor_id=competitor_id,
        product_id=product_id,
    )

    queryset = (
        ScrapeLog.objects
        .select_related('tracked_item__product', 'tracked_item__competitor')
        .filter(tracked_item__in=tracked_items)
        .order_by('-created_at')[:limit]
    )

    return [
        {
            'scrape_log_id': log.pk,
            'tracked_item_id': log.tracked_item_id,
            'product_name': log.tracked_item.product.name,
            'competitor_name': log.tracked_item.competitor.name,
            'status': log.status,
            'trigger': log.trigger,
            'duration_ms': log.duration_ms,
            'error_message': log.error_message,
            'created_at': log.created_at,
        }
        for log in queryset
    ]


def percent_change(previous_price, current_price):
    if not previous_price or current_price is None:
        return None

    return ((current_price - previous_price) / previous_price) * Decimal('100')


def change_direction(previous_price, current_price):
    if previous_price is None or current_price is None:
        return 'unknown'
    if current_price < previous_price:
        return 'down'
    if current_price > previous_price:
        return 'up'
    return 'same'
