from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from audit.models import log_action
from tracking.models import PriceAlert


class PriceAlertService:
    """
    Evaluates alert rules for a newly saved price observation.
    """

    def evaluate_price_history(self, price_history, *, previous_price=None, user=None):
        tracked_item = price_history.tracked_item
        alerts = []

        if self._is_below_threshold(tracked_item, price_history):
            alerts.append(
                self._create_price_below_alert(
                    price_history,
                    previous_price=previous_price,
                    user=user,
                )
            )

        if self._is_significant_increase(tracked_item, price_history, previous_price):
            alerts.append(
                self._create_price_increase_alert(
                    price_history,
                    previous_price=previous_price,
                    user=user,
                )
            )

        return alerts

    @transaction.atomic
    def acknowledge(self, alert, *, user):
        alert.status = PriceAlert.Status.ACKNOWLEDGED
        alert.acknowledged_at = timezone.now()
        alert.acknowledged_by = user if self._is_authenticated(user) else None
        alert.save(update_fields=[
            'status',
            'acknowledged_at',
            'acknowledged_by',
            'updated_at',
        ])

        log_action(
            user,
            'update',
            alert,
            changes={'status': {'old': PriceAlert.Status.OPEN, 'new': alert.status}},
            extra={'event': 'price_alert_acknowledged'},
        )

        return alert

    def _is_below_threshold(self, tracked_item, price_history):
        return (
            tracked_item.alert_price_below is not None
            and price_history.price <= tracked_item.alert_price_below
        )

    def _is_significant_increase(self, tracked_item, price_history, previous_price):
        if (
            tracked_item.alert_price_increase_percent is None
            or previous_price is None
            or previous_price <= 0
        ):
            return False

        change_percent = self._percent_change(previous_price, price_history.price)
        return change_percent >= tracked_item.alert_price_increase_percent

    def _create_price_below_alert(self, price_history, *, previous_price, user):
        tracked_item = price_history.tracked_item
        change_amount = self._change_amount(previous_price, price_history.price)
        change_percent = self._percent_change(previous_price, price_history.price)

        alert, created = PriceAlert.objects.get_or_create(
            price_history=price_history,
            alert_type=PriceAlert.AlertType.PRICE_BELOW_THRESHOLD,
            defaults={
                'tracked_item': tracked_item,
                'previous_price': previous_price,
                'current_price': price_history.price,
                'change_amount': change_amount,
                'change_percent': change_percent,
                'threshold_price': tracked_item.alert_price_below,
                'currency': price_history.currency,
                'triggered_at': price_history.observed_at,
                'message': (
                    f'Price dropped to {price_history.price} '
                    f'{price_history.currency}, below threshold '
                    f'{tracked_item.alert_price_below}.'
                ),
                'metadata': {
                    'product_id': tracked_item.product_id,
                    'competitor_id': tracked_item.competitor_id,
                },
            },
        )

        if created:
            self._log_alert_created(user, alert)

        return alert

    def _create_price_increase_alert(self, price_history, *, previous_price, user):
        tracked_item = price_history.tracked_item
        change_amount = self._change_amount(previous_price, price_history.price)
        change_percent = self._percent_change(previous_price, price_history.price)

        alert, created = PriceAlert.objects.get_or_create(
            price_history=price_history,
            alert_type=PriceAlert.AlertType.PRICE_INCREASE,
            defaults={
                'tracked_item': tracked_item,
                'previous_price': previous_price,
                'current_price': price_history.price,
                'change_amount': change_amount,
                'change_percent': change_percent,
                'threshold_percent': tracked_item.alert_price_increase_percent,
                'currency': price_history.currency,
                'triggered_at': price_history.observed_at,
                'message': (
                    f'Price increased by {change_percent}% from '
                    f'{previous_price} to {price_history.price} '
                    f'{price_history.currency}.'
                ),
                'metadata': {
                    'product_id': tracked_item.product_id,
                    'competitor_id': tracked_item.competitor_id,
                },
            },
        )

        if created:
            self._log_alert_created(user, alert)

        return alert

    def _log_alert_created(self, user, alert):
        log_action(
            user,
            'create',
            alert,
            changes={
                'alert_type': alert.alert_type,
                'current_price': alert.current_price,
                'previous_price': alert.previous_price,
                'change_percent': alert.change_percent,
                'threshold_price': alert.threshold_price,
                'threshold_percent': alert.threshold_percent,
            },
            extra={
                'event': 'price_alert_triggered',
                'tracked_item_id': alert.tracked_item_id,
                'price_history_id': alert.price_history_id,
            },
        )

    def _change_amount(self, previous_price, current_price):
        if previous_price is None:
            return None
        return current_price - previous_price

    def _percent_change(self, previous_price, current_price):
        if previous_price is None or previous_price <= 0:
            return None

        value = ((current_price - previous_price) / previous_price) * Decimal('100')
        return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    def _is_authenticated(self, user):
        return bool(user and getattr(user, 'is_authenticated', False))
