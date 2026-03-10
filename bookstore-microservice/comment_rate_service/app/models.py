from django.db import models

class Review(models.Model):
    book_id = models.IntegerField()
    customer_id = models.IntegerField()
    customer_name = models.CharField(max_length=255) # Lưu tên để đỡ phải gọi API check lại
    rating = models.IntegerField(default=5) # Điểm từ 1 đến 5
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)