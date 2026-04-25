from datetime import timedelta

from django.utils import timezone
from django.views.generic import TemplateView

from dashboard.services.analytics import (
    daily_price_trends,
    latest_price_summary,
    price_change_counts,
    recent_scrape_health,
    tracked_item_queryset,
)


class DashboardPageView(TemplateView):
    template_name = 'dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['price_summary'] = latest_price_summary(user=self.request.user)
        context['price_change_counts'] = price_change_counts(user=self.request.user)
        context['recent_scrape_health'] = recent_scrape_health(user=self.request.user)
        context['active_competitors'] = (
            tracked_item_queryset(user=self.request.user)
            .values('competitor_id')
            .distinct()
            .count()
        )
        context['price_movement_chart'] = price_movement_chart_data(
            user=self.request.user,
            days=7,
        )
        return context


def price_movement_chart_data(*, user, days):
    today = timezone.localdate()
    dates = [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]
    observations_by_date = {date: 0 for date in dates}

    for row in daily_price_trends(user=user, days=days):
        if row['date'] in observations_by_date:
            observations_by_date[row['date']] += row['observations']

    max_observations = max(observations_by_date.values(), default=0)

    points = []
    for date in dates:
        observations = observations_by_date[date]
        height_percent = 0
        if max_observations:
            height_percent = max(8, round((observations / max_observations) * 100))

        points.append({
            'date': date,
            'label': date.strftime('%a'),
            'observations': observations,
            'height_percent': height_percent,
        })

    return {
        'points': points,
        'has_data': max_observations > 0,
        'max_observations': max_observations,
    }
