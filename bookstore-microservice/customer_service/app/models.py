from django.db import models
from django.utils import timezone


class FullName(models.Model):
    """Value Object: Họ và tên đầy đủ của khách hàng."""
    first_name = models.CharField(max_length=100)   # Tên
    last_name = models.CharField(max_length=100)     # Họ

    class Meta:
        db_table = 'customer_fullnames'

    def __str__(self):
        return f"{self.last_name} {self.first_name}"


class Address(models.Model):
    """Value Object: Địa chỉ giao hàng của khách hàng."""
    street = models.CharField(max_length=255)        # Số nhà, tên đường
    city = models.CharField(max_length=100)           # Thành phố
    district = models.CharField(max_length=100, blank=True, default='')  # Quận/Huyện
    zip_code = models.CharField(max_length=20, blank=True, default='')   # Mã bưu chính

    class Meta:
        db_table = 'customer_addresses'

    def __str__(self):
        parts = [self.street, self.district, self.city]
        return ', '.join(p for p in parts if p)


class Customer(models.Model):
    """Aggregate Root: Khách hàng."""
    full_name = models.OneToOneField(FullName, on_delete=models.CASCADE, null=True, blank=True, related_name='customer')
    address = models.OneToOneField(Address, on_delete=models.SET_NULL, null=True, blank=True, related_name='customer')
    name = models.CharField(max_length=255)           # Giữ lại để backward-compatible
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255, default="123456")
    phone = models.CharField(max_length=20, blank=True, default='')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'customer_customers'

    def __str__(self):
        return str(self.full_name) if self.full_name else self.name