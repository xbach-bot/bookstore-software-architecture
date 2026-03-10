"""
Full functional test script for bookstore microservices.
Tests: registration, login, cart, order, payment, shipping, rating/review
"""
import requests
import json
import random
import re
import sys

BASE = 'http://localhost:8000'
CUST = 'http://localhost:8001'
BOOK = 'http://localhost:8002'
CART = 'http://localhost:8003'
ORDER = 'http://localhost:8004'
PAY = 'http://localhost:8005'
SHIP = 'http://localhost:8006'
REVIEW = 'http://localhost:8010'

PASS_ICON = "[PASS]"
FAIL_ICON = "[FAIL]"
INFO_ICON = "[INFO]"

failures = []

def check(cond, label, extra=""):
    if cond:
        print(f"  {PASS_ICON} {label}")
    else:
        print(f"  {FAIL_ICON} {label} {extra}")
        failures.append(label)

def get_csrf(session, url):
    r = session.get(url)
    m = re.search(r'csrfmiddlewaretoken.*?value="([^"]+)"', r.text)
    return m.group(1) if m else ''

def main():
    email = f'fulltest{random.randint(10000, 99999)}@example.com'
    password = 'Test1234'
    name = 'Full Test User'
    s = requests.Session()

    # -------------------------------------------------------------------------
    print("\n=== FEATURE 1: Customer Registration (auto-creates cart) ===")
    csrf = get_csrf(s, f'{BASE}/register/')
    r = s.post(f'{BASE}/register/', data={
        'name': name, 'email': email, 'password': password,
        'csrfmiddlewaretoken': csrf
    }, allow_redirects=True)
    check(r.status_code == 200 and r.url == f'{BASE}/', "Register redirects to home")

    # Verify customer exists in customer-service
    custs = requests.get(f'{CUST}/api/customers/').json()
    cust = next((c for c in custs if c['email'] == email), None)
    check(cust is not None, f"Customer created in customer-service (email={email})")
    cid = cust['id'] if cust else None
    print(f"  {INFO_ICON} Customer ID: {cid}")

    # Verify auth credentials created
    r_auth = requests.post(f'http://localhost:8012/api/auth/login/', json={'email': email, 'password': password})
    check(r_auth.status_code == 200, "Auth credentials created in auth-service")

    # Cart is auto-created on first add (in-memory, no RabbitMQ needed)
    r_cart_view = requests.get(f'{CART}/api/cart/{cid}/')
    check(r_cart_view.status_code == 200, "Cart endpoint accessible")
    print(f"  {INFO_ICON} Cart items at registration: {r_cart_view.json().get('count', 0)}")

    # -------------------------------------------------------------------------
    print("\n=== FEATURE 2: Login ===")
    s2 = requests.Session()
    csrf = get_csrf(s2, f'{BASE}/login/')
    r_login = s2.post(f'{BASE}/login/', data={
        'email': email, 'password': password,
        'csrfmiddlewaretoken': csrf
    }, allow_redirects=True)
    check(r_login.status_code == 200 and r_login.url == f'{BASE}/', "Login redirects to home")

    # -------------------------------------------------------------------------
    print("\n=== FEATURE 3: Staff Manages Books ===")
    r_books = requests.get(f'{BOOK}/api/books/')
    check(r_books.status_code == 200, "GET /api/books/ returns book list")
    books = r_books.json()
    check(len(books) > 0, f"Book catalog has {len(books)} books")
    r_b1 = requests.get(f'{BOOK}/api/books/1/')
    check(r_b1.status_code == 200, "GET /api/books/1/ returns book detail")
    check('title' in r_b1.json() and 'price' in r_b1.json(), "Book detail has title and price")

    # Staff add book (via book_service POST)
    existing_ids = {b['id'] for b in books}
    r_add = requests.post(f'{BOOK}/api/books/', json={
        'title': 'Staff Test Book', 'author': 'Staff Author', 'price': 99000, 'stock': 5
    })
    if r_add.status_code in (200, 201):
        check(True, "Staff can add book via POST /api/books/")
        new_book = r_add.json()
        new_book_id = new_book.get('id')
        # Staff edit book
        r_edit = requests.put(f'{BOOK}/api/books/{new_book_id}/', json={'price': 89000})
        check(r_edit.status_code in (200, 201), "Staff can edit book via PUT")
        # Staff delete book
        r_del = requests.delete(f'{BOOK}/api/books/{new_book_id}/')
        check(r_del.status_code in (200, 204), "Staff can delete book via DELETE")
    else:
        print(f"  {FAIL_ICON} Book service has no POST endpoint (books are hardcoded mock data)")
        failures.append("Staff add book (POST /api/books/)")
        print(f"  {INFO_ICON} Note: book_service only has GET endpoints - books are in-memory mock")

    # -------------------------------------------------------------------------
    print("\n=== FEATURE 3b: Add/View/Update Cart ===")
    # Add book 1 to cart
    r_add = requests.post(f'{CART}/api/cart-items/', json={'customer_id': cid, 'book_id': 1})
    check(r_add.status_code == 200, "Add book 1 to cart")
    # Add book 2 to cart
    r_add2 = requests.post(f'{CART}/api/cart-items/', json={'customer_id': cid, 'book_id': 2})
    check(r_add2.status_code == 200, "Add book 2 to cart")
    # View cart
    r_view = requests.get(f'{CART}/api/cart/{cid}/')
    check(r_view.status_code == 200, "View cart")
    cart_data = r_view.json()
    check(cart_data.get('count', 0) == 2, f"Cart has 2 items (got {cart_data.get('count', 0)})")
    # Clear cart
    r_del = requests.delete(f'{CART}/api/cart/{cid}/')
    check(r_del.status_code == 200, "Clear cart")
    r_empty = requests.get(f'{CART}/api/cart/{cid}/')
    check(r_empty.json().get('count', -1) == 0, "Cart empty after delete")

    # Test via gateway (UI flow)
    print(f"  {INFO_ICON} Testing add-to-cart via API gateway...")
    # Re-add items for gateway test
    requests.post(f'{CART}/api/cart-items/', json={'customer_id': cid, 'book_id': 1})
    r_gw_cart = s.get(f'{BASE}/cart/')
    check(r_gw_cart.status_code == 200, "Gateway /cart/ page accessible")
    has_item = 'Microservices' in r_gw_cart.text or 'book_title' in r_gw_cart.text
    check(has_item, "Cart page shows items from cart service")

    # -------------------------------------------------------------------------
    print("\n=== FEATURE 4: Order triggers Payment & Shipping ===")
    # Add items to cart first
    requests.post(f'{CART}/api/cart-items/', json={'customer_id': cid, 'book_id': 1})
    requests.post(f'{CART}/api/cart-items/', json={'customer_id': cid, 'book_id': 3})

    # Order via order_service directly
    r_order = requests.post(f'{ORDER}/api/orders/', json={'customer_id': cid, 'amount': 350000}, timeout=15)
    check(r_order.status_code == 200, "POST /api/orders/ returns 200")
    order_data = r_order.json()
    check(order_data.get('status') == 'ORDER_CONFIRMED', f"Order status is ORDER_CONFIRMED (got {order_data.get('status')})")
    order_id = order_data.get('order_id')
    print(f"  {INFO_ICON} Order ID: {order_id}")

    # Verify payment reserved
    r_pay_test = requests.post(f'{PAY}/api/pay/reserve/', json={'order_id': 'GW_TEST99', 'amount': 100, 'customer_id': cid})
    check(r_pay_test.status_code == 200, "Pay service reserve endpoint works")
    # Verify ship reserved
    r_ship_test = requests.post(f'{SHIP}/api/ship/reserve/', json={'order_id': 'GW_TEST99', 'customer_id': cid})
    check(r_ship_test.status_code == 200, "Ship service reserve endpoint works")

    # View orders
    r_list = requests.get(f'{ORDER}/api/orders/', params={'customer_id': cid})
    check(r_list.status_code == 200, "GET /api/orders/?customer_id returns list")
    orders = r_list.json()
    check(len(orders) >= 1, f"Customer has {len(orders)} order(s)")

    # Checkout via gateway
    r_cart_page = s.get(f'{BASE}/cart/')
    m = re.search(r'csrfmiddlewaretoken.*?value="([^"]+)"', r_cart_page.text)
    csrf_cart = m.group(1) if m else ''
    r_chk = s.post(f'{BASE}/checkout/', data={'csrfmiddlewaretoken': csrf_cart}, allow_redirects=True)
    check(r_chk.status_code == 200, "Gateway /checkout/ returns 200")
    # Check if success page or home
    checkout_ok = 'ORDER_CONFIRMED' in r_chk.text or 'success' in r_chk.url or 'Đặt hàng' in r_chk.text
    check(checkout_ok, "Checkout shows success message")

    # -------------------------------------------------------------------------
    print("\n=== FEATURE 5: Customer Rates Books ===")
    r_rev = requests.post(f'{REVIEW}/api/reviews/', json={
        'book_id': 1,
        'customer_id': cid,
        'customer_name': name,
        'rating': 5,
        'comment': 'Excellent book!'
    })
    check(r_rev.status_code == 201, "POST /api/reviews/ creates review")
    review_data = r_rev.json()
    check(review_data.get('rating') == 5, f"Review rating is 5 (got {review_data.get('rating')})")

    # Get reviews
    r_get_rev = requests.get(f'{REVIEW}/api/reviews/?book_id=1')
    check(r_get_rev.status_code == 200, "GET /api/reviews/?book_id=1 returns reviews")
    revs = r_get_rev.json()
    check(len(revs) >= 1, f"Book 1 has {len(revs)} review(s)")

    # Submit review via gateway
    r_book_page = s.get(f'{BASE}/book/1/')
    m = re.search(r'csrfmiddlewaretoken.*?value="([^"]+)"', r_book_page.text)
    csrf_book = m.group(1) if m else ''
    r_rev_gw = s.post(f'{BASE}/add-review/1/', data={
        'rating': 4,
        'comment': 'Very good!',
        'csrfmiddlewaretoken': csrf_book
    }, allow_redirects=True)
    check(r_rev_gw.status_code == 200, "Gateway /add-review/1/ works")

    # -------------------------------------------------------------------------
    print("\n" + "="*60)
    if failures:
        print(f"SUMMARY: {len(failures)} failure(s) found:")
        for f in failures:
            print(f"  - {f}")
    else:
        print("SUMMARY: ALL TESTS PASSED!")
    print("="*60 + "\n")

if __name__ == '__main__':
    main()
