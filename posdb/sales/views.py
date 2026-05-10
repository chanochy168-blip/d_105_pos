# sales/views.py

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Product, Order, OrderItem
from .forms import OrderItemForm


@login_required
def product_list(request):
    products = Product.objects.filter(is_active=True)
    return render(request, 'sales/product_list.html', {'products': products})


@login_required
def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return render(request, 'sales/product_detail.html', {'product': product})


@login_required
def order_list(request):
    orders = Order.objects.all()
    return render(request, 'sales/order_list.html', {'orders': orders})


@login_required
def my_orders(request):
    orders = Order.objects.filter(cashier=request.user).order_by('-created_at')
    return render(request, 'sales/my_orders.html', {'orders': orders})


@login_required
def create_order(request):
    order = Order.objects.create(cashier=request.user, status='open')
    return redirect('add_item', pk=order.pk)


@login_required
def add_item(request, pk):
    order = get_object_or_404(Order, pk=pk)

    # Block editing if order is not open
    if order.status != 'open':
        messages.error(request, f"Order #{order.pk} មាន status '{order.get_status_display()}' — មិនអាចកែប្រែបានទៀត។")
        return redirect('order_list')

    item_form = OrderItemForm()

    if request.method == 'POST':

        # ── Cancel Order ──────────────────────────────────────────────
        if 'cancel_order' in request.POST:
            order.status = 'cancelled'
            order.save()
            # ✅ No stock was deducted yet, so nothing to restore
            messages.success(request, f"Order #{order.pk} ត្រូវបានលុបចោល។")
            return redirect('order_list')

        # ── Mark as Paid ──────────────────────────────────────────────
        if 'mark_paid' in request.POST:
            if order.items.count() == 0:
                messages.error(request, "មិនអាចបង់លុយ order ដែលគ្មាន items។")
                return redirect('add_item', pk=order.pk)

            # ✅ Deduct stock HERE (only when paid)
            for item in order.items.select_related('product'):
                product = item.product
                product.stock -= item.quantity
                if product.stock < 0:
                    product.stock = 0
                product.save()

            order.status = 'paid'
            order.save()
            messages.success(request, f"Order #{order.pk} បានបង់រួច! ស្តុកត្រូវបានកាត់។")
            return redirect('order_list')

        # ── Put On Hold ───────────────────────────────────────────────
        if 'put_on_hold' in request.POST:
            order.status = 'on_hold'
            order.save()
            messages.success(request, f"Order #{order.pk} ត្រូវបានដាក់ Hold។")
            return redirect('order_list')

        # ── Remove Item ───────────────────────────────────────────────
        if 'remove_item' in request.POST:
            item_id = request.POST.get('remove_item')
            item = get_object_or_404(OrderItem, pk=item_id, order=order)
            item.delete()
            messages.success(request, "Item ត្រូវបានលុប។")
            return redirect('add_item', pk=order.pk)

        # ── Add Item ──────────────────────────────────────────────────
        item_form = OrderItemForm(request.POST)
        if item_form.is_valid():
            item = item_form.save(commit=False)
            item.order = order
            item.unit_price = item.product.price   # snapshot price
            item.save()
            # ✅ DO NOT deduct stock here — only on paid
            messages.success(request, f"បានបន្ថែម '{item.product}' ×{item.quantity}។")
            return redirect('add_item', pk=order.pk)

    return render(request, 'sales/add_item.html', {
        'order': order,
        'item_form': item_form,
        'items': order.items.select_related('product'),
    })