from django.db import models
from django.contrib.auth.hashers import make_password, check_password

ROLE_CHOICES = [
    ('customer', 'Customer'),
    ('staff', 'Staff'),
    ('manager', 'Manager'),
    ('admin', 'Admin'),
]


class AuthUser(models.Model):
    """Central authentication user. Stores credentials and role for all service users."""
    email = models.EmailField(unique=True)
    password_hash = models.CharField(max_length=255)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='customer')
    # Reference to the domain-specific service (e.g. customer_service user id)
    customer_id = models.IntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'auth_users'

    def set_password(self, raw_password):
        self.password_hash = make_password(raw_password)

    def verify_password(self, raw_password):
        return check_password(raw_password, self.password_hash)

    def __str__(self):
        return f"{self.email} ({self.role})"
