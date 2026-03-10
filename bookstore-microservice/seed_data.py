"""
seed_data.py  —  Tạo dữ liệu mẫu cho BookStore Microservices
Chạy sau khi run_all.py đã khởi động xong toàn bộ services.

Dùng:  python seed_data.py
"""

import requests
import time
import sys
import json

# ─────────────────────────────────────────────────────────────────────────────
# ANSI Colors
# ─────────────────────────────────────────────────────────────────────────────
if sys.platform == "win32":
    import ctypes
    ctypes.windll.kernel32.SetConsoleMode(ctypes.windll.kernel32.GetStdHandle(-11), 7)

RESET  = "\033[0m"
BOLD   = "\033[1m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
RED    = "\033[91m"
BLUE   = "\033[94m"
MAGENTA= "\033[95m"
DIM    = "\033[2m"

def ok(msg):   print(f"  {GREEN}✔  {msg}{RESET}")
def fail(msg): print(f"  {RED}✘  {msg}{RESET}")
def info(msg): print(f"  {CYAN}ℹ  {msg}{RESET}")
def warn(msg): print(f"  {YELLOW}⚠  {msg}{RESET}")
def step(msg): print(f"\n{BOLD}{MAGENTA}{'─'*55}\n  {msg}\n{'─'*55}{RESET}")

def post(url, data):
    try:
        r = requests.post(url, json=data, timeout=15)
        return r
    except Exception as e:
        print(f"  {RED}[EXC] POST {url} -> {type(e).__name__}: {e}{RESET}")
        return None

def get(url, params=None):
    try:
        r = requests.get(url, params=params, timeout=8)
        return r
    except Exception as e:
        print(f"  {RED}[EXC] GET {url} -> {type(e).__name__}: {e}{RESET}")
        return None

def _err(r):
    """Return a human-readable error string from a Response or None."""
    if r is None:
        return 'no response (connection error)'
    try:
        return f'HTTP {r.status_code}: {r.text[:200]}'
    except Exception:
        return f'HTTP {r.status_code}'

# ─────────────────────────────────────────────────────────────────────────────
# Service URLs
# ─────────────────────────────────────────────────────────────────────────────
AUTH_BASE     = "http://localhost:8012/api/auth"
CUST_BASE     = "http://localhost:8001/api/customers"
BOOK_BASE     = "http://localhost:8002/api/books"
CART_BASE     = "http://localhost:8003/api"
ORDER_BASE    = "http://localhost:8004/api/orders"
REVIEW_BASE   = "http://localhost:8010/api/reviews"
GATEWAY_BASE  = "http://localhost:8000"

# ─────────────────────────────────────────────────────────────────────────────
# Dữ liệu mẫu
# ─────────────────────────────────────────────────────────────────────────────
SAMPLE_CUSTOMERS = [
    {"name": "Nguyễn Văn An",   "email": "an@book.com",    "password": "pass123"},
    {"name": "Trần Thị Bình",   "email": "binh@book.com",  "password": "pass123"},
    {"name": "Lê Minh Cường",   "email": "cuong@book.com", "password": "pass123"},
]

SAMPLE_MANAGER = {"email": "manager@book.com", "password": "admin123", "role": "manager"}
SAMPLE_STAFF   = {"email": "staff@book.com",   "password": "staff123", "role": "staff"}

SAMPLE_REVIEWS = [
    {"book_id": 1, "rating": 5, "comment": "Sách rất hay, recommend cho ai học microservices!"},
    {"book_id": 1, "rating": 4, "comment": "Nội dung chi tiết, dễ hiểu."},
    {"book_id": 2, "rating": 5, "comment": "Django for Beginners rất thực tế!"},
    {"book_id": 3, "rating": 4, "comment": "Clean Architecture giúp tôi hiểu thiết kế phần mềm."},
]

# ─────────────────────────────────────────────────────────────────────────────
# Bước 0 — Chờ services sẵn sàng
# ─────────────────────────────────────────────────────────────────────────────

def wait_for_services():
    step("Bước 0 — Chờ services sẵn sàng")
    services_health = [
        ("auth-service",          "http://localhost:8012/health/",  2),
        ("customer-service",      "http://localhost:8001/health/",  2),
        ("book-service",          "http://localhost:8002/health/",  2),
        ("cart-service",          "http://localhost:8003/health/",  2),
        ("order-service",         "http://localhost:8004/health/",  2),
        ("pay-service",           "http://localhost:8005/health/",  2),
        ("ship-service",          "http://localhost:8006/health/",  2),
        ("comment-rate-service",  "http://localhost:8010/health/",  2),
        ("api-gateway",           "http://localhost:8000/metrics/", 5),  # /metrics/ trả về ngay, không check deps
    ]
    max_wait = 60
    for name, url, timeout in services_health:
        print(f"  Chờ {name}...", end="", flush=True)
        for _ in range(max_wait):
            try:
                r = requests.get(url, timeout=timeout)
                if r.status_code == 200:
                    print(f"  {GREEN}UP{RESET}")
                    break
            except Exception:
                pass
            print(".", end="", flush=True)
            time.sleep(1)
        else:
            print(f"  {RED}TIMEOUT{RESET}")
            warn(f"{name} không phản hồi sau {max_wait}s — tiếp tục...")

# ─────────────────────────────────────────────────────────────────────────────
# Bước 1 — Tạo customers
# ─────────────────────────────────────────────────────────────────────────────

created_customers = []  # [ {name, email, password, id} ]

def seed_customers():
    step("Bước 1 — Tạo Customer accounts")
    for cust in SAMPLE_CUSTOMERS:
        r = post(f"{CUST_BASE}/", cust)
        if r is not None and r.status_code in (200, 201):
            data = r.json()
            cust_id = data.get("id")
            created_customers.append({**cust, "id": cust_id})
            ok(f"Customer created: {cust['name']} (id={cust_id})")
        elif r is not None and r.status_code in (400, 409):
            # đã tồn tại — thử login để lấy id
            login_r = post(f"{CUST_BASE}/login/", {"email": cust["email"], "password": cust["password"]})
            if login_r is not None and login_r.status_code == 200:
                cust_id = login_r.json().get("data", {}).get("id")
                created_customers.append({**cust, "id": cust_id})
                warn(f"Customer da ton tai: {cust['name']} (id={cust_id})")
            else:
                fail(f"Khong tao duoc customer: {cust['email']}  {_err(login_r)}")
        else:
            fail(f"Loi tao customer {cust['email']}: {_err(r)}")

# ─────────────────────────────────────────────────────────────────────────────
# Bước 2 — Đăng ký auth credentials & lấy JWT
# ─────────────────────────────────────────────────────────────────────────────

customer_tokens = {}  # { email: token }

def seed_auth():
    step("Bước 2 — Đăng ký Auth credentials & lấy JWT tokens")

    # Register manager và staff roles
    for role_user in [SAMPLE_MANAGER, SAMPLE_STAFF]:
        r = post(f"{AUTH_BASE}/register/", role_user)
        if r is not None and r.status_code in (200, 201):
            ok(f"Auth user created: {role_user['email']} [{role_user['role']}]")
        elif r is not None and r.status_code == 409:
            warn(f"Auth user da ton tai: {role_user['email']}")
        else:
            fail(f"Loi tao auth user {role_user['email']}: {_err(r)}")

    # Login từng customer để lấy token
    for cust in created_customers:
        r = post(f"{AUTH_BASE}/login/", {"email": cust["email"], "password": cust["password"]})
        if r is not None and r.status_code == 200:
            token = r.json().get("token", "")
            customer_tokens[cust["email"]] = token
            ok(f"JWT token cho {cust['name']}: {token[:40]}...")
        else:
            warn(f"Chua lay duoc token cho {cust['email']} ({_err(r)}) - thu register lai")
            # Thử register rồi login lại
            reg_data = {
                "email": cust["email"],
                "password": cust["password"],
                "role": "customer",
                "customer_id": cust.get("id"),
            }
            post(f"{AUTH_BASE}/register/", reg_data)
            r2 = post(f"{AUTH_BASE}/login/", {"email": cust["email"], "password": cust["password"]})
            if r2 is not None and r2.status_code == 200:
                token = r2.json().get("token", "")
                customer_tokens[cust["email"]] = token
                ok(f"JWT token (retry) cho {cust['name']}: {token[:40]}...")

# ─────────────────────────────────────────────────────────────────────────────
# Bước 3 — Kiểm tra danh sách sách
# ─────────────────────────────────────────────────────────────────────────────

def seed_check_books():
    step("Bước 3 — Kiem tra Book Service")
    r = get(BOOK_BASE + "/")
    if r is not None and r.status_code == 200:
        books = r.json()
        info(f"Có {len(books)} sách trong hệ thống:")
        for b in books:
            print(f"    {CYAN}#{b['id']}{RESET}  {BOLD}{b['title']}{RESET}  — {b.get('author','N/A')}  —  {b['price']:,}đ")
    else:
        fail("Không lấy được danh sách sách")

# ─────────────────────────────────────────────────────────────────────────────
# Bước 4 — Thêm sách vào giỏ (Cart Service)
# ─────────────────────────────────────────────────────────────────────────────

def seed_carts():
    step("Bước 4 — Thêm sách vào giỏ hàng")
    if not created_customers:
        warn("Không có customer nào để tạo giỏ hàng")
        return

    cart_items = [
        (created_customers[0], 1),  # customer 0 mua sách 1
        (created_customers[0], 2),  # customer 0 mua sách 2
        (created_customers[1], 2),  # customer 1 mua sách 2
        (created_customers[1], 3),  # customer 1 mua sách 3
    ]
    for cust, book_id in cart_items:
        r = post(f"{CART_BASE}/cart-items/", {
            "customer_id": cust.get("id"),
            "book_id": book_id,
        })
        if r is not None and r.status_code in (200, 201):
            ok(f"{cust['name']} them sach #{book_id} vao gio thanh cong")
        else:
            warn(f"Loi them gio {cust['email']} sach #{book_id}: {_err(r)}")

# ─────────────────────────────────────────────────────────────────────────────
# Bước 5 — Tạo đơn hàng (Saga flow)
# ─────────────────────────────────────────────────────────────────────────────

created_orders = []

def seed_orders():
    step("Bước 5 — Tạo đơn hàng qua Saga Orchestrator")
    if not created_customers:
        warn("Không có customer nào để tạo đơn hàng")
        return

    orders_to_create = [
        (created_customers[0], 200),
        (created_customers[1], 350),
        (created_customers[0], 50),
    ]
    for cust, amount in orders_to_create:
        info(f"Tạo đơn: customer={cust['name']} amount=${amount}")
        r = post(ORDER_BASE + "/", {
            "customer_id": cust.get("id"),
            "amount": amount,
        })
        if r is not None and r.status_code == 200:
            data = r.json()
            created_orders.append(data)
            ok(f"Order CONFIRMED! order_id={data.get('order_id')} (Saga hoan tat)")
            print(f"    {DIM}  1.Create(PENDING) -> 2.ReservePayment -> 3.ReserveShipping -> 4.Confirm{RESET}")
        elif r is not None:
            try:
                err_detail = r.json().get('error', r.text[:100])
            except Exception:
                err_detail = r.text[:100]
            fail(f"Order that bai: {err_detail}")
        else:
            fail("Khong ket noi duoc Order Service")

# ─────────────────────────────────────────────────────────────────────────────
# Bước 6 — Tạo reviews
# ─────────────────────────────────────────────────────────────────────────────

def seed_reviews():
    step("Bước 6 — Tạo Reviews & Ratings")
    if not created_customers:
        warn("Không có customer nào để tạo review")
        return

    review_authors = created_customers * 2  # Mỗi customer viết 1-2 review
    for i, review_data in enumerate(SAMPLE_REVIEWS):
        author = review_authors[i % len(review_authors)]
        payload = {
            **review_data,
            "customer_id":   author.get("id"),
            "customer_name": author["name"],
        }
        r = post(REVIEW_BASE + "/", payload)
        if r is not None and r.status_code in (200, 201):
            stars = "*" * review_data["rating"] + "-" * (5 - review_data["rating"])
            ok(f"Review book#{review_data['book_id']} boi {author['name']}: {stars}  \"{review_data['comment'][:40]}...\"")
        else:
            fail(f"Loi tao review book#{review_data['book_id']}: {_err(r)}")

# ─────────────────────────────────────────────────────────────────────────────
# Bước 7 — Xác thực token (API Gateway JWT test)
# ─────────────────────────────────────────────────────────────────────────────

def seed_validate_tokens():
    step("Bước 7 — Validate JWT tokens (kiểm tra Auth Service)")
    for email, token in customer_tokens.items():
        r = post(f"{AUTH_BASE}/validate/", {"token": token})
        if r is not None and r.status_code == 200 and r.json().get("valid"):
            payload = r.json().get("payload", {})
            ok(f"Token hop le: {email}  role={payload.get('role')}  expires={payload.get('exp')}")
        else:
            fail(f"Token KHONG hop le cho {email}: {_err(r)}")

# ─────────────────────────────────────────────────────────────────────────────
# Bước 8 — Tổng kết
# ─────────────────────────────────────────────────────────────────────────────

def print_summary():
    step("✅  KẾT QUẢ SEED DATA")
    print(f"""
  {BOLD}Customers đã tạo:{RESET}""")
    for c in created_customers:
        token_preview = customer_tokens.get(c["email"], "")[:30] + "..." if customer_tokens.get(c["email"]) else "N/A"
        print(f"    {GREEN}●{RESET}  {BOLD}{c['name']:<20}{RESET}  email={c['email']:<22}  id={c.get('id')}  token={token_preview}")

    print(f"\n  {BOLD}Đơn hàng đã tạo:{RESET}")
    for o in created_orders:
        print(f"    {CYAN}●{RESET}  order_id={o.get('order_id')}  amount=${o.get('amount')}  status={GREEN}{o.get('status')}{RESET}")

    print(f"""
  {BOLD}URLs quan trọng:{RESET}
    {CYAN}●{RESET}  Giao diện web:    {BOLD}http://localhost:8000{RESET}
    {CYAN}●{RESET}  Auth API:         {BOLD}http://localhost:8012/api/auth/login/{RESET}
    {CYAN}●{RESET}  Health Gateway:   {BOLD}http://localhost:8000/health/{RESET}
    {CYAN}●{RESET}  Metrics Gateway:  {BOLD}http://localhost:8000/metrics/{RESET}
    {CYAN}●{RESET}  Books API:        {BOLD}http://localhost:8002/api/books/{RESET}
    {CYAN}●{RESET}  Reviews API:      {BOLD}http://localhost:8010/api/reviews/{RESET}

  {BOLD}Test nhanh login (copy vào terminal):{RESET}
    {DIM}$body = '{{"email":"an@book.com","password":"pass123"}}'
    Invoke-RestMethod -Uri http://localhost:8012/api/auth/login/ -Method POST -ContentType "application/json" -Body $body{RESET}
""")

# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main():
    print(f"""
{BOLD}{CYAN}╔══════════════════════════════════════════════════════════╗
║         BookStore  —  Seed Data Script                   ║
║         Tạo dữ liệu mẫu cho tất cả microservices        ║
╚══════════════════════════════════════════════════════════╝{RESET}
""")

    wait_for_services()
    seed_customers()
    seed_auth()
    seed_check_books()
    seed_carts()
    seed_orders()
    seed_reviews()
    seed_validate_tokens()
    print_summary()


if __name__ == "__main__":
    main()
