from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.db.models import Q
from django.http import StreamingHttpResponse
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView

from tracking.forms import ProductForm, TrackedItemForm
from tracking.models import Competitor, PriceAlert, PriceHistory, Product, TrackedItem
from tracking.services.exports import (
    price_history_queryset,
    stream_price_history_csv,
)


class ProductCreateView(LoginRequiredMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = 'tracking/product_form.html'
    success_url = reverse_lazy('dashboard:index')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(self.request, 'Product added successfully.')
        return super().form_valid(form)


class TrackedItemListView(LoginRequiredMixin, ListView):
    model = TrackedItem
    template_name = 'tracking/tracked_item_list.html'
    context_object_name = 'tracked_items'
    paginate_by = 20

    def get_queryset(self):
        queryset = TrackedItem.objects.select_related(
            'product',
            'competitor',
        ).order_by('product__name', 'competitor__name')

        user = self.request.user
        if not getattr(user, 'is_superuser', False):
            queryset = queryset.filter(product__owner=user)

        query = self.request.GET.get('q', '').strip()
        competitor_id = self.request.GET.get('competitor', '').strip()
        status = self.request.GET.get('status', '').strip()

        if query:
            queryset = queryset.filter(
                Q(product__name__icontains=query)
                | Q(display_name__icontains=query)
                | Q(product__sku__icontains=query)
                | Q(competitor__name__icontains=query)
            )

        if competitor_id:
            queryset = queryset.filter(competitor_id=competitor_id)

        if status == 'active':
            queryset = queryset.filter(is_active=True)
        elif status == 'inactive':
            queryset = queryset.filter(is_active=False)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        competitors = Competitor.objects.filter(
            tracked_items__in=self.get_queryset(),
        ).distinct().order_by('name')

        context['competitors'] = competitors
        context['filters'] = {
            'q': self.request.GET.get('q', '').strip(),
            'competitor': self.request.GET.get('competitor', '').strip(),
            'status': self.request.GET.get('status', '').strip(),
        }
        return context


class TrackedItemCreateView(LoginRequiredMixin, CreateView):
    model = TrackedItem
    form_class = TrackedItemForm
    template_name = 'tracking/tracked_item_form.html'
    success_url = reverse_lazy('tracking:tracked_item_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, 'Tracked product added successfully.')
        return super().form_valid(form)


class TrackedItemDetailView(LoginRequiredMixin, DetailView):
    model = TrackedItem
    template_name = 'tracking/tracked_item_detail.html'
    context_object_name = 'tracked_item'

    def get_queryset(self):
        queryset = TrackedItem.objects.select_related(
            'product',
            'competitor',
        )
        if not getattr(self.request.user, 'is_superuser', False):
            queryset = queryset.filter(product__owner=self.request.user)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        price_history = list(
            PriceHistory.objects.filter(tracked_item=self.object)
            .order_by('-observed_at')[:20]
        )
        context['price_history'] = build_price_history_rows(price_history)
        context['price_chart_points'] = build_price_chart_points(price_history)
        context['price_change'] = build_price_change_summary(self.object)
        return context


class PriceAlertListView(LoginRequiredMixin, ListView):
    model = PriceAlert
    template_name = 'tracking/alert_list.html'
    context_object_name = 'alerts'
    paginate_by = 20

    def get_queryset(self):
        queryset = PriceAlert.objects.select_related(
            'tracked_item',
            'tracked_item__product',
            'tracked_item__competitor',
        ).order_by('-triggered_at')

        if not getattr(self.request.user, 'is_superuser', False):
            queryset = queryset.filter(tracked_item__product__owner=self.request.user)

        return queryset


class ExportPageView(LoginRequiredMixin, TemplateView):
    template_name = 'tracking/export_page.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        competitors = Competitor.objects.filter(
            tracked_items__is_active=True,
        )

        if not getattr(self.request.user, 'is_superuser', False):
            competitors = competitors.filter(
                tracked_items__product__owner=self.request.user,
            )

        context['competitors'] = competitors.distinct().order_by('name')
        context['filters'] = {
            'competitor': self.request.GET.get('competitor', '').strip(),
            'date_from': self.request.GET.get('date_from', '').strip(),
            'date_to': self.request.GET.get('date_to', '').strip(),
        }
        return context


class TrackedItemDeleteView(LoginRequiredMixin, DeleteView):
    model = TrackedItem
    success_url = reverse_lazy('tracking:tracked_item_list')

    def get_queryset(self):
        queryset = TrackedItem.objects.select_related('product')
        if not getattr(self.request.user, 'is_superuser', False):
            queryset = queryset.filter(product__owner=self.request.user)
        return queryset

    def get(self, request, *args, **kwargs):
        return redirect('tracking:tracked_item_list')

    def form_valid(self, form):
        messages.success(self.request, 'Tracked product deleted successfully.')
        return super().form_valid(form)


class PriceHistoryCsvExportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        queryset = price_history_queryset(
            user=request.user,
            product_id=request.GET.get('product'),
            competitor_id=request.GET.get('competitor'),
            tracked_item_id=request.GET.get('tracked_item'),
            date_from=request.GET.get('date_from'),
            date_to=request.GET.get('date_to'),
        )

        timestamp = timezone.now().strftime('%Y%m%d-%H%M%S')
        response = StreamingHttpResponse(
            stream_price_history_csv(queryset),
            content_type='text/csv',
        )
        response['Content-Disposition'] = (
            f'attachment; filename="price-history-{timestamp}.csv"'
        )
        return response


def build_price_change_summary(tracked_item):
    previous_price = tracked_item.previous_price
    current_price = tracked_item.current_price

    if previous_price is None or current_price is None:
        return {
            'direction': 'unknown',
            'amount': None,
        }

    amount = current_price - previous_price
    if amount < 0:
        direction = 'down'
    elif amount > 0:
        direction = 'up'
    else:
        direction = 'same'

    return {
        'direction': direction,
        'amount': amount,
    }


def build_price_chart_points(price_history):
    chart_history = list(reversed(price_history[:7]))
    if not chart_history:
        return {
            'has_data': False,
            'points': [],
        }

    max_price = max(history.price for history in chart_history)
    points = []
    for history in chart_history:
        height_percent = 0
        if max_price:
            height_percent = max(12, round((history.price / max_price) * 100))

        points.append({
            'label': history.observed_at.strftime('%d %b'),
            'price': history.price,
            'currency': history.currency,
            'height_percent': height_percent,
        })

    return {
        'has_data': True,
        'points': points,
    }


def build_price_history_rows(price_history):
    rows = []
    for index, history in enumerate(price_history):
        change = 'baseline'
        if index < len(price_history) - 1:
            next_history = price_history[index + 1]
            if history.price < next_history.price:
                change = 'lower'
            elif history.price > next_history.price:
                change = 'higher'
            else:
                change = 'unchanged'

        rows.append({
            'history': history,
            'change': change,
        })

    return rows
