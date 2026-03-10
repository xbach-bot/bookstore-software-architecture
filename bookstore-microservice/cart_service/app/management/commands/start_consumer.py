import json
import os
import pika
from django.core.management.base import BaseCommand
from app.models import Cart

class Command(BaseCommand):
    help = 'Chạy Worker để lắng nghe RabbitMQ từ Customer Service'

    def handle(self, *args, **kwargs):
        self.stdout.write(self.style.SUCCESS(" [*] Đang khởi động Worker nghe ngóng Event Bus..."))

        _USE_DOCKER   = os.environ.get('USE_DOCKER_HOSTNAMES', 'false').lower() == 'true'
        rabbitmq_host = 'rabbitmq' if _USE_DOCKER else 'localhost'

        # 1. Cấu hình kết nối RabbitMQ
        connection = pika.BlockingConnection(pika.ConnectionParameters(
            host=rabbitmq_host,
            connection_attempts=10,
            retry_delay=3,
        ))
        channel = connection.channel()

        # 2. Khai báo hàng đợi (phải trùng tên với bên gửi, durable=True để khớp với producer)
        queue_name = 'cart_creation_queue'
        channel.queue_declare(queue=queue_name, durable=True)

        # 3. Hàm xử lý khi nhận được tin nhắn
        def callback(ch, method, properties, body):
            data = json.loads(body)
            c_id = data.get('customer_id')
            c_name = data.get('customer_name')

            self.stdout.write(self.style.WARNING(f" [!] Đã nhận Event: Khách hàng mới ID={c_id} ({c_name})"))

            # Logic nghiệp vụ: Tự động tạo giỏ hàng
            cart, created = Cart.objects.get_or_create(customer_id=c_id)
            
            if created:
                self.stdout.write(self.style.SUCCESS(f" [+] SUCCESS: Đã tạo xong giỏ hàng cho {c_name} trong Database."))
            else:
                self.stdout.write(f" [-] INFO: Giỏ hàng cho {c_name} đã tồn tại từ trước.")

        # 4. Bắt đầu lắng nghe
        channel.basic_consume(queue=queue_name, on_message_callback=callback, auto_ack=True)
        
        self.stdout.write(self.style.SUCCESS(' [*] Worker đang chạy. Đang chờ tin nhắn... (Nhấn Ctrl+C để thoát)'))
        channel.start_consuming()