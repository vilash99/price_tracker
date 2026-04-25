import csv

from tracking.models import PriceHistory


PRICE_HISTORY_CSV_HEADERS = [
    'product_id',
    'product_name',
    'product_sku',
    'competitor_id',
    'competitor_name',
    'tracked_item_id',
    'tracked_url',
    'price',
    'currency',
    'availability',
    'observed_at',
]


class Echo:
    def write(self, value):
        return value


def price_history_queryset(
    *,
    user=None,
    product_id=None,
    competitor_id=None,
    tracked_item_id=None,
    date_from=None,
    date_to=None,
):
    queryset = PriceHistory.objects.select_related(
        'tracked_item',
        'tracked_item__product',
        'tracked_item__competitor',
    ).order_by(
        'tracked_item__product__name',
        'tracked_item__competitor__name',
        'observed_at',
    )

    if (
        user is not None
        and getattr(user, 'is_authenticated', False)
        and not getattr(user, 'is_superuser', False)
    ):
        queryset = queryset.filter(tracked_item__product__owner=user)

    if product_id:
        queryset = queryset.filter(tracked_item__product_id=product_id)

    if competitor_id:
        queryset = queryset.filter(tracked_item__competitor_id=competitor_id)

    if tracked_item_id:
        queryset = queryset.filter(tracked_item_id=tracked_item_id)

    if date_from:
        queryset = queryset.filter(observed_at__date__gte=date_from)

    if date_to:
        queryset = queryset.filter(observed_at__date__lte=date_to)

    return queryset


def price_history_csv_rows(queryset):
    yield PRICE_HISTORY_CSV_HEADERS

    for history in queryset.iterator(chunk_size=1000):
        tracked_item = history.tracked_item
        product = tracked_item.product
        competitor = tracked_item.competitor

        yield [
            product.pk,
            product.name,
            product.sku,
            competitor.pk,
            competitor.name,
            tracked_item.pk,
            tracked_item.url,
            history.price,
            history.currency,
            history.availability,
            history.observed_at.isoformat(),
        ]


def stream_price_history_csv(queryset):
    writer = csv.writer(Echo())
    for row in price_history_csv_rows(queryset):
        yield writer.writerow(row)
