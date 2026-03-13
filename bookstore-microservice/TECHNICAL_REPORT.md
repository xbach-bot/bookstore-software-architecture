# BÁO CÁO KỸ THUẬT
## Dự Án: Bookstore Microservice System
### Assignment 5 & 6 — Kiến Trúc Phần Mềm Phân Tán

---

## Thông Tin Chung

| Mục | Nội dung |
|-----|----------|
| **Tên dự án** | Bookstore Microservice System |
| **Công nghệ chính** | Python 3.11, Django, Django REST Framework |
| **Kiến trúc** | Microservices Architecture |
| **Giao tiếp** | RESTful HTTP + RabbitMQ (AMQP) |
| **Xác thực** | JWT (JSON Web Token, HS256) |
| **Containerization** | Docker / Docker Compose |

---

## 1. Tổng Quan Dự Án

Dự án xây dựng một hệ thống **Bookstore (nhà sách trực tuyến)** theo kiến trúc **Microservices**, trong đó mỗi chức năng nghiệp vụ được tách thành một dịch vụ độc lập, giao tiếp với nhau qua HTTP và message queue. Hệ thống hỗ trợ đầy đủ các luồng nghiệp vụ: đăng ký/đăng nhập khách hàng, duyệt và mua sách, quản lý đơn hàng, thanh toán, giao hàng, và đánh giá sản phẩm.

Hệ thống gồm **13 microservices** triển khai độc lập trên các cổng riêng biệt, phối hợp thông qua một **API Gateway** trung tâm.

---

## 2. Kiến Trúc Hệ Thống

### 2.1 Sơ Đồ Tổng Quan

```
┌─────────────────────────────────────────────────────────┐
│                     CLIENT (Browser)                     │
└───────────────────────┬─────────────────────────────────┘
                        │ HTTP
                        ▼
┌─────────────────────────────────────────────────────────┐
│              API GATEWAY  (Port 8000)                    │
│  ┌────────────────────────────────────────────────────┐  │
│  │  RequestLoggingMiddleware                          │  │
│  │  RateLimitMiddleware (100 req/min per IP)          │  │
│  │  JWTAuthMiddleware (Bearer Token validation)       │  │
│  └────────────────────────────────────────────────────┘  │
└──┬───┬───┬───┬───┬───┬───┬───┬───┬───┬───┬───┬──────────┘
   │   │   │   │   │   │   │   │   │   │   │   │
   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼
  Auth Cust Book Cart Ord Pay Ship Staff Mgr Cat Rev Rec
  8012 8001 8002 8003 8004 8005 8006 8007 8008 8009 8010 8011

                             │ RabbitMQ Events
                   ┌─────────┴──────────┐
                   ▼                    ▼
            order_events           cart_creation
            (fanout)               (direct queue)
           ┌────┴────┐
           ▼         ▼
     pay_order_   ship_order_
     events       events
     (Pay Svc)    (Ship Svc)
```

### 2.2 Danh Sách Microservices

| # | Service | Port | Chức năng | Storage |
|---|---------|------|-----------|---------|
| 1 | API Gateway | 8000 | Entry point, routing, middleware | — |
| 2 | Customer Service | 8001 | Quản lý hồ sơ khách hàng | SQLite |
| 3 | Book Service | 8002 | Danh mục sách, CRUD | In-memory |
| 4 | Cart Service | 8003 | Giỏ hàng | In-memory |
| 5 | Order Service | 8004 | Đặt hàng — Saga Orchestrator | In-memory |
| 6 | Pay Service | 8005 | Xử lý thanh toán | In-memory |
| 7 | Ship Service | 8006 | Xử lý giao hàng | In-memory |
| 8 | Staff Service | 8007 | Domain nghiệp vụ nhân viên | — |
| 9 | Manager Service | 8008 | Domain nghiệp vụ quản lý | — |
| 10 | Catalog Service | 8009 | Tìm kiếm danh mục | — |
| 11 | Comment & Rate Service | 8010 | Đánh giá sách | SQLite |
| 12 | Recommender AI Service | 8011 | Gợi ý sách | — |
| 13 | Auth Service | 8012 | Xác thực, phát JWT | SQLite |

---

## 3. Chức Năng Đã Hiện Thực

### Chức Năng 1: Khách hàng đăng ký và đăng nhập

**Mô tả:** Người dùng tạo tài khoản và đăng nhập để truy cập hệ thống.

**Luồng xử lý đăng ký:**
1. Client gửi form → API Gateway (`POST /register/`)
2. API Gateway gọi Customer Service (`POST /api/customers/`) để tạo hồ sơ
3. Customer Service hash mật khẩu bằng PBKDF2, lưu vào SQLite
4. Customer Service tự động tách tên thành `FullName` (họ và tên)
5. Customer Service publish event `cart_creation_queue` đến RabbitMQ
6. API Gateway gọi Auth Service (`POST /api/auth/register/`) để lưu credentials
7. Session được tạo, redirect về trang chủ

**Luồng xử lý đăng nhập:**
1. Client gửi form → API Gateway (`POST /login/`)
2. API Gateway gọi Auth Service (`POST /api/auth/login/`)
3. Auth Service xác thực email/password, phát JWT token (HS256, TTL 24h)
4. API Gateway lưu JWT vào session, redirect về trang chủ

**Công nghệ:**
- Password hashing: Django `PBKDF2PasswordHasher`
- Token: JWT HS256 (thư viện PyJWT)
- Middleware: `JWTAuthMiddleware` validate Bearer token trên mỗi request

---

### Chức Năng 2: Khách hàng xem và mua sách

**Mô tả:** Duyệt danh sách sách, thêm vào giỏ hàng, xem chi tiết và đánh giá.

**Luồng:**
1. Trang chủ: API Gateway lấy danh sách sách từ Book Service (`GET /api/books/`)
2. Thêm vào giỏ: `POST /add-to-cart/<book_id>/` → Cart Service tự lấy thông tin sách từ Book Service
3. Xem giỏ hàng: `GET /cart/` → API Gateway lấy từ Cart Service (`GET /api/cart/<customer_id>/`)
4. Xem chi tiết sách: API Gateway gọi song song Book Service + Comment Service
5. Đánh giá: `POST /add-review/<book_id>/` → Comment & Rate Service lưu vào SQLite

**Cấu trúc dữ liệu Cart item:**
```json
{
  "book_id": 3,
  "book_title": "Clean Architecture",
  "author": "Robert Martin",
  "price": 165000
}
```

---

### Chức Năng 3: Staff/Manager quản lý sách (CRUD)

**Mô tả:** Nhân viên và quản lý có thể thêm, sửa, xóa sách qua Admin Dashboard.

**Luồng:**
- `GET /admin-panel/` → Dashboard tổng hợp dữ liệu từ tất cả services
- `POST /admin/books/add/` → Tạo sách mới qua Book Service
- `POST /admin/books/<id>/edit/` → Cập nhật sách (partial update)
- `POST /admin/books/<id>/delete/` → Xóa sách

**Phân quyền:** Chỉ role `manager`, `admin`, `staff` mới được truy cập.

**Book Service API:**
- `GET /api/books/` — Danh sách tất cả sách
- `POST /api/books/` — Tạo sách mới
- `PUT /api/books/<pk>/` — Cập nhật sách
- `DELETE /api/books/<pk>/` — Xóa sách

Book Service lưu dữ liệu trong in-memory dict với 9 sách được seed sẵn, hỗ trợ CRUD đầy đủ.

---

### Chức Năng 4: Đặt hàng theo Saga Pattern

**Mô tả:** Khi khách hàng checkout, hệ thống thực hiện phân tán transaction theo chuẩn Saga (Orchestrator pattern).

**SagaOrchestrator — 4 bước:**

```
Bước 1: Tạo order record → status = PENDING
        ↓
Bước 2: POST /api/pay/reserve/  (Pay Service)
        → Giữ chỗ thanh toán
        ↓ FAIL → Compensate: publish order.cancelled
        ↓ OK
Bước 3: POST /api/ship/reserve/ (Ship Service)
        → Giữ chỗ giao hàng
        ↓ FAIL → Compensate: publish order.cancelled
        ↓ OK
Bước 4: Cập nhật status → CONFIRMED
        Publish event order.confirmed đến RabbitMQ fanout exchange
```

**Compensation (Rollback):**
- Nếu bất kỳ bước nào thất bại, Saga tự động rollback
- Publish event `order.cancelled` đến RabbitMQ
- Pay Service và Ship Service nhận event và giải phóng reservation

**Trạng thái đơn hàng:**

| Status | Ý nghĩa |
|--------|---------|
| `PENDING` | Đang xử lý |
| `CONFIRMED` | Thành công toàn bộ |
| `CANCELLED` | Saga thất bại, đã rollback |

---

### Chức Năng 5: Đánh giá và xem lịch sử đơn hàng

**Mô tả:** Khách hàng xem lại đơn hàng đã đặt và đánh giá sách đã mua.

- `GET /my-orders/` → lấy danh sách đơn hàng từ Order Service, lọc theo `customer_id`
- `POST /add-review/<book_id>/` → ghi review vào Comment & Rate Service
- `GET /book/<book_id>/` → hiển thị tất cả review của sách

---

## 4. Thiết Kế Data Model

### 4.1 Auth Service (SQLite)

```
AuthUser
├── id             (PK, auto)
├── email          (unique)
├── password_hash  (PBKDF2)
├── role           (customer | staff | manager | admin)
├── customer_id    (FK reference đến Customer Service)
├── is_active      (boolean)
└── created_at     (datetime)
```

### 4.2 Customer Service (SQLite)

Thiết kế theo **Domain-Driven Design** với 3 entities:

```
FullName (Value Object)
├── id          (PK)
├── first_name  (tên)
└── last_name   (họ)

Address (Value Object)
├── id          (PK)
├── street      (số nhà, tên đường)
├── city        (thành phố)
├── district    (quận/huyện)
└── zip_code    (mã bưu chính)

Customer (Aggregate Root)
├── id          (PK)
├── full_name   (FK → FullName, OneToOne)
├── address     (FK → Address, OneToOne, nullable)
├── name        (backward-compat display name)
├── email       (unique)
├── password    (hashed)
├── phone       (optional)
└── created_at  (datetime)
```

### 4.3 Comment & Rate Service (SQLite)

```
Review
├── id            (PK)
├── book_id       (int, ref Book Service)
├── customer_id   (int, ref Customer Service)
├── customer_name (string, denormalized)
├── rating        (int, 1–5)
├── comment       (text)
└── created_at    (datetime, auto)
```

### 4.4 Book Service (In-memory)

```
Book (dict entry)
├── id      (int, auto-increment)
├── title   (string)
├── author  (string)
├── price   (int, đơn vị VND)
└── stock   (int)
```

---

## 5. Thiết Kế Bảo Mật

### 5.1 Xác Thực — JWT

- Auth Service phát **JWT token HS256** khi đăng nhập thành công
- Token chứa: `user_id`, `email`, `role`, `customer_id`, `iat`, `exp`
- API Gateway có `JWTAuthMiddleware` validate token trên mỗi request và gắn user info vào `request`
- Token hết hạn sau **24 giờ** (cấu hình `JWT_EXPIRY_HOURS`)

### 5.2 Phân Quyền theo Role

| Role | Quyền truy cập |
|------|---------------|
| `customer` | Mua sách, xem đơn hàng, đánh giá |
| `staff` | Thêm trong nhóm customer + quản lý sách |
| `manager` | Tất cả quyền, xem toàn bộ dashboard |
| `admin` | Toàn quyền hệ thống |

### 5.3 Rate Limiting

`RateLimitMiddleware` tại API Gateway giới hạn **100 request/phút/IP**. Khi vượt quá trả về HTTP 429.

### 5.4 Password Security

- Mật khẩu được hash bằng **Django PBKDF2** trước khi lưu
- Không bao giờ lưu plaintext trong database
- Token validation kiểm tra chữ ký và thời hạn

---

## 6. Giao Tiếp Giữa Các Service

### 6.1 Synchronous — REST HTTP

Các service giao tiếp trực tiếp qua REST khi cần kết quả phản hồi ngay:

| From | To | Endpoint | Mục đích |
|------|----|----------|---------|
| API Gateway | Auth Service | `POST /api/auth/login/` | Đăng nhập |
| API Gateway | Customer Service | `POST /api/customers/` | Đăng ký |
| API Gateway | Book Service | `GET /api/books/` | Lấy danh sách sách |
| API Gateway | Cart Service | `POST /api/cart-items/` | Thêm vào giỏ |
| API Gateway | Order Service | `POST /api/orders/` | Đặt hàng |
| Cart Service | Book Service | `GET /api/books/<id>/` | Lấy thông tin sách |
| Order Service | Pay Service | `POST /api/pay/reserve/` | Đặt chỗ thanh toán |
| Order Service | Ship Service | `POST /api/ship/reserve/` | Đặt chỗ giao hàng |
| Customer Service | Auth Service | `POST /api/auth/register/` | Tạo credentials |

### 6.2 Asynchronous — RabbitMQ

Giao tiếp bất đồng bộ khi không cần phản hồi ngay:

**Queue: `cart_creation_queue`** (Direct, durable)
- Producer: Customer Service → Consumer: Cart Service
- Trigger: Khách hàng mới đăng ký
- Payload: `{ "customer_id": 1, "customer_name": "..." }`

**Exchange: `order_events`** (Fanout, durable)
- Producer: Order Service
- Consumer 1: Pay Service (queue `pay_order_events`)
- Consumer 2: Ship Service (queue `ship_order_events`)
- Events: `order.confirmed` | `order.cancelled`
- Payload: `{ "event": "order.confirmed", "order_id": "...", "customer_id": 1, "amount": 200000 }`

---

## 7. Middleware tại API Gateway

```
Request →
  [1] RequestLoggingMiddleware   — log method, path, status, latency (JSON structured)
  [2] RateLimitMiddleware        — 100 req/min per IP → HTTP 429 nếu vượt
  [3] JWTAuthMiddleware          — validate Bearer token, gắn user data vào request
→ View Handler
→ Response
```

---

## 8. Observability

### 8.1 Structured Logging

Mọi request đều được log theo định dạng JSON:
```json
{
  "event": "http_request",
  "method": "POST",
  "path": "/checkout/",
  "status": 200,
  "duration_ms": 143,
  "ip": "127.0.0.1"
}
```

### 8.2 Health Check

Mỗi service đều expose `GET /health/` trả về trạng thái service. API Gateway (`GET /health/`) tổng hợp health của tất cả downstream services:

```json
{
  "status": "healthy",
  "service": "api-gateway",
  "dependencies": {
    "auth-service": "up",
    "book-service": "up",
    "order-service": "up",
    "customer-service": "up",
    "comment-rate-service": "up"
  }
}
```

### 8.3 Metrics

`GET /metrics/` trả về thông tin cơ bản về uptime và tổng request count.

---

## 9. Docker & Deployment

Dự án hỗ trợ triển khai qua **Docker Compose** với biến môi trường `USE_DOCKER_HOSTNAMES=true` để tự động chuyển sang hostname service thay vì `localhost`.

**Cấu hình Docker Compose** bao gồm tất cả 13 services + RabbitMQ container.

**Chạy local (Development):**
```bash
cd bookstore-microservice
python run_all.py          # Khởi động tất cả 13 services
python seed_data.py        # Nhập dữ liệu mẫu
```

**Chạy bằng Docker:**
```bash
docker-compose up --build
```

---

## 10. Hướng Dẫn Kiểm Thử

### Test Tự Động

File `test_all.py` kiểm tra tất cả 5 chức năng chính:

```bash
python test_all.py
```

Kết quả mẫu:
```
Feature 1: Customer registers & logs in   ✅ PASS
Feature 2: Customer browses & buys books  ✅ PASS
Feature 3: Staff manages books (CRUD)     ✅ PASS
Feature 4: Order created via Saga         ✅ PASS
Feature 5: Customer reviews book          ✅ PASS
```

### Tài Khoản Test

| Role | Email | Password |
|------|-------|----------|
| Manager | `manager@book.com` | `admin123` |
| Staff | `staff@book.com` | `staff123` |
| Customer | `an@book.com` | `pass123` |
| Customer | `binh@book.com` | `pass123` |
| Customer | `cuong@book.com` | `pass123` |

---

## 11. Công Nghệ Sử Dụng

| Thành phần | Công nghệ | Phiên bản |
|-----------|-----------|-----------|
| Ngôn ngữ | Python | 3.11 |
| Web Framework | Django | latest |
| REST API | Django REST Framework | latest |
| JWT | PyJWT | latest |
| Message Broker | RabbitMQ + Pika | latest |
| HTTP Client | Requests | latest |
| WSGI/ASGI Server | Uvicorn / Django dev | — |
| Database | SQLite (dev) | — |
| Container | Docker + Docker Compose | — |

---

## 12. Cấu Trúc Thư Mục Dự Án

```
bookstore-microservice/
├── run_all.py                 # Script khởi động tất cả services
├── seed_data.py               # Script nhập dữ liệu mẫu
├── requirements.txt           # Python dependencies
├── docker-compose.yml         # Docker deployment
├── Dockerfile
├── API_DOCUMENTATION.md       # Chi tiết API endpoints
├── diagrams/                  # PlantUML component diagrams
│   ├── 00_overall_system.puml
│   ├── 01_api_gateway.puml
│   └── ... (14 files)
├── api_gateway/               # Port 8000 — Entry point
├── auth_service/              # Port 8012 — JWT Auth
├── customer_service/          # Port 8001 — Customer domain
├── book_service/              # Port 8002 — Book catalog
├── cart_service/              # Port 8003 — Shopping cart
├── order_service/             # Port 8004 — Saga orchestrator
├── pay_service/               # Port 8005 — Payment
├── ship_service/              # Port 8006 — Shipping
├── staff_service/             # Port 8007 — Staff domain
├── manager_service/           # Port 8008 — Manager domain
├── catalog_service/           # Port 8009 — Catalog/search
├── comment_rate_service/      # Port 8010 — Reviews
├── recommender_ai_service/    # Port 8011 — AI recommendations
└── test_all.py                # Automated test suite
```

---

## 13. Kết Luận

Dự án đã hiện thực thành công hệ thống Bookstore theo kiến trúc **Microservices** với các điểm nổi bật:

1. **Phân tách trách nhiệm rõ ràng** — 13 services, mỗi services có domain riêng biệt
2. **Saga Orchestrator Pattern** — xử lý distributed transaction an toàn, có compensation
3. **Event-Driven Architecture** — RabbitMQ fanout exchange cho loose coupling
4. **Security đầy đủ** — JWT auth + Rate limiting + PBKDF2 password hashing + Role-based access
5. **Observability** — Structured logging JSON, Health check, Metrics
6. **Domain-Driven Design** — Customer Service thiết kế với FullName, Address, Customer entities
7. **Khả năng mở rộng** — Mỗi service có thể scale độc lập, hỗ trợ cả local và Docker deployment
