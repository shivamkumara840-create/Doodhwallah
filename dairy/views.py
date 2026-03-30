import json
import random
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.messages import get_messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.core.files.storage import default_storage
from django.views.decorators.http import require_POST
from django.core.cache import cache
from django.db.models import Count, Sum, Q
from django.urls import reverse

from .models import Address, ContactMessage, CustomerProfile, Feedback, Order, OrderItem, Product, Payment, OrderTracking


TRACKING_STEPS = ["placed", "confirmed", "packed", "out_for_delivery", "delivered"]


def _get_customer_user(request):
    if request.user.is_authenticated and not request.user.is_staff and not request.user.is_superuser:
        return request.user
    customer_id = request.session.get("customer_user_id")
    if not customer_id:
        return None
    user = User.objects.filter(id=customer_id, is_staff=False, is_superuser=False).first()
    if not user:
        request.session.pop("customer_user_id", None)
        return None
    return user


def _customer_is_authenticated(request):
    return _get_customer_user(request) is not None


def _user_data(request):
    customer = _get_customer_user(request)
    if not customer:
        return None
    profile = getattr(customer, "profile", None)
    full_name = ""
    phone = ""
    if profile:
        full_name = profile.full_name
        phone = profile.phone
    return {
        "id": customer.id,
        "name": full_name or customer.get_full_name() or customer.username,
        "email": customer.email,
        "phone": phone,
        "profile_picture": profile.profile_picture.url if profile and getattr(profile, "profile_picture", None) else "",
        "is_staff": False,
        "is_superuser": False,
    }


def _serialize_products(include_qs=False):
    cache_key = "dw_serialized_products_v1"
    cached = cache.get(cache_key)

    if cached is None:
        products_qs = Product.objects.filter(is_active=True).exclude(availability_status="discontinued").only(
            "id", "slug", "name", "category", "price", "description", "unit", "rating", "tag",
            "stock", "availability_status", "img_front", "img_back", "img_nutrition"
        ).order_by("-id")

        products_data = []
        categories = set()
        for p in products_qs:
            if p.category:
                categories.add(p.category)
            images = []
            if p.img_front:
                images.append(p.img_front.url)
            if p.img_back:
                images.append(p.img_back.url)
            if p.img_nutrition:
                images.append(p.img_nutrition.url)

            products_data.append({
                "id": p.slug,
                "name": p.name,
                "category": p.category or "General",
                "price": int(p.price or 0),
                "unit": p.unit or "1 unit",
                "rating": float(p.rating or 0),
                "tag": p.tag or "Fresh",
                "desc": p.description or "",
                "images": images,
                "stock": int(p.stock or 0),
                "availability": p.availability_status,
            })

        cached = {
            "products_data": products_data,
            "categories": ["All"] + sorted(categories),
        }
        cache.set(cache_key, cached, 300)

    context = {
        "products_data": cached["products_data"],
        "categories": cached["categories"],
    }

    if include_qs:
        context["products"] = Product.objects.filter(is_active=True).exclude(availability_status="discontinued").order_by("-id")

    return context


def _base_context(request, extra=None, include_products_qs=False):
    context = _serialize_products(include_qs=include_products_qs)
    context["current_user_data"] = _user_data(request)
    context["flash_messages"] = [{"tags": m.tags, "text": str(m)} for m in get_messages(request)]
    if extra:
        context.update(extra)
    return context


def _page(request, template_name, extra=None, include_products_qs=False):
    return render(request, template_name, _base_context(request, extra, include_products_qs=include_products_qs))


def _is_admin_user(user):
    return bool(user.is_authenticated and (user.is_staff or user.is_superuser))


def _redirect_customer_login_if_admin(request):
    return False


def index(request):
    return _page(request, "index.html")


def contact(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip().lower()
        message_text = request.POST.get("message", "").strip()

        if len(name) < 2:
            messages.error(request, "Please enter a valid name.")
        elif "@" not in email or "." not in email:
            messages.error(request, "Please enter a valid email address.")
        elif len(message_text) < 8:
            messages.error(request, "Message should be at least 8 characters long.")
        else:
            customer = _get_customer_user(request)
            ContactMessage.objects.create(
                name=name,
                email=email,
                message=message_text,
                user=customer,
            )
            messages.success(request, "Your message has been saved successfully.")
            return redirect("contact")

    return _page(request, "contact.html")


def cart(request):
    return _page(request, "cart.html")


def location(request):
    return _page(request, "location.html")


def address(request):
    customer = _get_customer_user(request)
    if not customer:
        if _is_admin_user(request.user):
            return redirect("/admin/")
        return redirect(f"/login/?next={request.path}")
    addresses = list(Address.objects.filter(user=customer).order_by("-is_default", "-updated_at"))
    default_address = next((addr for addr in addresses if addr.is_default), addresses[0] if addresses else None)
    return _page(request, "address.html", {"addresses": addresses, "default_address": default_address})


def payment(request):
    customer = _get_customer_user(request)
    if not customer:
        if _is_admin_user(request.user):
            return redirect("/admin/")
        return redirect(f"/login/?next={request.path}")
    latest_order = Order.objects.filter(user=customer).prefetch_related("items").first()
    recent_payments = Payment.objects.filter(user=customer).select_related("order")[:5]
    return _page(request, "payment.html", {"latest_order": latest_order, "recent_payments": recent_payments})


def account(request):
    customer = _get_customer_user(request)
    if not customer:
        if _is_admin_user(request.user):
            return redirect("/admin/")
        return redirect(f"/login/?next={request.path}")
    profile = getattr(customer, "profile", None)
    recent_orders = Order.objects.filter(user=customer).prefetch_related("items")[:3]
    addresses = Address.objects.filter(user=customer).order_by("-is_default", "-updated_at")
    return _page(request, "account.html", {"recent_orders": recent_orders, "addresses": addresses, "profile": profile})

def dashboard(request):
    customer = _get_customer_user(request)
    if not customer:
        if _is_admin_user(request.user):
            return redirect("/admin/")
        return redirect(f"/login/?next={request.path}")

    profile = getattr(customer, "profile", None)
    orders_qs = list(Order.objects.filter(user=customer).prefetch_related("items", "tracking_updates"))
    addresses = list(Address.objects.filter(user=customer).order_by("-is_default", "-updated_at"))
    recent_payments = list(Payment.objects.filter(user=customer).select_related("order")[:5])

    total_orders = len(orders_qs)
    delivered_orders = sum(1 for order in orders_qs if order.status == "delivered")
    active_orders = sum(1 for order in orders_qs if order.status not in ["delivered", "cancelled"])
    total_spent = sum((order.total or Decimal("0")) for order in orders_qs) if orders_qs else Decimal("0")
    default_address = next((addr for addr in addresses if addr.is_default), addresses[0] if addresses else None)

    latest_order = orders_qs[0] if orders_qs else None
    if latest_order:
        try:
            latest_order.progress_index = TRACKING_STEPS.index(latest_order.status)
        except ValueError:
            latest_order.progress_index = 0
        latest_order.latest_tracking = latest_order.tracking_updates.first()

    quick_stats = [
        {"label": "Total Orders", "value": total_orders, "hint": "All orders placed"},
        {"label": "Active Orders", "value": active_orders, "hint": "Currently in process"},
        {"label": "Delivered", "value": delivered_orders, "hint": "Completed successfully"},
        {"label": "Total Spent", "value": f"₹{int(total_spent)}", "hint": "Overall purchase value"},
    ]

    return _page(request, "dashboard.html", {
        "profile": profile,
        "orders_qs": orders_qs[:4],
        "latest_order": latest_order,
        "recent_payments": recent_payments,
        "addresses": addresses[:3],
        "default_address": default_address,
        "quick_stats": quick_stats,
        "tracking_steps": TRACKING_STEPS,
    })



def admin_dashboard(request):
    if not _is_admin_user(request.user):
        return redirect(f"/admin/login/?next={request.path}")

    total_products = Product.objects.count()
    active_products = Product.objects.filter(is_active=True).count()
    low_stock_products = list(Product.objects.filter(is_active=True).filter(Q(stock__lte=5) | Q(availability_status__in=["low_stock", "out_of_stock"])).order_by("stock", "name")[:6])
    total_customers = User.objects.filter(is_staff=False, is_superuser=False).count()
    total_orders = Order.objects.count()
    delivered_orders = Order.objects.filter(status="delivered").count()
    active_orders = Order.objects.exclude(status__in=["delivered", "cancelled"]).count()
    total_revenue = Order.objects.filter(status__in=["placed", "confirmed", "packed", "out_for_delivery", "delivered"]).aggregate(total=Sum("total"))["total"] or Decimal("0")
    paid_amount = Payment.objects.filter(status="paid").aggregate(total=Sum("amount"))["total"] or Decimal("0")
    pending_payments = Payment.objects.filter(status__in=["pending", "cod_pending"]).count()
    total_messages = ContactMessage.objects.count()

    recent_orders = Order.objects.select_related("user").prefetch_related("items")[:6]
    recent_customers = User.objects.filter(is_staff=False, is_superuser=False).select_related("profile").order_by("-date_joined")[:6]
    recent_messages = ContactMessage.objects.order_by("-created_at")[:5]

    order_status_cards = []
    for key, label in Order.STATUS_CHOICES:
        count = Order.objects.filter(status=key).count()
        order_status_cards.append({"key": key, "label": label, "count": count})

    payment_status_cards = []
    for key, label in Payment.STATUS_CHOICES:
        count = Payment.objects.filter(status=key).count()
        payment_status_cards.append({"key": key, "label": label, "count": count})

    quick_links = [
        {"title": "Manage Products", "desc": "Add, edit and organize dairy items.", "url": reverse("admin:dairy_product_changelist")},
        {"title": "Manage Orders", "desc": "Track live orders and update status.", "url": reverse("admin:dairy_order_changelist")},
        {"title": "Manage Customers", "desc": "View customer accounts and profiles.", "url": reverse("admin:dairy_customeraccount_changelist")},
        {"title": "Payments", "desc": "Review paid, pending and COD payments.", "url": reverse("admin:dairy_payment_changelist")},
        {"title": "Messages", "desc": "Read contact form messages quickly.", "url": reverse("admin:dairy_contactmessage_changelist")},
        {"title": "Addresses", "desc": "Inspect saved delivery addresses.", "url": reverse("admin:dairy_address_changelist")},
    ]

    context = {
        "admin_profile_name": request.user.get_full_name() or request.user.username,
        "stat_cards": [
            {"label": "Total Revenue", "value": f"₹{int(total_revenue)}", "hint": "Gross order value"},
            {"label": "Total Orders", "value": total_orders, "hint": f"{active_orders} active right now"},
            {"label": "Customers", "value": total_customers, "hint": "Registered buyers"},
            {"label": "Products", "value": total_products, "hint": f"{active_products} active listings"},
            {"label": "Delivered", "value": delivered_orders, "hint": "Completed orders"},
            {"label": "Paid Amount", "value": f"₹{int(paid_amount)}", "hint": f"{pending_payments} payments pending"},
        ],
        "low_stock_products": low_stock_products,
        "recent_orders": recent_orders,
        "recent_customers": recent_customers,
        "recent_messages": recent_messages,
        "quick_links": quick_links,
        "order_status_cards": order_status_cards,
        "payment_status_cards": payment_status_cards,
        "total_messages": total_messages,
        "admin_logout_url": reverse("admin_logout"),
    }
    return render(request, "admin-dashboard.html", context)

def edit_profile(request):
    customer = _get_customer_user(request)
    if not customer:
        if _is_admin_user(request.user):
            return redirect("/admin/")
        return redirect(f"/login/?next={request.path}")
    profile, _ = CustomerProfile.objects.get_or_create(
        user=customer,
        defaults={
            "full_name": customer.get_full_name() or customer.username,
            "phone": "",
        },
    )

    if request.method == "POST":
        full_name = request.POST.get("name", "").strip()
        phone = request.POST.get("phone", "").strip()
        email = request.POST.get("email", "").strip().lower()

        if len(full_name) < 2:
            messages.error(request, "Name must be at least 2 characters.")
        elif phone and (not phone.isdigit() or len(phone) != 10):
            messages.error(request, "Phone number must be exactly 10 digits.")
        elif not email or "@" not in email:
            messages.error(request, "Please enter a valid email address.")
        else:
            customer.email = email
            customer.username = email
            customer.save(update_fields=["email", "username"])
            profile.full_name = full_name
            profile.phone = phone
            if request.FILES.get("profile_picture"):
                profile.profile_picture = request.FILES["profile_picture"]
            profile.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("account")

    return _page(request, "edit-profile.html", {"profile": profile})


def orders(request):
    customer = _get_customer_user(request)
    if not customer:
        if _is_admin_user(request.user):
            return redirect("/admin/")
        return redirect(f"/login/?next={request.path}")
    orders_qs = list(Order.objects.filter(user=customer).prefetch_related("items", "feedback"))
    for order in orders_qs:
        try:
            order.progress_index = TRACKING_STEPS.index(order.status)
        except ValueError:
            order.progress_index = 0
        order.feedback_obj = getattr(order, "feedback", None)
    return _page(request, "orders.html", {"orders_qs": orders_qs, "tracking_steps": TRACKING_STEPS})


def checkout(request):
    return _page(request, "checkout.html")


def checkout_summary(request):
    return _page(request, "checkout-summary.html")


def products(request):
    return _page(request, "products.html", include_products_qs=True)


def product(request):
    product_id = request.GET.get("id")
    selected_product = None
    if product_id:
        selected_product = Product.objects.filter(slug=product_id, is_active=True).first()
    return _page(request, "product.html", {"selected_product": selected_product})


def product_detail(request, product_id):
    selected_product = get_object_or_404(Product, slug=product_id, is_active=True)
    return _page(request, "product.html", {"selected_product": selected_product})


def login(request):
    if _customer_is_authenticated(request):
        return redirect("index")

    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        next_url = request.POST.get("next") or request.GET.get("next") or "/"

        username = email
        user_obj = User.objects.filter(email=email).first()
        if user_obj:
            username = user_obj.username

        user = authenticate(request, username=username, password=password)
        if user is None:
            messages.error(request, "Invalid email or password.")
        elif user.is_staff or user.is_superuser:
            messages.error(request, "Admin accounts should use the admin login page.")
            return redirect("/admin/login/")
        else:
            request.session["customer_user_id"] = user.id
            messages.success(request, "Login successful.")
            return redirect(next_url)

    return _page(request, "login.html", {"next": request.GET.get("next", "/")})


def signup(request):
    if _customer_is_authenticated(request):
        return redirect("index")

    if request.method == "POST":
        full_name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip().lower()
        phone = request.POST.get("phone", "").strip()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("cpassword", "")
        next_url = request.POST.get("next") or request.GET.get("next") or "/"

        if len(full_name) < 2:
            messages.error(request, "Full name must be at least 2 characters.")
        elif not email or "@" not in email:
            messages.error(request, "Please enter a valid email address.")
        elif not phone.isdigit() or len(phone) != 10:
            messages.error(request, "Phone number must be exactly 10 digits.")
        elif len(password) < 6:
            messages.error(request, "Password must be at least 6 characters.")
        elif password != confirm_password:
            messages.error(request, "Passwords do not match.")
        elif User.objects.filter(username=email).exists() or User.objects.filter(email=email).exists():
            messages.error(request, "This email is already registered. Please login.")
        else:
            username = email
            user = User.objects.create_user(username=username, email=email, password=password)
            CustomerProfile.objects.create(user=user, full_name=full_name, phone=phone)
            request.session["customer_user_id"] = user.id
            messages.success(request, "Account created successfully.")
            return redirect(next_url)

    return _page(request, "signup.html", {"next": request.GET.get("next", "/")})




@require_POST
def save_address(request):
    customer = _get_customer_user(request)
    if not customer:
        return JsonResponse({"ok": False, "error": "Please login as customer first."}, status=403)
    house = request.POST.get("house", "").strip()
    street = request.POST.get("street", "").strip()
    landmark = request.POST.get("landmark", "").strip()
    pincode = request.POST.get("pincode", "").strip()
    label = request.POST.get("label", "Home").strip() or "Home"
    address_id = request.POST.get("address_id", "").strip()
    set_default = str(request.POST.get("set_default", "1")).lower() in {"1", "true", "yes", "on"}

    if len(house) < 2 or len(street) < 2:
        return JsonResponse({"ok": False, "error": "House and street are required."}, status=400)
    if not pincode.isdigit() or len(pincode) != 6:
        return JsonResponse({"ok": False, "error": "Pincode must be exactly 6 digits."}, status=400)

    full_address = ", ".join([x for x in [house, street, landmark, pincode] if x])

    address_obj = Address.objects.filter(id=address_id, user=customer).first() if address_id else None
    if address_obj:
        address_obj.label = label[:50]
        address_obj.house = house
        address_obj.street = street
        address_obj.landmark = landmark
        address_obj.pincode = pincode
        address_obj.full_address = full_address
        address_obj.is_default = set_default
        address_obj.save()
    else:
        address_obj = Address.objects.create(
            user=customer,
            label=label[:50],
            house=house,
            street=street,
            landmark=landmark,
            pincode=pincode,
            full_address=full_address,
            is_default=set_default,
        )

    if set_default:
        Address.objects.filter(user=customer).exclude(id=address_obj.id).update(is_default=False)
    elif not Address.objects.filter(user=customer, is_default=True).exists():
        address_obj.is_default = True
        address_obj.save(update_fields=["is_default"])

    profile = getattr(customer, "profile", None)
    if profile:
        profile.address = full_address
        profile.save(update_fields=["address"])

    return JsonResponse({
        "ok": True,
        "address": {
            "id": address_obj.id,
            "label": address_obj.label,
            "house": address_obj.house,
            "street": address_obj.street,
            "landmark": address_obj.landmark,
            "pincode": address_obj.pincode,
            "full": address_obj.full_address,
            "is_default": address_obj.is_default,
        }
    })


def admin_logout(request):
    if request.user.is_authenticated and _is_admin_user(request.user):
        auth_logout(request)
        messages.success(request, "Admin logged out successfully.")
    return redirect("/admin/login/")


def logout_view(request):
    had_customer = bool(request.session.pop("customer_user_id", None))
    if request.user.is_authenticated and not _is_admin_user(request.user):
        auth_logout(request)
        had_customer = True
    if had_customer:
        messages.success(request, "Customer logged out successfully.")
    return redirect("index")


def _generate_order_id():
    while True:
        code = f"DW{random.randint(100000, 999999)}"
        if not Order.objects.filter(order_id=code).exists():
            return code


def _to_decimal(value, default="0"):
    try:
        return Decimal(str(value if value is not None else default))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal(default)


@require_POST
def create_order(request):
    customer = _get_customer_user(request)
    if not customer:
        if request.headers.get("content-type", "").startswith("application/json"):
            return JsonResponse({"ok": False, "error": "Please login as customer to place an order."}, status=403)
        messages.error(request, "Please login as customer to place an order.")
        return redirect("/login/")

    wants_json = request.headers.get("content-type", "").startswith("application/json")

    if wants_json:
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return JsonResponse({"ok": False, "error": "Invalid request payload."}, status=400)
    else:
        raw_payload = request.POST.get("payload_json", "").strip()
        try:
            payload = json.loads(raw_payload) if raw_payload else {}
        except json.JSONDecodeError:
            messages.error(request, "Could not read order details. Please try again.")
            return redirect("payment")

    items = payload.get("items") or []
    address = payload.get("address") or {}
    location = payload.get("location") or {}
    payment_method = (payload.get("payment_method") or "COD").strip()[:20]

    if not items:
        if wants_json:
            return JsonResponse({"ok": False, "error": "Cart is empty."}, status=400)
        messages.error(request, "Your cart is empty.")
        return redirect("cart")

    address_id = str(address.get("id") or payload.get("address_id") or "").strip()
    address_obj = None
    if address_id.isdigit():
        address_obj = Address.objects.filter(id=int(address_id), user=customer).first()

    if address_obj:
        full_address = address_obj.full_address
    else:
        full_address = (address.get("full") or payload.get("address_text") or "").strip()
        if len(full_address) < 5:
            if wants_json:
                return JsonResponse({"ok": False, "error": "Please add a valid delivery address."}, status=400)
            messages.error(request, "Please add a valid delivery address.")
            return redirect("address")

    profile = getattr(customer, "profile", None)
    full_name = profile.full_name if profile and profile.full_name else customer.get_full_name() or customer.username
    phone = profile.phone if profile else ""
    if not phone or len(phone) != 10 or not phone.isdigit():
        if wants_json:
            return JsonResponse({"ok": False, "error": "Please update a valid 10 digit phone number in your account."}, status=400)
        messages.error(request, "Please update a valid 10 digit phone number in your account.")
        return redirect("edit_profile")

    product_map = {p.slug: p for p in Product.objects.filter(is_active=True)}
    normalized_items = []
    subtotal = Decimal("0")

    for row in items:
        slug = str(row.get("id", "")).strip()
        qty = int(row.get("qty") or 0)
        if qty <= 0:
            if wants_json:
                return JsonResponse({"ok": False, "error": "Invalid item quantity."}, status=400)
            messages.error(request, "Invalid item quantity.")
            return redirect("cart")
        product = product_map.get(slug)
        if not product:
            if wants_json:
                return JsonResponse({"ok": False, "error": f"Product not found: {slug}"}, status=400)
            messages.error(request, f"Product not found: {slug}")
            return redirect("cart")
        if product.stock < qty:
            if wants_json:
                return JsonResponse({"ok": False, "error": f"Only {product.stock} item(s) left for {product.name}."}, status=400)
            messages.error(request, f"Only {product.stock} item(s) left for {product.name}.")
            return redirect("cart")
        line_total = Decimal(product.price) * qty
        subtotal += line_total
        normalized_items.append((product, qty))

    delivery = _to_decimal(payload.get("delivery"), "0")
    handling = _to_decimal(payload.get("handling"), "0")
    total = subtotal + delivery + handling

    order = Order.objects.create(
        user=customer,
        order_id=_generate_order_id(),
        full_name=full_name,
        email=customer.email,
        phone=phone,
        location_area=(location.get("area") or "")[:120],
        location_region=(location.get("region") or "")[:120],
        address=full_address,
        payment_method=payment_method or "COD",
        subtotal=subtotal,
        delivery_charge=delivery,
        handling_charge=handling,
        total=total,
        status="placed",
    )

    for product, qty in normalized_items:
        OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            price=product.price,
            quantity=qty,
        )
        product.stock = max(0, product.stock - qty)
        if product.stock == 0:
            product.availability_status = "out_of_stock"
        elif product.stock <= 5:
            product.availability_status = "low_stock"
        else:
            product.availability_status = "in_stock"
        product.save(update_fields=["stock", "availability_status"])

    if address_obj is None:
        house = (address.get("house") or "").strip()
        street = (address.get("street") or "").strip()
        landmark = (address.get("landmark") or "").strip()
        pincode = (address.get("pincode") or "").strip()
        if house and street and pincode.isdigit() and len(pincode) == 6:
            existing = Address.objects.filter(user=customer, full_address=full_address).first()
            if existing:
                address_obj = existing
            else:
                address_obj = Address.objects.create(
                    user=customer,
                    label="Home",
                    house=house,
                    street=street,
                    landmark=landmark,
                    pincode=pincode,
                    full_address=full_address,
                    is_default=not Address.objects.filter(user=customer).exists(),
                )

    if profile:
        profile.address = full_address
        profile.save(update_fields=["address"])

    payment_status = "cod_pending" if (payment_method or "").upper() == "COD" else "pending"
    Payment.objects.create(
        order=order,
        user=customer,
        payment_id=f"PAY{random.randint(1000000, 9999999)}",
        payment_method=payment_method or "COD",
        amount=total,
        status=payment_status,
    )
    OrderTracking.objects.create(
        order=order,
        status="placed",
        note="Order placed successfully by customer.",
        updated_by=request.user if _is_admin_user(request.user) else customer,
    )

    if wants_json:
        return JsonResponse({"ok": True, "order_id": order.order_id, "redirect_url": "/orders/"})

    messages.success(request, f"Order {order.order_id} placed successfully.")
    return redirect("orders")


@require_POST
def submit_feedback(request, order_id):
    customer = _get_customer_user(request)
    if not customer:
        if _is_admin_user(request.user):
            return redirect("/admin/")
        return redirect(f"/login/?next=/orders/")
    order = get_object_or_404(Order, order_id=order_id, user=customer)
    if order.status != "delivered":
        messages.error(request, "Feedback can be submitted only after delivery.")
        return redirect("orders")

    if hasattr(order, "feedback"):
        messages.error(request, "Feedback already submitted for this order.")
        return redirect("orders")

    try:
        rating = int(request.POST.get("rating", 5))
    except ValueError:
        rating = 5
    rating = max(1, min(5, rating))
    message_text = request.POST.get("message", "").strip()

    Feedback.objects.create(order=order, user=customer, rating=rating, message=message_text)
    messages.success(request, "Feedback submitted successfully.")
    return redirect("orders")


@require_POST
def delete_address(request, address_id):
    customer = _get_customer_user(request)
    wants_json = request.headers.get("x-requested-with") == "XMLHttpRequest" or "application/json" in request.headers.get("accept", "")
    if not customer:
        if wants_json:
            return JsonResponse({"ok": False, "error": "Please login as customer first."}, status=403)
        return redirect(f"/login/?next=/address/")

    address_obj = get_object_or_404(Address, id=address_id, user=customer)
    was_default = address_obj.is_default
    deleted_id = address_obj.id
    address_obj.delete()

    replacement = None
    if was_default:
        replacement = Address.objects.filter(user=customer).order_by("-updated_at").first()
        if replacement:
            replacement.is_default = True
            replacement.save(update_fields=["is_default"])

    if wants_json:
        return JsonResponse({
            "ok": True,
            "deleted_id": deleted_id,
            "new_default_id": replacement.id if replacement else None,
        })

    messages.success(request, "Address deleted successfully.")
    return redirect("address")
