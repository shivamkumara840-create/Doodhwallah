from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.utils.text import slugify
import json


class Product(models.Model):
    AVAILABILITY_CHOICES = [
        ("in_stock", "In Stock"),
        ("low_stock", "Low Stock"),
        ("out_of_stock", "Out of Stock"),
        ("discontinued", "Discontinued"),
    ]

    name = models.CharField(max_length=120)
    slug = models.SlugField(unique=True, blank=True)
    category = models.CharField(max_length=60, default="Milk")
    price = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True, default="")
    unit = models.CharField(max_length=20, default="1L")
    rating = models.FloatField(default=4.5)
    tag = models.CharField(max_length=40, blank=True, default="Fresh")
    stock = models.PositiveIntegerField(default=10)
    availability_status = models.CharField(max_length=20, choices=AVAILABILITY_CHOICES, default="in_stock")
    is_active = models.BooleanField(default=True)

    img_front = models.ImageField(upload_to="products/", blank=True, null=True)
    img_back = models.ImageField(upload_to="products/", blank=True, null=True)
    img_nutrition = models.ImageField(upload_to="products/", blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "product"
            slug = base
            i = 1
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                i += 1
                slug = f"{base}-{i}"
            self.slug = slug

        if self.stock == 0 and self.availability_status != "discontinued":
            self.availability_status = "out_of_stock"
        elif self.stock <= 5 and self.stock > 0 and self.availability_status == "in_stock":
            self.availability_status = "low_stock"

        super().save(*args, **kwargs)

    @property
    def images_json(self):
        imgs = []
        if self.img_front:
            imgs.append(self.img_front.url)
        if self.img_back:
            imgs.append(self.img_back.url)
        if self.img_nutrition:
            imgs.append(self.img_nutrition.url)
        return json.dumps(imgs)


class CustomerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=10)
    address = models.TextField(blank=True, default="")
    profile_picture = models.ImageField(upload_to="profiles/", blank=True, null=True)

    def __str__(self):
        return self.full_name or self.user.username


class Address(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField(max_length=50, blank=True, default="Home")
    house = models.CharField(max_length=120)
    street = models.CharField(max_length=160)
    landmark = models.CharField(max_length=160, blank=True, default="")
    pincode = models.CharField(max_length=6)
    full_address = models.TextField()
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_default", "-updated_at"]

    def __str__(self):
        return f"{self.user.username} - {self.label}"


class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    message = models.TextField()
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.email}"


class Order(models.Model):
    STATUS_CHOICES = [
        ("placed", "Placed"),
        ("confirmed", "Confirmed"),
        ("packed", "Packed"),
        ("out_for_delivery", "Out for Delivery"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders")
    order_id = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=10)
    location_area = models.CharField(max_length=120, blank=True, default="")
    location_region = models.CharField(max_length=120, blank=True, default="")
    address = models.TextField()
    payment_method = models.CharField(max_length=20, default="COD")
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    delivery_charge = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    handling_charge = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="placed")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.order_id

    @property
    def status_label(self):
        return dict(self.STATUS_CHOICES).get(self.status, self.status.title())


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    product_name = models.CharField(max_length=120)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"


class Feedback(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="feedback")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="feedbacks")
    rating = models.PositiveSmallIntegerField(default=5)
    message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feedback for {self.order.order_id}"


class AdminProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="admin_profile")
    display_name = models.CharField(max_length=120, blank=True, default="")
    phone = models.CharField(max_length=10, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.display_name or self.user.get_username()


class Payment(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("paid", "Paid"),
        ("failed", "Failed"),
        ("refunded", "Refunded"),
        ("cod_pending", "COD Pending"),
    ]

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="payment")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="payments")
    payment_id = models.CharField(max_length=24, unique=True)
    payment_method = models.CharField(max_length=20, default="COD")
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    transaction_ref = models.CharField(max_length=120, blank=True, default="")
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.payment_id


class OrderTracking(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="tracking_updates")
    status = models.CharField(max_length=20, choices=Order.STATUS_CHOICES, default="placed")
    note = models.CharField(max_length=255, blank=True, default="")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="order_tracking_updates")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.order.order_id} - {self.get_status_display()}"


class CustomerUserManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_staff=False, is_superuser=False)


class AdminUserManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(models.Q(is_staff=True) | models.Q(is_superuser=True))


class CustomerAccount(User):
    objects = CustomerUserManager()

    class Meta:
        proxy = True
        verbose_name = "Customer Account"
        verbose_name_plural = "Customer Accounts"


class AdminAccount(User):
    objects = AdminUserManager()

    class Meta:
        proxy = True
        verbose_name = "Admin Account"
        verbose_name_plural = "Admin Accounts"
