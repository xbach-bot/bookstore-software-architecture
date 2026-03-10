from django.db import models

class Cart(models.Model):
    customer_id = models.IntegerField(unique=True) # ID khách hàng
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Cart of Customer {self.customer_id}"